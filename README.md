# PDF AI Assistant | Knowledge Workbench

A local portfolio prototype for turning PDF expert documents into a searchable, reviewable knowledge base.
It extends Einojuhani Nurmi's PDF AI Assistant with document ownership, review dates, metadata quality checks,
duplicate detection, traceable retrieval and validated source identifiers.

## Quick start

Tested with Python 3.12 on Windows. Clone the repository, create an environment and install the pinned dependencies:

```powershell
git clone https://github.com/einojuhaninurmi/PDF-AI-Assistant.git
cd PDF-AI-Assistant
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8517 --browser.gatherUsageStats false
```

Open http://127.0.0.1:8517 in your browser. After installation, Windows users can also double-click `Start.cmd`
or run `.\Start.ps1`. The launchers use the environment above and bind the app to localhost.

Choose **Local demo** and click **Load example documents**. No API key or paid calls are used in this mode.
Try **Where should API keys be stored?** The draft migration document appears in the review queue and is excluded
from the default retrieval. The fictional documents do not represent company policy or real company data.

The demo uses deterministic keyword-hash vectors in the real Chroma database and returns quoted passages.
It is a workflow demonstration, not an LLM or a measurement of semantic search quality.

## OpenAI mode

Copy `.env.example` to `.env`, add your own key locally and restart the app. Do not commit `.env`.
Choose **OpenAI** and upload documents in **Document library**. OpenAI and demo data use separate storage directories.
The original pipeline's defaults remain `text-embedding-3-small` and `gpt-4o-mini`.

In this mode, extracted document text is sent to OpenAI for embeddings and retrieved passages are sent for answer generation.
Indexing runs only after the upload form is submitted. Identical PDF content is skipped without another embedding call.

## What changed from the original

| Original behaviour | Current behaviour |
| --- | --- |
| Upload processing could run again on every Streamlit interaction | Explicit submission plus SHA-256 deduplication |
| Filename and page metadata only | Title, owner, document type, version, tags and review dates |
| All stored documents could be retrieved | Reviewed, complete, current documents by default; archived documents excluded |
| Every retrieved item was labelled as an answer source | Separate cited passages and all retrieved passages |
| Prompt asked the model to stay within context | Structured output and source-ID validation, plus an insufficient-evidence status |
| No knowledge maintenance view | Document register, metadata editor, review queue and change history |

## Data flow

```text
PDF → page text → overlapping chunks → embeddings → Chroma
                    ↓
          SQLite document register
                    ↓
Eligible documents → retrieval → structured answer → cited passages
```

The register is authoritative for document ownership and review status. Metadata edits do not re-embed content.
Imports are marked ready only after the expected chunks exist. Failed imports remain excluded and can be retried.
Content hashes identify PDF versions; a changed file produces a different document record. Older records can be archived.
Original PDFs, chunk references and local metadata change events remain available for inspection.

## Verification

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Tests exercise the real local PDF extraction, Chroma persistence, SQLite catalog, filtering, duplicate uploads,
failed imports, source-ID checks and Streamlit interaction. OpenAI calls are mocked in automated tests.
No live OpenAI evaluation is implied by these tests. See [verification results](docs/VERIFICATION.md) for observed results.

## Project layout

- `app.py`: Streamlit interface for questions, document metadata and the review queue.
- `knowledge_workbench/core.py`: metadata rules, answer schema and source-ID validation.
- `knowledge_workbench/store.py`: PDF ingestion, Chroma retrieval and the SQLite document register.
- `knowledge_workbench/providers.py`: OpenAI integration and the API-free local demo.
- `knowledge_workbench/demo.py`: fictional example PDFs generated locally.
- `tests/test_workbench.py`: automated checks for the processing chain and interface.
- [Finnish learning notes](docs/OPPIMINEN_FI.md): a walkthrough of the design and exercises.

## Scope and next steps

- A source identifier proves that a passage was retrieved; it does not prove that the answer is supported by it.
  The app therefore does not promise hallucination-free answers.
- Document metadata and review status are self-declared. This is a local single-user prototype without authentication,
  access-control enforcement, OCR, an immutable audit log or automatic version supersession.
- Next, evaluate live retrieval and answers with a labelled question set, including missing information and conflicting versions.
  Measure retrieval recall, citation support and appropriate abstention before claiming answer accuracy.

Developed by Einojuhani Nurmi with AI coding assistance. The verification notes distinguish automated checks
from capabilities that still need live evaluation.

References: [Chroma add data](https://docs.trychroma.com/docs/collections/add-data),
[Chroma retrieval](https://docs.trychroma.com/docs/querying-collections/query-and-get),
[Streamlit forms](https://docs.streamlit.io/develop/concepts/architecture/forms),
[OpenAI structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=chat).
