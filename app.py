from __future__ import annotations

from datetime import date
import json
import os
from pathlib import Path

from dotenv import load_dotenv
import streamlit as st

from knowledge_workbench.core import DOC_TYPES, STATUSES, DocumentMetadata, KnowledgeError
from knowledge_workbench.demo import seed_demo
from knowledge_workbench.providers import DemoProvider, OpenAIProvider
from knowledge_workbench.store import KnowledgeStore

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / '.env')
st.set_page_config(page_title='Knowledge Workbench', page_icon='📚', layout='wide')


@st.cache_resource
def get_store(mode, chat_model, embedding_model, data_root):
    provider = DemoProvider() if mode == 'Local demo' else OpenAIProvider(chat_model=chat_model, embedding_model=embedding_model)
    return KnowledgeStore(Path(data_root), provider)


def clear_answer():
    st.session_state.pop('last_answer', None)


def metadata_fields(prefix, existing=None):
    existing = existing or {}
    title = st.text_input('Title', value=existing.get('title', ''), key=prefix + '_title')
    left, right = st.columns(2)
    owner = left.text_input('Owner / team', value=existing.get('owner', ''), key=prefix + '_owner')
    version = right.text_input('Document version', value=existing.get('version', ''), key=prefix + '_version')
    doc_type = left.selectbox('Document type', DOC_TYPES,
                              index=DOC_TYPES.index(existing.get('doc_type', 'Other')), key=prefix + '_type')
    status = right.selectbox('Review status', STATUSES,
                              index=STATUSES.index(existing.get('status', 'Draft')), key=prefix + '_status')
    reviewed_on = left.text_input('Last review (YYYY-MM-DD)', value=existing.get('reviewed_on', ''), key=prefix + '_reviewed')
    review_due = right.text_input('Next review (YYYY-MM-DD)', value=existing.get('review_due', ''), key=prefix + '_due')
    tags = st.text_input('Topics / tags', value=existing.get('tags', ''), key=prefix + '_tags')
    return dict(title=title, owner=owner, version=version, doc_type=doc_type, status=status,
                reviewed_on=reviewed_on, review_due=review_due, tags=tags)


st.title('Knowledge Workbench')
st.caption('Organize expert documents, track reviews, and ask questions with visible sources.')
for level, message in st.session_state.pop('flash_messages', []):
    getattr(st, level)(message)
mode = st.sidebar.radio('Mode', ['Local demo', 'OpenAI'])
if mode == 'Local demo':
    st.sidebar.caption('Runs locally without an API key. Uses keyword vectors and quoted passages, not an AI model.')
else:
    st.sidebar.caption('Extracted text and questions are sent to OpenAI. Original PDFs and the index stay on this computer.')

try:
    store = get_store(mode, os.getenv('OPENAI_CHAT_MODEL', 'gpt-4o-mini'),
                      os.getenv('OPENAI_EMBEDDING_MODEL', 'text-embedding-3-small'),
                      os.getenv('KNOWLEDGE_DATA_DIR', str(ROOT / 'data')))
except KnowledgeError as exc:
    st.error(str(exc))
    st.stop()

if st.session_state.get('active_namespace') != store.provider.namespace:
    clear_answer()
    st.session_state['active_namespace'] = store.provider.namespace

if mode == 'Local demo' and st.sidebar.button('Load example documents', type='primary'):
    with st.spinner('Preparing fictional example documents...'):
        seed_demo(store)
    clear_answer()
    st.rerun()

documents = store.documents()
review_queue = [doc for doc in documents if doc['status'] != 'Archived' and doc['issues']]
eligible = store.eligible_documents()
c1, c2, c3 = st.columns(3)
c1.metric('Documents', len(documents))
c2.metric('Reviewed and current', len(eligible))
c3.metric('Need attention', len(review_queue))
ask_tab, library_tab, review_tab = st.tabs(['Ask', 'Document library', 'Review queue'])

with ask_tab:
    with st.form('ask_form'):
        question = st.text_input('Ask about your documents', placeholder='Where should API keys be stored?', max_chars=2000)
        left, right = st.columns(2)
        doc_type = left.selectbox('Document type filter', ['All', *DOC_TYPES])
        owner = right.selectbox('Owner filter', ['All', *sorted({doc['owner'] for doc in documents if doc['owner']})])
        reviewed_only = st.checkbox('Use only reviewed documents with complete, current metadata', value=True)
        submitted = st.form_submit_button('Find an answer', type='primary')
    if submitted:
        try:
            with st.spinner('Finding document passages...'):
                st.session_state['last_answer'] = store.ask(question, reviewed_only=reviewed_only, doc_type=doc_type, owner=owner)
        except KnowledgeError as exc:
            clear_answer()
            st.error(str(exc))
        except Exception:
            clear_answer()
            st.error('The request could not be completed. Check the provider configuration and try again.')
    result = st.session_state.get('last_answer')
    if result:
        st.subheader('Answer' if result['status'] == 'answered' else 'More information needed')
        st.text(result['answer'])
        st.caption(result['provider'] + ' · ' + result['created_at'])
        if result['cited_sources']:
            st.subheader('Cited passages')
            for source in result['cited_sources']:
                with st.expander(f"[{source['source_id']}] {source['file']} — page {source['page']} · v{source['version']}", expanded=True):
                    st.caption(f"Owner: {source['owner'] or 'Not assigned'} · Status: {source['status']} · Review due: {source['review_due'] or 'Not set'}")
                    st.text(source['text'])
        with st.expander('All retrieved passages'):
            for source in result['retrieved_sources']:
                st.write(f"[{source['source_id']}] {source['file']} — page {source['page']}")
                st.text(source['text'])
        st.download_button('Download answer and evidence', json.dumps(result, ensure_ascii=False, indent=2),
                           file_name='knowledge-answer.json', mime='application/json')
    elif not eligible:
        st.info('Load the example documents or add a PDF in Document library. Reviewed documents need an owner, version and review dates.')

with library_tab:
    st.subheader('Document register')
    if documents:
        rows = [{key: doc[key] for key in ('title', 'filename', 'owner', 'doc_type', 'status', 'version',
                                          'reviewed_on', 'review_due', 'page_count', 'chunk_count', 'index_state')} for doc in documents]
        st.dataframe(rows, hide_index=True, width='stretch')
        st.download_button('Export document register', json.dumps(rows, ensure_ascii=False, indent=2),
                           file_name='document-register.json', mime='application/json')

    with st.expander('Add PDF documents', expanded=not documents):
        st.caption('Indexing happens only when you submit this form. Identical PDF contents are not embedded again.')
        with st.form('upload_form'):
            uploads = st.file_uploader('PDF files', type=['pdf'], accept_multiple_files=True)
            values = metadata_fields('upload')
            st.caption('For several files, leave Title blank to use each filename. The other metadata applies to all selected files.')
            upload_submitted = st.form_submit_button('Add to knowledge base')
        if upload_submitted:
            if not uploads:
                st.error('Select at least one PDF.')
            else:
                notices = []
                for upload in uploads:
                    try:
                        current = {**values, 'title': values['title'].strip() or Path(upload.name).stem}
                        with st.spinner('Indexing ' + upload.name):
                            outcome = store.ingest(upload.getvalue(), upload.name, DocumentMetadata(**current))
                        clear_answer()
                        doc = outcome['document']
                        notices.append(('success', ('Added: ' if outcome['created'] else 'Already indexed: ') + doc['filename']))
                        if doc['empty_pages']:
                            notices.append(('warning', 'No readable text on pages: ' + ', '.join(map(str, doc['empty_pages'])) + '. These pages were not indexed.'))
                    except KnowledgeError as exc:
                        notices.append(('error', upload.name + ': ' + str(exc)))
                st.session_state['flash_messages'] = notices
                st.rerun()

    if documents:
        with st.expander('Review or update a document'):
            chosen = st.selectbox('Document', [doc['doc_id'] for doc in documents],
                                  format_func=lambda value: next(f"{d['title']} · {d['filename']} · {d['doc_id'][:8]}" for d in documents if d['doc_id'] == value))
            doc = store.document(chosen)
            with st.form('edit_' + chosen):
                updated_values = metadata_fields('edit_' + chosen, doc)
                updated = st.form_submit_button('Save metadata')
            if updated:
                try:
                    store.update_metadata(chosen, DocumentMetadata(**updated_values))
                    clear_answer()
                    st.rerun()
                except KnowledgeError as exc:
                    st.error(str(exc))
            try:
                st.download_button('Download original PDF', store.original(chosen), file_name=doc['filename'], mime='application/pdf')
            except OSError:
                st.info('The original PDF is unavailable; retry the import if it was interrupted.')

with review_tab:
    st.subheader('Knowledge that needs attention')
    if review_queue:
        st.dataframe([{'Title': doc['title'], 'Owner': doc['owner'] or 'Unassigned', 'Status': doc['status'],
                       'Issues': '; '.join(doc['issues'])} for doc in review_queue], hide_index=True, width='stretch')
        st.caption('Use Document library → Review or update a document to assign an owner, complete metadata or record a review.')
    else:
        st.success('No active documents currently require attention.')
    with st.expander('Change history'):
        for event in store.events():
            st.write(event['created_at'] + ' · ' + event['action'] + ' · ' + event['doc_id'][:12])
            st.json(json.loads(event['details_json']))
