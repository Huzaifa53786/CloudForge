
"""
CloudForge - Azure OpenAI Embedding Service

Converts document chunks into numerical vectors
using Azure OpenAI text-embedding-3-small.
"""

import math
import os

from dotenv import load_dotenv
from openai import OpenAI


load_dotenv()

EXPECTED_DIMENSIONS = 1536


class EmbeddingServiceError(RuntimeError):
    """Raised when embedding generation fails."""


class EmbeddingService:

    def __init__(self):

        endpoint = os.getenv("AZURE_OPENAI_BASE_URL")
        api_key = os.getenv("AZURE_OPENAI_API_KEY")
        deployment = os.getenv(
            "AZURE_OPENAI_EMBEDDING_DEPLOYMENT"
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
                "Embedding deployment name is missing."
            )

        self.deployment = deployment

        self.client = OpenAI(
            api_key=api_key,
            base_url=endpoint.rstrip("/") + "/",
            timeout=30.0,
            max_retries=2,
        )

    def embed_texts(
        self,
        texts: list[str],
    ) -> list[list[float]]:
        """
        Generate embeddings for multiple text chunks.

        Returns a list of 1536-dimensional vectors.
        """

        if not texts:
            return []

        if not all(
            isinstance(text, str) and text.strip()
            for text in texts
        ):
            raise ValueError(
                "All inputs must be non-empty strings."
            )

        try:

            response = self.client.embeddings.create(
                model=self.deployment,
                input=texts,
            )

            # Preserve the original input order.
            ordered_data = sorted(
                response.data,
                key=lambda item: item.index,
            )

            if len(ordered_data) != len(texts):
                raise EmbeddingServiceError(
                    "Embedding response count does not "
                    "match input count."
                )

            vectors = []

            for item in ordered_data:

                vector = item.embedding

                if len(vector) != EXPECTED_DIMENSIONS:
                    raise EmbeddingServiceError(
                        f"Expected {EXPECTED_DIMENSIONS} "
                        f"dimensions, received {len(vector)}."
                    )

                if not all(
                    math.isfinite(value)
                    for value in vector
                ):
                    raise EmbeddingServiceError(
                        "Embedding contains invalid numbers."
                    )

                vectors.append(vector)

            return vectors

        except EmbeddingServiceError:
            raise

        except Exception as exc:
            raise EmbeddingServiceError(
                f"Azure embedding request failed: {exc}"
            ) from exc

    def embed_text(self, text: str) -> list[float]:
        """Generate an embedding for one text."""

        vectors = self.embed_texts([text])
        return vectors[0]

    def close(self):
        self.client.close()
