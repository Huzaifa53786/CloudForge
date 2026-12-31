
import sys
from pathlib import Path
from uuid import uuid4

# Add the backend directory to Python's import path.
BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.storage.blob_storage import BlobStorageService


def main():
    storage = BlobStorageService()
    sample_file = BACKEND_DIR / "sample_cloudforge.txt"
    document_id = f"cloudforge-test-{uuid4().hex[:8]}"

    try:
        # Create a sample document.
        sample_text = (
            "CloudForge is an AI-powered study assistant. "
            "It answers questions using uploaded study materials."
        )
        sample_file.write_text(sample_text, encoding="utf-8")

        # Upload original document.
        result = storage.upload_document(
            str(sample_file),
            document_id
        )
        print("\nDOCUMENT UPLOAD:")
        print(result)

        # Upload extracted content.
        extracted_data = {
            "document_id": document_id,
            "filename": sample_file.name,
            "file_type": "txt",
            "pages": [
                {
                    "page": 1,
                    "text": sample_text
                }
            ]
        }

        result = storage.upload_extracted_content(
            document_id,
            extracted_data
        )
        print("\nEXTRACTED CONTENT UPLOAD:")
        print(result)

        # Verify original document exists in Blob Storage.
        documents = storage.list_documents()
        uploaded = any(
            item["name"].startswith(document_id + "/")
            for item in documents
        )

        if not uploaded:
            raise RuntimeError("Uploaded document was not found.")

        print("\nUPLOAD TEST PASSED.")

    finally:
        storage.close()

        # Remove the local sample file.
        if sample_file.exists():
            sample_file.unlink()


if __name__ == "__main__":
    main()
