# Observed verification

Date: 5 December 2026. Windows, Python 3.12.16.

Command: `.venv\Scripts\python.exe -m unittest discover -s tests -v`

**23 tests passed.** The pre-publication run from the GitHub checkout completed the tests in 3.022 seconds.
The Streamlit interaction test requires access to local Windows sockets.

## Checked behaviour

- Real PDF extraction and page-specific chunk references.
- Content-hash deduplication, including renaming an identical PDF, without another embedding call.
- SQLite metadata and change history with Chroma persistence.
- Default exclusion of draft, archived, overdue and failed-ingestion documents.
- Metadata changes affecting retrieval without re-embedding.
- Failed imports remaining unavailable and succeeding on retry.
- Answer source-ID validation, duplicate references and insufficient-evidence responses.
- A local demo answer citing the correct filename and page, plus preservation of the original PDF bytes.
- A Streamlit interaction loading three fictional example documents and answering a question.

## What this does not establish

No live OpenAI embedding or answer-generation request was made during this verification. The OpenAI client was tested with a mocked response.
The local demo uses deterministic token hashing and quotation. Its answers do not measure semantic retrieval quality, hallucination rate or citation faithfulness.
The prompt treats document instructions as untrusted, but this test set is not a live adversarial evaluation of an LLM.

The next evaluation should use labelled questions and expected passages, then run the actual configured OpenAI models.
