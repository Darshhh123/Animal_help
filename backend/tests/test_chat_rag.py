import pytest
from fastapi import HTTPException

from app import main
from app.agents import nodes
from app.agents.graph import run_agent
from app.rag import retriever


def test_retriever_returns_relevant_document_metadata(monkeypatch):
    monkeypatch.setattr(retriever, 'embed_texts', lambda texts: [[0.1, 0.2]])
    monkeypatch.setattr(
        retriever,
        'search_chunks',
        lambda embedding, limit: {
            'documents': [['Keep fresh water available.']],
            'metadatas': [[{'source_filename': 'dog-care.pdf', 'page_number': 3}]],
            'distances': [[0.12]],
        },
    )

    results = retriever.retrieve('How can I prevent dehydration?')

    assert results[0]['content'] == 'Keep fresh water available.'
    assert results[0]['source_filename'] == 'dog-care.pdf'
    assert results[0]['page_number'] == 3


def test_retriever_handles_empty_results(monkeypatch):
    monkeypatch.setattr(retriever, 'embed_texts', lambda texts: [[0.1, 0.2]])
    monkeypatch.setattr(
        retriever,
        'search_chunks',
        lambda embedding, limit: {'documents': [[]], 'metadatas': [[]], 'distances': [[]]},
    )

    assert retriever.retrieve('Question without matching content') == []


def test_chat_answer_contains_document_source(monkeypatch):
    chunks = [{
        'content': 'Offer small amounts of water frequently.',
        'source_filename': 'pet-first-aid.pdf',
        'page_number': 7,
    }]
    monkeypatch.setattr(nodes, 'search_pet_care_knowledge', lambda question: chunks)
    monkeypatch.setattr(nodes, '_call_gemini', lambda prompt: 'Offer water frequently.')

    state = run_agent('How should I help my dog?')

    assert state['used_rag'] is True
    assert state['sources'] == [{'filename': 'pet-first-aid.pdf', 'page_number': 7}]
    assert 'pet-first-aid.pdf' in state['answer']
    assert 'page 7' in state['answer']


def test_chat_handles_gemini_failure(monkeypatch):
    monkeypatch.setattr(main, 'run_agent', lambda message: (_ for _ in ()).throw(RuntimeError('Gemini unavailable')))

    with pytest.raises(HTTPException) as error:
        main.chat(main.ChatRequest(message='What should I feed my dog?'))

    assert error.value.status_code == 502
