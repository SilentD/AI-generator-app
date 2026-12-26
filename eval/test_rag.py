from unittest.mock import patch
from controllers.chat_controller import ask_my_notes

FAKE_NOTES = [
    {
        "title": "Meeting - 26 Dec",
        "summary": "Dumisani to send report",
        "raw_text": "Dumisani, send report by 2027-01-09",
        "source_type": "text",
        "created_at": "2026-12-26",
    },
    {
        "title": "Study",
        "summary": "Finish README",
        "raw_text": "Finish README by 2027-01-02",
        "source_type": "text",
        "created_at": "2026-12-26",
    },
]


def test_rag_answers_from_notes():
    with (
        patch("controllers.chat_controller.search_note", return_value=FAKE_NOTES),
        patch(
            "utils.groq_client.ask_with_groq",
            return_value=("Dumisani must send report by 2027-01-09 [Note 1]", None),
        ),
        patch("controllers.chat_controller.save_chat", return_value={"_id": "chat1"}),
        patch("controllers.chat_controller.log_chat_ask", return_value=True),
    ):
        answer, sources, err = ask_my_notes("user123", "What is Dumisani doing?")

    assert err is None
    assert "Dumisani" in answer
    assert len(sources) == 2
    assert sources[0]["title"] == "Meeting - 26 Dec"


def test_rag_no_result_says_so():
    with (
        patch("controllers.chat_controller.search_note", return_value=[]),
        patch("controllers.chat_controller.save_chat", return_value={"_id": "chat1"}),
        patch("controllers.chat_controller.log_chat_no_result", return_value=True),
    ):
        answer, sources, err = ask_my_notes("user123", "What is capital of France?")

    assert answer == "I don't have that in your notes."
    assert sources == []
    assert err is None


def test_rag_empty_question_blocked():
    answer, _, err = ask_my_notes("user123", "")
    assert answer is None
    assert "Ask a question" in err


def test_rag_too_short_blocked():
    answer, _, err = ask_my_notes("user123", "hi")
    assert answer is None


def test_rag_never_leaks_other_user():
    with (
        patch("controllers.chat_controller.search_note", return_value=[]) as mock_search,
        patch("controllers.chat_controller.save_chat", return_value={"_id": "chat1"}),
        patch("controllers.chat_controller.log_chat_no_result", return_value=True),
    ):
        ask_my_notes("user_B", "What is Dumisani doing?")

    mock_search.assert_called_once()
    called_owner = mock_search.call_args[0][0]
    assert called_owner == "user_B"
    assert called_owner != "user_A"


