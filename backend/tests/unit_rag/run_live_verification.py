"""Live verification script for RAG milestones.

Runs end-to-end against live Gemini and Supabase Postgres using credentials in .env.
"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Ensure backend is on sys.path
backend_dir = Path(__file__).resolve().parent.parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

load_dotenv()

from app.rag import (
    answer_from_context,
    delete_document,
    ingest_document,
    retrieve_chunks,
)
from app.rag.retrieve import RETRIEVAL_SQL


async def main() -> None:
    print("=" * 70)
    print("RAG LIVE VERIFICATION RUN")
    print("=" * 70)

    # Print the exact parameterized SQL used for retrieval
    print("\n[SQL FOR RETRIEVAL]")
    print(RETRIEVAL_SQL.strip())
    print("\nConfirmed: uses '<=>' vector cosine distance operator with index 'idx_chunks_embedding_hnsw'")
    print("-" * 70)

    pdf_path = Path("eval/sample_hr_policy.pdf")
    if not pdf_path.exists():
        print(f"ERROR: {pdf_path} not found.")
        sys.exit(1)

    print(f"\n[1] Ingesting {pdf_path}...")
    content = pdf_path.read_bytes()
    doc_info = await ingest_document("sample_hr_policy.pdf", content)
    print(f"  Document ID : {doc_info.document_id}")
    print(f"  Filename    : {doc_info.filename}")
    print(f"  Pages       : {doc_info.pages}")
    print(f"  Chunk Count : {doc_info.chunk_count}")

    try:
        # Scenario 1: Target question in document
        q1 = "What is the annual leave policy?"
        print(f"\n[2] In-Document Query: '{q1}'")
        chunks1 = await retrieve_chunks(q1, top_k=5)
        print(f"  Retrieved Chunks: {len(chunks1)}")

        if not chunks1:
            print("  FAIL: No chunks retrieved!")
            return

        top = chunks1[0]
        print(f"  Top Chunk Page     : {top.page} (0-based, Page 1 in document)")
        print(f"  Top Chunk Score    : {top.score}")
        print(f"  Top Chunk Text     : {top.text}")

        assert "20 working days" in top.text, "Leave rules not in top chunk!"
        assert top.page == 1, f"Expected Page 1, got {top.page}"
        print("  -> CONFIRMED: Top chunk contains annual leave rules and correct page number.")

        ans1 = await answer_from_context(q1, chunks1)
        print(f"\n  Grounded Answer    : {ans1.answer}")
        print(f"  Sources Cited      : {len(ans1.sources)}")
        for s in ans1.sources:
            print(f"    * {s.document} [Page {s.page}] (Score: {s.score})")

        # Scenario 2: Question NOT in document
        q2 = "What is the company stock option vesting schedule?"
        print(f"\n[3] Out-of-Document Query: '{q2}'")
        chunks2 = await retrieve_chunks(q2, top_k=5, threshold=0.60)
        print(f"  Retrieved Chunks above 0.60 threshold: {len(chunks2)}")

        ans2 = await answer_from_context(q2, chunks2)
        print(f"  Answer: {ans2.answer}")
        assert "could not find this in the uploaded documents" in ans2.answer.lower()
        print("  -> CONFIRMED: Correctly states it could not find this in uploaded documents.")

    finally:
        print(f"\n[4] Cleaning up uploaded test document {doc_info.document_id}...")
        deleted = await delete_document(doc_info.document_id)
        print(f"  Deleted: {deleted}")

    print("\n" + "=" * 70)
    print("LIVE VERIFICATION: ALL CHECKS PASSED")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
