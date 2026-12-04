from __future__ import annotations

import hashlib
import json
import math
import os

from .core import KnowledgeError, answer_schema, messages, tokens, validate_answer


class DemoProvider:
    """Deterministic local token hashing and quotation, not an LLM or semantic benchmark."""

    namespace = 'demo_hash_v1'
    label = 'Local demo: keyword vectors and quoted passages'

    def embed(self, texts):
        vectors = []
        for text in texts:
            vector = [0.0] * 256
            for token in tokens(text):
                slot = int.from_bytes(hashlib.sha256(token.encode()).digest()[:4], 'big') % len(vector)
                vector[slot] += 1
            norm = math.sqrt(sum(x * x for x in vector))
            if norm:
                vector = [x / norm for x in vector]
            else:
                vector[0] = 1.0
            vectors.append(vector)
        return vectors

    def answer(self, question, sources):
        messages(question, sources)
        matches = [s for s in sources if tokens(question) & tokens(s['text'])]
        if not matches:
            return {'status': 'insufficient', 'answer': 'The available passages do not contain matching information.', 'citations': []}
        matches = matches[:2]
        result = {'status': 'answered',
                  'answer': 'Local demo — matching passages (quoted, not an AI-generated answer):\n\n' +
                            '\n\n'.join(f"[{s['source_id']}] {s['text']}" for s in matches),
                  'citations': [s['source_id'] for s in matches]}
        return validate_answer(result, sources)


class OpenAIProvider:
    def __init__(self, api_key=None, chat_model=None, embedding_model=None):
        from openai import OpenAI
        key = api_key or os.getenv('OPENAI_API_KEY')
        if not key:
            raise KnowledgeError('Set OPENAI_API_KEY in the local .env file, or use Local demo mode.')
        self.client = OpenAI(api_key=key, timeout=60, max_retries=1)
        self.chat_model = chat_model or os.getenv('OPENAI_CHAT_MODEL', 'gpt-4o-mini')
        self.embedding_model = embedding_model or os.getenv('OPENAI_EMBEDDING_MODEL', 'text-embedding-3-small')
        self.namespace = 'openai_' + hashlib.sha256(self.embedding_model.encode()).hexdigest()[:16]
        self.label = f'OpenAI: {self.embedding_model} / {self.chat_model}'

    def embed(self, texts):
        response = self.client.embeddings.create(model=self.embedding_model, input=list(texts))
        return [row.embedding for row in sorted(response.data, key=lambda row: row.index)]

    def answer(self, question, sources):
        if not sources:
            return {'status': 'insufficient', 'answer': 'No eligible document passages were found.', 'citations': []}
        response = self.client.chat.completions.create(
            model=self.chat_model,
            messages=messages(question, sources),
            response_format=answer_schema(s['source_id'] for s in sources),
            temperature=0,
            max_tokens=1200,
        )
        message = response.choices[0].message
        if getattr(message, 'refusal', None) or not message.content:
            raise KnowledgeError('The model could not provide a structured answer.')
        return validate_answer(message.content, sources)
