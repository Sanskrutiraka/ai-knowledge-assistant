"""Text chunking with overlap, respecting page and paragraph boundaries.

Owned by Agent 1 (RAG).
Splits text into chunks of target size (~1000 chars) with overlap (~200 chars),
splitting on paragraph then sentence boundaries when possible, never crossing pages,
and keeping document_id and page on every chunk. Handles very short pages and
very long paragraphs cleanly.
"""

from __future__ import annotations

import re
import uuid

from app.contracts import Chunk


def _split_into_sentences(text: str) -> list[str]:
    """Split text into sentences while preserving sentence endings."""
    if not text.strip():
        return []
    # Split on sentence boundaries: period, exclamation, question mark followed by whitespace
    raw_sentences = re.split(r"(?<=[.!?])\s+", text)
    sentences: list[str] = []
    for s in raw_sentences:
        s_stripped = s.strip()
        if s_stripped:
            sentences.append(s_stripped)
    return sentences


def _split_long_text(text: str, max_size: int) -> list[str]:
    """Split text that has no natural sentence boundaries into pieces <= max_size."""
    if len(text) <= max_size:
        return [text]

    words = text.split()
    if not words:
        # Fallback to hard character slicing if no whitespace exists
        return [text[i : i + max_size] for i in range(0, len(text), max_size)]

    pieces: list[str] = []
    current_words: list[str] = []
    current_len = 0

    for word in words:
        word_len = len(word)
        if word_len > max_size:
            # Word itself is huge: flush current, then hard slice the word
            if current_words:
                pieces.append(" ".join(current_words))
                current_words = []
                current_len = 0
            for i in range(0, word_len, max_size):
                pieces.append(word[i : i + max_size])
            continue

        if current_len + (1 if current_len > 0 else 0) + word_len > max_size:
            if current_words:
                pieces.append(" ".join(current_words))
            current_words = [word]
            current_len = word_len
        else:
            current_words.append(word)
            current_len += (1 if current_len > 0 else 0) + word_len

    if current_words:
        pieces.append(" ".join(current_words))

    return pieces


def _get_overlap_prefix(text: str, overlap_size: int) -> str:
    """Extract a clean overlap prefix from the tail of text."""
    if len(text) <= overlap_size:
        return text

    tail = text[-overlap_size:]
    # Try to find a sentence boundary or word boundary in the tail
    first_space = tail.find(" ")
    if 0 <= first_space < len(tail) // 2:
        return tail[first_space + 1 :]
    return tail


def _chunk_single_page(
    page_text: str,
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
) -> list[str]:
    """Split a single page's text into overlapping chunks."""
    text = page_text.strip()
    if not text:
        return []

    # If the whole page fits within chunk_size, return it as a single chunk
    if len(text) <= chunk_size:
        return [text]

    # Split into paragraphs (separated by 2+ newlines or single newlines if long)
    raw_paragraphs = re.split(r"\n\s*\n", text)
    atomic_units: list[str] = []

    for para in raw_paragraphs:
        para_clean = para.strip()
        if not para_clean:
            continue
        if len(para_clean) <= chunk_size:
            atomic_units.append(para_clean)
        else:
            # Paragraph is too long: split into sentences
            sentences = _split_into_sentences(para_clean)
            for sentence in sentences:
                if len(sentence) <= chunk_size:
                    atomic_units.append(sentence)
                else:
                    # Sentence is too long: split by words/characters
                    sub_pieces = _split_long_text(sentence, chunk_size)
                    atomic_units.extend(sub_pieces)

    if not atomic_units:
        return []

    chunks: list[str] = []
    current_chunk = ""

    for unit in atomic_units:
        if not current_chunk:
            current_chunk = unit
            continue

        candidate = f"{current_chunk}\n\n{unit}"
        if len(candidate) <= chunk_size:
            current_chunk = candidate
        else:
            # Save the current chunk
            chunks.append(current_chunk.strip())
            # Prepare next chunk starting with overlap from current_chunk
            overlap_prefix = _get_overlap_prefix(current_chunk, chunk_overlap)
            if overlap_prefix:
                current_chunk = f"{overlap_prefix}\n\n{unit}".strip()
            else:
                current_chunk = unit

    if current_chunk.strip():
        # Avoid duplicate chunk if it's identical or tiny subset already at end
        final_str = current_chunk.strip()
        if not chunks or chunks[-1] != final_str:
            chunks.append(final_str)

    return chunks


async def chunk_pages(
    document_id: str,
    pages: list[tuple[int, str]],
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
) -> list[Chunk]:
    """Split extracted pages into overlapping chunks.

    Args:
        document_id: UUID of the parent document.
        pages: List of (page_number, page_text) from extraction.
        chunk_size: Target chunk size in characters.
        chunk_overlap: Overlap between consecutive chunks.

    Returns:
        List of Chunk objects with text, page, and chunk_index set.
        Chunks never cross page boundaries.
    """
    all_chunks: list[Chunk] = []
    global_chunk_index = 0

    for page_num, page_text in pages:
        page_chunks = _chunk_single_page(
            page_text=page_text,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )

        for chunk_text in page_chunks:
            chunk = Chunk(
                chunk_id=str(uuid.uuid4()),
                document_id=document_id,
                page=page_num,
                chunk_index=global_chunk_index,
                text=chunk_text,
            )
            all_chunks.append(chunk)
            global_chunk_index += 1

    return all_chunks
