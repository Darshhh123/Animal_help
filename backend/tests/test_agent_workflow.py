from app.agents import nodes
from app.agents.graph import run_agent


def test_general_route_uses_gemini(monkeypatch):
    monkeypatch.setattr(nodes, '_call_gemini', lambda prompt: 'Hello from AnimalCare AI.')

    state = run_agent('Hello there')

    assert state['intent'] == 'GENERAL_CHAT'
    assert state['answer'] == 'Hello from AnimalCare AI.'
    assert state['action_status'] == 'none'


def test_appointment_route_asks_for_missing_fields():
    state = run_agent('I want to book an appointment for my dog')

    assert state['intent'] == 'BOOK_APPOINTMENT'
    assert state['action_status'] == 'missing_information'
    assert 'pet name' in state['answer']
    assert 'owner name' in state['answer']


def test_all_appointment_details_route_to_booking_without_rag(monkeypatch):
    monkeypatch.setattr(nodes, 'search_pet_care_knowledge', lambda question: (_ for _ in ()).throw(AssertionError('RAG must not run for appointments')))
    monkeypatch.setattr(nodes, 'check_availability', lambda appointment_date, appointment_time: {'available': True, 'status': 'available', 'message': 'The clinic slot is available.'})
    state = run_agent(
        'I have dog, Sheru, my name is Mayank Deshmukh, routine checkup, 15 November 2099, afternoon 2.'
    )

    assert state['intent'] == 'BOOK_APPOINTMENT'
    assert state['action_status'] == 'confirmation_required'
    assert 'Sheru' in state['answer']
    assert 'Mayank Deshmukh' in state['answer']
    assert '14:00' in state['answer']


def test_appointment_details_are_retained_per_session(monkeypatch):
    monkeypatch.setattr(nodes, 'check_availability', lambda appointment_date, appointment_time: {'available': True, 'status': 'available', 'message': 'The clinic slot is available.'})
    first = run_agent('I want to book an appointment for my dog named Bella', 'session-a')
    second = run_agent('My name is Alice, grooming on 2099-12-30 at 10:00', 'session-a')

    assert first['action_status'] == 'missing_information'
    assert second['action_status'] == 'confirmation_required'
    assert 'Bella' in second['answer']
    assert 'Alice' in second['answer']
    other = run_agent('yes', 'session-b')
    assert other['intent'] == 'GENERAL_CHAT'


def test_confirmation_calls_booking_tool_and_clears_session(monkeypatch):
    monkeypatch.setattr(nodes, 'check_availability', lambda appointment_date, appointment_time: {'available': True, 'status': 'available', 'message': 'The clinic slot is available.'})
    calls = []
    monkeypatch.setattr(nodes, 'book_appointment', lambda **fields: calls.append(fields) or {'success': True, 'status': 'completed', 'booking_id': 'AC-1234ABCD', 'message': 'Appointment booked successfully.'})

    run_agent('Book a dog named Bella for owner Alice, grooming on 2099-12-30 at 10:00', 'session-confirm')
    state = run_agent('yes', 'session-confirm')

    assert calls[0]['pet_name'] == 'Bella'
    assert state['action_status'] == 'completed'
    assert state['clear_booking'] is True


def test_declined_booking_is_not_saved(monkeypatch):
    monkeypatch.setattr(nodes, 'check_availability', lambda appointment_date, appointment_time: {'available': True, 'status': 'available', 'message': 'The clinic slot is available.'})
    monkeypatch.setattr(nodes, 'book_appointment', lambda **fields: (_ for _ in ()).throw(AssertionError('booking must not run')))

    run_agent('Book a dog named Bella for owner Alice, grooming on 2099-12-30 at 10:00', 'session-decline')
    state = run_agent('no thanks', 'session-decline')

    assert state['action_status'] == 'declined'


def test_rag_route_handles_empty_retrieval(monkeypatch):
    monkeypatch.setattr(nodes, 'search_pet_care_knowledge', lambda question: [])
    prompts = []
    monkeypatch.setattr(nodes, '_call_gemini', lambda prompt: prompts.append(prompt) or 'Insufficient information.')

    state = run_agent('What should I know about dog care?')

    assert state['intent'] == 'PET_CARE_QUESTION'
    assert state['used_rag'] is False
    assert state['sources'] == []
    assert 'no relevant context' in prompts[0].lower()


def test_rag_route_propagates_gemini_failure(monkeypatch):
    monkeypatch.setattr(nodes, 'search_pet_care_knowledge', lambda question: [])

    def fail(prompt):
        raise RuntimeError('Gemini unavailable')

    monkeypatch.setattr(nodes, '_call_gemini', fail)

    try:
        run_agent('What are common cat symptoms?')
    except RuntimeError as error:
        assert str(error) == 'Gemini unavailable'
    else:
        raise AssertionError('Gemini failure was not propagated')
