from __future__ import annotations

from contextlib import contextmanager, closing
from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import threading

from .core import DocumentMetadata, KnowledgeError, pdf_chunks, quality_issues


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


class KnowledgeStore:
    """SQLite is the authoritative document register; Chroma stores immutable content chunks.

    Only documents marked ready in the register can be retrieved. A failed or
    interrupted vector import therefore cannot become a queryable document.
    Metadata changes do not require new embeddings.
    """

    def __init__(self, root, provider):
        import chromadb
        from chromadb.config import Settings

        self.provider = provider
        self.root = Path(root) / provider.namespace
        self.root.mkdir(parents=True, exist_ok=True)
        self.originals = self.root / 'originals'
        self.originals.mkdir(exist_ok=True)
        self.db_path = self.root / 'catalog.sqlite3'
        self.lock = threading.RLock()
        self.client = chromadb.PersistentClient(path=str(self.root / 'vectors'), settings=Settings(anonymized_telemetry=False))
        self.collection = self.client.get_or_create_collection(
            name='expert_knowledge_v1', embedding_function=None, metadata={'hnsw:space': 'cosine'},
        )
        with self.db() as conn:
            conn.executescript('''
                CREATE TABLE IF NOT EXISTS documents (
                    doc_id TEXT PRIMARY KEY, filename TEXT NOT NULL, metadata_json TEXT NOT NULL,
                    page_count INTEGER NOT NULL, chunk_count INTEGER NOT NULL, empty_pages_json TEXT NOT NULL,
                    index_state TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL,
                    doc_id TEXT NOT NULL, action TEXT NOT NULL, details_json TEXT NOT NULL);
            ''')

    @contextmanager
    def db(self):
        with closing(sqlite3.connect(self.db_path, timeout=15)) as conn:
            conn.row_factory = sqlite3.Row
            with conn:
                yield conn

    @staticmethod
    def _document(row):
        value = dict(row)
        value.update(json.loads(value.pop('metadata_json')))
        value['empty_pages'] = json.loads(value.pop('empty_pages_json'))
        value['issues'] = quality_issues(value)
        return value

    @staticmethod
    def _event(conn, doc_id, action, details):
        conn.execute('INSERT INTO events(created_at,doc_id,action,details_json) VALUES (?,?,?,?)',
                     (now(), doc_id, action, json.dumps(details, ensure_ascii=False)))

    def documents(self):
        with self.db() as conn:
            return [self._document(row) for row in conn.execute('SELECT * FROM documents ORDER BY updated_at DESC,doc_id')]

    def document(self, doc_id):
        with self.db() as conn:
            row = conn.execute('SELECT * FROM documents WHERE doc_id=?', (doc_id,)).fetchone()
            return self._document(row) if row else None

    def ingest(self, content: bytes, filename: str, metadata: DocumentMetadata):
        metadata = metadata.normalized()
        parsed = pdf_chunks(content, filename)
        doc_id = parsed['doc_id']
        with self.lock:
            existing = self.document(doc_id)
            if existing and existing['index_state'] == 'ready':
                return {'created': False, 'document': existing}
            with self.db() as conn:
                stamp = now()
                conn.execute('''INSERT INTO documents VALUES (?,?,?,?,?,?,?,?,?)
                    ON CONFLICT(doc_id) DO UPDATE SET filename=excluded.filename,metadata_json=excluded.metadata_json,
                    page_count=excluded.page_count,chunk_count=excluded.chunk_count,empty_pages_json=excluded.empty_pages_json,
                    index_state=excluded.index_state,updated_at=excluded.updated_at''',
                    (doc_id, parsed['filename'], json.dumps(asdict(metadata), ensure_ascii=False), parsed['page_count'],
                     len(parsed['chunks']), json.dumps(parsed['empty_pages']), 'indexing', stamp, stamp))
                self._event(conn, doc_id, 'index_started', {'chunks': len(parsed['chunks'])})
            try:
                # Retry also removes remnants of an interrupted or failed import.
                self.collection.delete(where={'doc_id': doc_id})
                (self.originals / f'{doc_id}.pdf').write_bytes(content)
                for start in range(0, len(parsed['chunks']), 64):
                    batch = parsed['chunks'][start:start + 64]
                    texts = [chunk['text'] for chunk in batch]
                    embeddings = self.provider.embed(texts)
                    if len(embeddings) != len(batch):
                        raise KnowledgeError('The embedding response did not match the input batch.')
                    self.collection.add(ids=[c['id'] for c in batch], documents=texts,
                                        metadatas=[c['metadata'] for c in batch], embeddings=embeddings)
                stored = self.collection.get(where={'doc_id': doc_id}, include=[])
                if len(stored['ids']) != len(parsed['chunks']):
                    raise KnowledgeError('Not all chunks were stored. Import remains unavailable for retrieval.')
                with self.db() as conn:
                    conn.execute('UPDATE documents SET index_state=?,updated_at=? WHERE doc_id=?', ('ready', now(), doc_id))
                    self._event(conn, doc_id, 'index_completed', {'chunks': len(parsed['chunks']),
                                                              'empty_pages': parsed['empty_pages']})
            except Exception:
                with self.db() as conn:
                    conn.execute('UPDATE documents SET index_state=?,updated_at=? WHERE doc_id=?', ('failed', now(), doc_id))
                    self._event(conn, doc_id, 'index_failed', {'retry_available': True})
                # Failure details can contain provider URLs or secrets; do not persist or expose them.
                raise KnowledgeError('Indexing failed. Check the provider configuration and retry the same PDF.') from None
        return {'created': True, 'document': self.document(doc_id)}

    def update_metadata(self, doc_id, metadata: DocumentMetadata):
        metadata = metadata.normalized()
        with self.lock, self.db() as conn:
            previous = conn.execute('SELECT metadata_json FROM documents WHERE doc_id=?', (doc_id,)).fetchone()
            if not previous:
                raise KnowledgeError('Document not found.')
            conn.execute('UPDATE documents SET metadata_json=?,updated_at=? WHERE doc_id=?',
                         (json.dumps(asdict(metadata), ensure_ascii=False), now(), doc_id))
            self._event(conn, doc_id, 'metadata_updated', {'before': json.loads(previous[0]), 'after': asdict(metadata)})

    def eligible_documents(self, reviewed_only=True, doc_type='All', owner='All'):
        result = []
        for doc in self.documents():
            if doc['index_state'] != 'ready' or doc['status'] == 'Archived':
                continue
            if reviewed_only and (doc['status'] != 'Reviewed' or doc['issues']):
                continue
            if doc_type != 'All' and doc['doc_type'] != doc_type:
                continue
            if owner != 'All' and doc['owner'] != owner:
                continue
            result.append(doc)
        return result

    def search(self, question, reviewed_only=True, doc_type='All', owner='All', top_k=5):
        if not isinstance(question, str) or not 1 <= len(question.strip()) <= 2000:
            raise KnowledgeError('Enter a question of 1–2000 characters.')
        if not isinstance(top_k, int) or isinstance(top_k, bool) or not 1 <= top_k <= 10:
            raise KnowledgeError('Choose between 1 and 10 passages.')
        with self.lock:
            docs = self.eligible_documents(reviewed_only, doc_type, owner)
            if not docs:
                return []
            by_id = {doc['doc_id']: doc for doc in docs}
            result = self.collection.query(query_embeddings=self.provider.embed([question]),
                                           n_results=min(top_k, sum(d['chunk_count'] for d in docs)),
                                           where={'doc_id': {'$in': list(by_id)}},
                                           include=['documents', 'metadatas', 'distances'])
            sources = []
            for i, chunk_id in enumerate(result['ids'][0]):
                meta = result['metadatas'][0][i]
                doc = by_id[meta['doc_id']]
                sources.append({'source_id': f'S{i + 1}', 'doc_id': doc['doc_id'], 'chunk_id': chunk_id,
                                'file': doc['filename'], 'page': meta['page'], 'text': result['documents'][0][i],
                                'title': doc['title'], 'owner': doc['owner'], 'version': doc['version'],
                                'status': doc['status'], 'reviewed_on': doc['reviewed_on'],
                                'review_due': doc['review_due'], 'distance': float(result['distances'][0][i])})
            return sources

    def ask(self, question, **filters):
        with self.lock:
            sources = self.search(question, **filters)
            if sources:
                result = self.provider.answer(question, sources)
            else:
                result = {'status': 'insufficient', 'answer': 'No documents match the selected review and metadata filters.', 'citations': []}
            return {'question': question, 'created_at': now(), 'provider': self.provider.label, **result,
                    'cited_sources': [s for s in sources if s['source_id'] in result['citations']],
                    'retrieved_sources': sources}

    def events(self, limit=50):
        with self.db() as conn:
            return [dict(row) for row in conn.execute('SELECT * FROM events ORDER BY event_id DESC LIMIT ?', (limit,))]

    def original(self, doc_id):
        if not self.document(doc_id):
            raise KnowledgeError('Document not found.')
        return (self.originals / f'{doc_id}.pdf').read_bytes()
