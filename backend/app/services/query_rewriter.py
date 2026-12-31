
"""
CloudForge - Contextual Query Rewriter

Converts ambiguous follow-up questions into standalone
retrieval queries using recent conversation history.

Important:
Conversation history is used only to resolve references.
It is NOT treated as document evidence.
"""

import logging
import os
import re

from dotenv import load_dotenv
from openai import OpenAI


load_dotenv()

logger = logging.getLogger("cloudforge.query_rewriter")


# --------------------------------------------------
# CONTEXT REFERENCE DETECTION
# --------------------------------------------------

CONTEXT_REFERENCE_PATTERN = re.compile(
    r"\b(?:"
    r"it|its|they|them|their|"
    r"this|that|these|those|"
    r"former|latter|previous|above|same|"
    r"another|both|either|"
    r"the first one|the second one|the third one|"
    r"the last one|which one|"
    r"what about|how about|"
    r"what role|what tools|what architecture|"
    r"and how|and why|and which"
    r")\b",
    re.IGNORECASE,
)


def requires_context_rewrite(question: str) -> bool:
    """
    Check whether a question probably depends on
    previous conversational context.
    """

    if not isinstance(question, str):
        return False

    return bool(
        CONTEXT_REFERENCE_PATTERN.search(question)
    )


# --------------------------------------------------
# QUERY REWRITER
# --------------------------------------------------

class QueryRewriter:

    def __init__(self):

        endpoint = os.getenv(
            "AZURE_OPENAI_BASE_URL"
        )

        api_key = os.getenv(
            "AZURE_OPENAI_API_KEY"
        )

        deployment = os.getenv(
            "AZURE_OPENAI_CHAT_DEPLOYMENT"
        )

        if not endpoint:
            raise RuntimeError(
                "Azure OpenAI endpoint is missing."
            )

        if not api_key:
            raise RuntimeError(
                "Azure OpenAI API key is missing."
            )

        if not deployment:
            raise RuntimeError(
                "Azure OpenAI chat deployment is missing."
            )

        self.deployment = deployment

        self.client = OpenAI(
            api_key=api_key,
            base_url=endpoint.rstrip("/") + "/",
            timeout=25.0,
            max_retries=1,
        )

    def rewrite(
        self,
        question: str,
        conversation_history: list[dict[str, str]] | None = None,
    ) -> str:
        """
        Rewrite an ambiguous follow-up question
        into a standalone retrieval query.

        If no contextual reference is detected,
        return the original question without calling Azure.
        """

        if not isinstance(question, str) or not question.strip():
            raise ValueError(
                "Question cannot be empty."
            )

        original_question = question.strip()

        if not conversation_history:
            return original_question

        if not requires_context_rewrite(original_question):
            return original_question

        # Keep only recent, valid conversation messages.
        history_messages = []

        for message in conversation_history[-6:]:

            role = message.get("role")
            content = message.get("content")

            if (
                role in {"user", "assistant"}
                and isinstance(content, str)
                and content.strip()
            ):

                history_messages.append({
                    "role": role,
                    "content": content[:2000],
                })

        if not history_messages:
            return original_question

        system_prompt = """
You are CloudForge's retrieval query rewriter.

Your task is to rewrite a user's follow-up question
into one clear, standalone search query.

RULES:

1. Use the conversation history only to resolve references
   such as it, they, these projects, the second one,
   that approach, or its architecture.

2. Preserve the user's actual information need.

3. Do not answer the question.

4. Do not add facts, technologies, names, or assumptions
   that are not supported by the conversation history.

5. Do not use outside knowledge.

6. The rewritten query will be used to search uploaded
   documents. It must describe what evidence should
   be retrieved.

7. Assistant messages may contain generated answers.
   Use them only to resolve conversational references,
   never as authoritative document evidence.

8. If the reference cannot be resolved confidently,
   return the original question unchanged.

9. Return only one standalone search query.
   Do not include explanations, labels or quotation marks.
"""

        messages = [
            {
                "role": "system",
                "content": system_prompt,
            },
            *history_messages,
            {
                "role": "user",
                "content": (
                    "Rewrite this follow-up question as a "
                    "standalone retrieval query:\n"
                    f"{original_question}"
                ),
            },
        ]

        try:

            response = self.client.chat.completions.create(
                model=self.deployment,
                messages=messages,
                temperature=0,
                max_tokens=120,
            )

            rewritten_question = (
                response.choices[0].message.content
            )

            if not rewritten_question:
                return original_question

            rewritten_question = (
                rewritten_question.strip()
                .strip('"')
                .strip("'")
                .strip()
            )

            # Prevent unexpectedly large or malformed queries.
            if (
                not rewritten_question
                or len(rewritten_question) > 1000
            ):
                return original_question

            return rewritten_question

        except Exception:

            # Retrieval can continue using the original question
            # if contextual rewriting is temporarily unavailable.
            logger.warning(
                "Contextual query rewriting failed. "
                "Using the original question.",
                exc_info=True,
            )

            return original_question

    def close(self):
        self.client.close()
