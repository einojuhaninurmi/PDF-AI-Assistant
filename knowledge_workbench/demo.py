from datetime import date, timedelta
from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from .core import DocumentMetadata


def make_pdf(title, paragraphs):
    stream = BytesIO()
    styles = getSampleStyleSheet()
    story = [Paragraph(title, styles['Title']), Spacer(1, 16)]
    for text in paragraphs:
        story.extend([Paragraph(text, styles['BodyText']), Spacer(1, 12)])
    SimpleDocTemplate(stream, pagesize=A4, invariant=1).build(story)
    return stream.getvalue()


def demo_documents():
    today = date.today()
    reviewed = dict(status='Reviewed', reviewed_on=today.isoformat(), review_due=(today + timedelta(days=90)).isoformat())
    return [
        ('architecture_guideline.pdf', make_pdf('Demo Architecture Guideline', [
            'Fictional portfolio material. This is not a policy from UPM or any other employer.',
            'Store API keys in environment variables or an approved secret store. Never commit API keys to Git.',
            'Test a deployment in staging before production. Record the software version and a rollback plan.',
        ]), DocumentMetadata('Demo Architecture Guideline', owner='Architecture team', doc_type='Architecture guideline',
                             version='1.2', tags='secrets, deployment', **reviewed)),
        ('developer_cookbook.pdf', make_pdf('Demo Developer Cookbook', [
            'Fictional portfolio material. The Platform team maintains this developer cookbook.',
            'A deployment log must contain the timestamp, owner, software version, environment and test result.',
            'If a document changes, keep the previous version available for comparison and record why the change was made.',
        ]), DocumentMetadata('Demo Developer Cookbook', owner='Platform team', doc_type='Developer cookbook',
                             version='2.0', tags='logging, versions', **reviewed)),
        ('migration_notes.pdf', make_pdf('Draft Migration Notes', [
            'Fictional portfolio material. These migration notes are a draft and have not been reviewed.',
            'The migration schedule has not been agreed. Assign an owner and review this note before using it as guidance.',
        ]), DocumentMetadata('Draft Migration Notes', doc_type='Other', status='Draft', tags='migration')),
    ]


def seed_demo(store):
    return [store.ingest(content, filename, metadata) for filename, content, metadata in demo_documents()]
