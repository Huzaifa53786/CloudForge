
from pathlib import Path

from app.services.document_ingestion import ingest_document


def main():
    sample_file = Path("cloudforge_ingestion_demo.txt")

    try:
        sample_file.write_text(
            "CloudForge is an AI-powered study assistant.\n"
            "It extracts text from PDF, DOCX and TXT files.\n"
            "The extracted content is stored in Azure Blob Storage.\n",
            encoding="utf-8",
        )

        result = ingest_document(sample_file)

        print("\nCLOUDFORGE DOCUMENT INGESTION SUCCESSFUL")
        print("-----------------------------------------")

        for key, value in result.items():
            print(f"{key}: {value}")

    finally:
        if sample_file.exists():
            sample_file.unlink()


if __name__ == "__main__":
    main()
