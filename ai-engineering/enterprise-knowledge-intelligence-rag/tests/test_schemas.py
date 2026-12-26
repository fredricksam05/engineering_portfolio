from app.schemas import AskRequest


def test_ask_request_accepts_question():
    request = AskRequest(question="What is the retention policy?")
    assert request.question.startswith("What")


def test_ask_request_rejects_too_short_question():
    import pytest
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        AskRequest(question="hi")
