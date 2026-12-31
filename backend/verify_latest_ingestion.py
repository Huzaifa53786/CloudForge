
import json

from app.storage.blob_storage import BlobStorageService


def main():
    storage = BlobStorageService()

    try:
        blobs = [
            blob for blob in storage.extracted.list_blobs()
            if blob.name.endswith("/extracted.json")
        ]

        if not blobs:
            print("No extracted JSON files found.")
            return

        latest = max(
            blobs,
            key=lambda blob: blob.last_modified
        )

        blob_client = storage.extracted.get_blob_client(
            latest.name
        )

        content = blob_client.download_blob().readall()
        data = json.loads(content.decode("utf-8"))

        chunks = data.get("chunks", [])
        chunking = data.get("chunking", {})

        print("\nLATEST DOCUMENT VERIFIED")
        print("------------------------")
        print(f"Filename: {data.get('filename')}")
        print(f"Document ID: {data.get('document_id')}")
        print(f"Extraction: {data.get('extraction_status')}")
        print(f"Blob: {latest.name}")

        print("\nCHUNKING")
        print(f"Configured chunk size: {chunking.get('chunk_size_characters')}")
        print(f"Configured overlap: {chunking.get('overlap_characters')}")
        print(f"Stored chunk count: {len(chunks)}")

        if chunks:
            print("\nFIRST CHUNK")
            print(f"Chunk ID: {chunks[0].get('chunk_id')}")
            print(f"Location: {chunks[0].get('location')}")
            print(f"Text: {chunks[0].get('text')}")
        else:
            print("\nNo chunks found. The ingestion pipeline may need to be rerun.")

    finally:
        storage.close()


if __name__ == "__main__":
    main()
