#!/usr/bin/env python3
"""
Model availability and smoke verification script for Google Gemini.

Usage:
    python scripts/check_models.py

Loads configuration from .env, lists available models for GEMINI_API_KEY,
and executes one minimal chat generation call and one minimal embedding call.
Prints the embedding length and clear PASS / FAIL lines.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Load .env if present
try:
    from dotenv import load_dotenv

    # Look for .env in project root or current working dir
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if env_path.exists():
        load_dotenv(dotenv_path=env_path)
    else:
        load_dotenv()
except ImportError:
    pass

api_key = os.environ.get("GEMINI_API_KEY", "").strip()
llm_model = os.environ.get("LLM_MODEL", "gemini-3.5-flash-lite").strip()
embedding_model = os.environ.get("EMBEDDING_MODEL", "gemini-embedding-2").strip()
try:
    embedding_dimension = int(os.environ.get("EMBEDDING_DIMENSION", "768"))
except ValueError:
    embedding_dimension = 768


def main() -> int:
    print("=" * 60)
    print("Gemini API Model & Key Verification Script")
    print("=" * 60)
    print(f"Target LLM Model       : {llm_model}")
    print(f"Target Embedding Model : {embedding_model}")
    print(f"Target Dimension       : {embedding_dimension}")
    print("-" * 60)

    if not api_key:
        print("FAIL: GEMINI_API_KEY environment variable is not set.")
        print("Please configure GEMINI_API_KEY in your .env file or environment.")
        return 1

    try:
        from google import genai
        from google.genai import types
    except ImportError as e:
        print(f"FAIL: Could not import google-genai SDK ({e}).")
        print("Run: pip install -r backend/requirements.txt")
        return 1

    client = genai.Client(api_key=api_key)

    all_passed = True

    # 1. List available models
    print("\n[1/3] Querying available models for this API key...")
    try:
        models_pager = client.models.list()
        found_models: list[str] = []
        for m in models_pager:
            # Model names may be prefixed with 'models/'
            name = getattr(m, "name", str(m))
            found_models.append(name)

        print(f"Discovered {len(found_models)} models accessible by this key.")
        # Print a sample of relevant models
        relevant = [m for m in found_models if "flash" in m or "embed" in m][:10]
        if relevant:
            print("Sample models available:")
            for r in relevant:
                print(f"  - {r}")
        print("PASS: Model list retrieved successfully.")
    except Exception as exc:
        print(f"FAIL: Listing models failed: {exc}")
        all_passed = False

    # 2. Test Chat Generation Call
    print(f"\n[2/3] Testing chat completion with '{llm_model}'...")
    try:
        response = client.models.generate_content(
            model=llm_model,
            contents="Say 'OK' if you can read this.",
        )
        answer_text = response.text.strip() if response.text else ""
        print(f"Response: {answer_text[:120]}")
        print(f"PASS: Chat call successful with model '{llm_model}'.")
    except Exception as exc:
        print(f"FAIL: Chat call failed with model '{llm_model}': {exc}")
        all_passed = False

    # 3. Test Embedding Call
    print(f"\n[3/3] Testing embedding with '{embedding_model}' (dim={embedding_dimension})...")
    try:
        # Use EmbedContentConfig with output_dimensionality if supported
        config = types.EmbedContentConfig(
            output_dimensionality=embedding_dimension,
        )
        emb_res = client.models.embed_content(
            model=embedding_model,
            contents="task: document retrieval | text: Verification test chunk for AI Knowledge Assistant.",
            config=config,
        )
        if not emb_res.embeddings or len(emb_res.embeddings) == 0:
            raise ValueError("No embeddings returned in response.")

        vector = emb_res.embeddings[0].values
        vector_len = len(vector)
        print(f"Generated embedding vector length: {vector_len}")

        if vector_len == embedding_dimension:
            print(
                f"PASS: Embedding call successful with model '{embedding_model}' (matched requested dimension: {vector_len})."
            )
        else:
            print(
                f"WARN/PASS: Embedding returned {vector_len} dimensions (requested {embedding_dimension})."
            )
    except Exception as exc:
        print(f"FAIL: Embedding call failed with model '{embedding_model}': {exc}")
        all_passed = False

    print("\n" + "=" * 60)
    if all_passed:
        print("OVERALL RESULT: ALL CHECKS PASSED")
        return 0
    else:
        print("OVERALL RESULT: SOME CHECKS FAILED (see details above)")
        return 1


if __name__ == "__main__":
    sys.exit(main())
