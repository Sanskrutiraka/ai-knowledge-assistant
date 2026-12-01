"""Integration test for RAG pipeline with live Gemini and Supabase Postgres credentials.

Clearly labelled and skipped automatically if real credentials are missing.
"""

from __future__ import annotations

import os
from pathlib import Path
import pytest

from app.contracts import RetrievedChunk
from app.rag import (
    answer_from_context,
    delete_document,
    ingest_document,
    retrieve_chunks,
)

EVAL_DIR = Path(__file__).resolve().parent.parent.parent.parent / "eval"

# Check for live credentials in environment
HAS_CREDENTIALS = bool(
    os.environ.get("GEMINI_API_KEY")
    and os.environ.get("DATABASE_URL")
    and not os.environ.get("SKIP_LIVE_INTEGRATION")
)


@pytest.mark.live
@pytest.mark.skipif(
    not HAS_CREDENTIALS,
    reason="Real credentials (GEMINI_API_KEY, DATABASE_URL) not configured or offline mode.",
)
@pytest.mark.asyncio
async def test_live_rag_integration() -> None:
    """Live end-to-end integration test:

    1. Ingest eval/sample_hr_policy.pdf into Supabase Postgres.
    2. Query: 'What is the annual leave policy?'
    3. Assert top chunk contains annual leave rules and correct page number (Page 1).
    4. Assert generated answer contains leave details and cites source.
    5. Query: 'What is the company stock option vesting schedule?' (not in document).
    6. Assert answer reports 'I could not find this in the uploaded documents'.
    7. Clean up document.
    """
    pdf_path = EVAL_DIR / "sample_hr_policy.pdf"
    assert pdf_path.exists(), f"Sample PDF missing at {pdf_path}"

    content = pdf_path.read_bytes()
    doc_info = await ingest_document(filename="sample_hr_policy.pdf", content=content)
    try:
        assert doc_info.document_id
        assert doc_info.pages == 5
        assert doc_info.chunk_count >= 5

        # Question 1: In-document question
        question1 = "What is the annual leave policy?"
        chunks = await retrieve_chunks(query=question1, top_k=5)

        assert len(chunks) >= 1, "Expected at least 1 retrieved chunk"
        top_chunk = chunks[0]

        # Verify top chunk content and page
        assert "annual leave" in top_chunk.text.lower()
        assert "20 working days" in top_chunk.text
        assert top_chunk.page == 1, f"Expected page 1 (0-based) for Annual Leave Policy, got {top_chunk.page}"

        # Generate answer
        answer_result = await answer_from_context(question=question1, chunks=chunks)
        assert "20" in answer_result.answer
        assert len(answer_result.sources) >= 1

        # Question 2: Out-of-document question
        question2 = "What is the company stock option vesting schedule?"
        chunks_q2 = await retrieve_chunks(query=question2, top_k=5, threshold=0.60)
        answer_q2 = await answer_from_context(question=question2, chunks=chunks_q2)

        assert "could not find this in the uploaded documents" in answer_q2.answer.lower()

    finally:
        # Clean up uploaded test document
        await delete_document(doc_info.document_id)
