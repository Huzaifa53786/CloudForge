
import json

from app.storage.blob_storage import BlobStorageService
from app.services.embedding_service import EmbeddingService


# Previously verified CloudForge demo document.
DOCUMENT_ID = "doc-650e4d6569a04c0fba1bd19d29ca8617"


def main():

    storage = BlobStorageService()
    embedding_service = EmbeddingService()

    try:

        # Step 1: Locate extracted JSON in Azure.
        blob_name = f"{DOCUMENT_ID}/extracted.json"

        blob = storage.extracted.get_blob_client(
            blob_name
        )

        if not blob.exists():
            raise FileNotFoundError(
                f"Document not found in Azure: {blob_name}"
            )

        # Step 2: Download extracted JSON.
        content = blob.download_blob().readall()

        document_data = json.loads(
            content.decode("utf-8")
        )

        chunks = document_data.get("chunks", [])

        if not chunks:
            raise RuntimeError(
                "No document chunks were found."
            )

        print("\nDOCUMENT RETRIEVED SUCCESSFULLY")
        print("--------------------------------")
        print(f"Filename: {document_data['filename']}")
        print(f"Chunks found: {len(chunks)}")

        # Step 3: Extract chunk text.
        texts = [
            chunk["text"]
            for chunk in chunks
        ]

        # Step 4: Generate embeddings.
        vectors = embedding_service.embed_texts(texts)

        print("\nAZURE OPENAI EMBEDDING SUCCESSFUL")
        print("---------------------------------")
        print(f"Deployment: {embedding_service.deployment}")
        print(f"Vectors generated: {len(vectors)}")
        print(f"Vector dimensions: {len(vectors[0])}")

        # Display a small preview, not the entire vector.
        print("\nFIRST FIVE VECTOR VALUES:")
        print(vectors[0][:5])

        print("\nEMBEDDING TEST PASSED.")

    finally:
        embedding_service.close()
        storage.close()


if __name__ == "__main__":
    main()
