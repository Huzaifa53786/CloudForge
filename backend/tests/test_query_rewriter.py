
import pytest

from app.services.query_rewriter import (
    requires_context_rewrite,
)


@pytest.mark.parametrize(
    "question",
    [
        "Which of these projects used LangGraph?",
        "What role did it play?",
        "Explain its architecture.",
        "What about the second one?",
        "Which tools did they use?",
        "How about that project?",
        "What technologies were used in the former?",
    ],
)
def test_contextual_questions_require_rewriting(question):

    assert requires_context_rewrite(question) is True


@pytest.mark.parametrize(
    "question",
    [
        "What is Retrieval Augmented Generation?",
        "Explain supervised learning.",
        "Which project involved PostgreSQL?",
        "Who founded Microsoft?",
        "What is CloudForge?",
    ],
)
def test_standalone_questions_do_not_require_rewriting(question):

    assert requires_context_rewrite(question) is False


def test_empty_question_does_not_require_rewriting():

    assert requires_context_rewrite("") is False


def test_non_string_question_does_not_require_rewriting():

    assert requires_context_rewrite(None) is False
