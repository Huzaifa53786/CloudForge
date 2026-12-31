
"""
CloudForge - Azure Blob Storage Service

Responsibilities:
- Upload original documents.
- Upload extracted JSON content.
- Download original documents.
- Download and parse extracted document content.
- List documents.
- Delete documents.

Credentials are loaded from environment variables.
Never expose storage credentials to the frontend.
"""

import json
import os
import re

from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from azure.storage.blob import BlobServiceClient, ContentSettings


load_dotenv()


class BlobStorageServiceError(RuntimeError):
    """Raised when a Blob Storage operation fails."""


class BlobStorageService:

    def __init__(self):

        connection_string = os.getenv(
            "AZURE_STORAGE_CONNECTION_STRING"
        )

        if not connection_string:
            raise RuntimeError(
                "Azure Storage connection string is missing."
            )

        self.documents_container = os.getenv(
            "AZURE_STORAGE_DOCUMENTS_CONTAINER",
            "documents"
        )

        self.extracted_container = os.getenv(
            "AZURE_STORAGE_EXTRACTED_CONTAINER",
            "extracted-content"
        )

        self.client = BlobServiceClient.from_connection_string(
            connection_string
        )

        self.documents = self.client.get_container_client(
            self.documents_container
        )

        self.extracted = self.client.get_container_client(
            self.extracted_container
        )

    # ----------------------------------------------
    # VALIDATION
    # ----------------------------------------------

    @staticmethod
    def _validate_document_id(document_id: str) -> None:
        """
        Validate document IDs before constructing blob paths.
        """

        if (
            not isinstance(document_id, str)
            or not re.fullmatch(
                r"[A-Za-z0-9_-]{1,128}",
                document_id
            )
        ):
            raise ValueError("Invalid document ID.")

    # ----------------------------------------------
    # CONNECTION TEST
    # ----------------------------------------------

    def test_connection(self) -> dict:

        document_exists = self.documents.exists()
        extracted_exists = self.extracted.exists()

        if not document_exists or not extracted_exists:
            raise RuntimeError(
                "One or more required containers do not exist."
            )

        return {
            "status": "connected",
            "account": os.getenv(
                "AZURE_STORAGE_ACCOUNT_NAME"
            ),
            "containers": [
                self.documents_container,
                self.extracted_container
            ]
        }

    # ----------------------------------------------
    # UPLOAD ORIGINAL DOCUMENT
    # ----------------------------------------------

    def upload_document(
        self,
        file_path: str,
        document_id: str
    ) -> dict:

        self._validate_document_id(document_id)

        path = Path(file_path)

        if not path.exists() or not path.is_file():
            raise FileNotFoundError(
                "Document does not exist."
            )

        if path.suffix.lower() not in {
            ".pdf", ".docx", ".txt"
        }:
            raise ValueError(
                "Unsupported document format."
            )

        blob_name = f"{document_id}/{path.name}"

        blob_client = self.documents.get_blob_client(
            blob_name
        )

        with path.open("rb") as document:

            blob_client.upload_blob(
                document,
                overwrite=False
            )

        return {
            "document_id": document_id,
            "filename": path.name,
            "blob_name": blob_name,
            "container": self.documents_container,
            "status": "uploaded"
        }

    # ----------------------------------------------
    # UPLOAD EXTRACTED JSON
    # ----------------------------------------------

    def upload_extracted_content(
        self,
        document_id: str,
        extracted_data: dict[str, Any]
    ) -> dict:

        self._validate_document_id(document_id)

        if not isinstance(extracted_data, dict):
            raise TypeError(
                "Extracted content must be a dictionary."
            )

        blob_name = f"{document_id}/extracted.json"

        blob_client = self.extracted.get_blob_client(
            blob_name
        )

        json_content = json.dumps(
            extracted_data,
            ensure_ascii=False,
            indent=2
        )

        blob_client.upload_blob(
            json_content.encode("utf-8"),
            overwrite=True,
            content_settings=ContentSettings(
                content_type="application/json"
            )
        )

        return {
            "document_id": document_id,
            "blob_name": blob_name,
            "container": self.extracted_container,
            "status": "uploaded"
        }

    # ----------------------------------------------
    # DOWNLOAD ORIGINAL DOCUMENT
    # ----------------------------------------------

    def download_document(
        self,
        blob_name: str,
        destination_path: str
    ) -> str:

        if (
            not isinstance(blob_name, str)
            or not blob_name.strip()
            or blob_name.startswith("/")
            or "\\" in blob_name
            or ".." in Path(blob_name).parts
        ):
            raise ValueError("Invalid blob name.")

        destination = Path(destination_path)

        destination.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        blob_client = self.documents.get_blob_client(
            blob_name
        )

        with destination.open("wb") as output:

            output.write(
                blob_client.download_blob().readall()
            )

        return str(destination)

    # ----------------------------------------------
    # DOWNLOAD EXTRACTED CONTENT
    # ----------------------------------------------

    def download_extracted_content(
        self,
        document_id: str
    ) -> dict[str, Any]:
        """
        Download and parse the complete extracted JSON
        for a document.

        Returns:
            Dictionary containing document metadata,
            content units, chunking information and
            the complete chunks list.
        """

        self._validate_document_id(document_id)

        blob_name = f"{document_id}/extracted.json"

        try:

            blob_client = self.extracted.get_blob_client(
                blob_name
            )

            downloaded_content = (
                blob_client.download_blob().readall()
            )

            extracted_data = json.loads(
                downloaded_content.decode("utf-8")
            )

            if not isinstance(extracted_data, dict):
                raise BlobStorageServiceError(
                    "Extracted document JSON must be an object."
                )

            stored_document_id = extracted_data.get(
                "document_id"
            )

            if (
                stored_document_id is not None
                and stored_document_id != document_id
            ):
                raise BlobStorageServiceError(
                    "Document ID mismatch in extracted content."
                )

            return extracted_data

        except BlobStorageServiceError:
            raise

        except json.JSONDecodeError as exc:
            raise BlobStorageServiceError(
                "Stored extracted content contains invalid JSON."
            ) from exc

        except Exception as exc:
            raise BlobStorageServiceError(
                f"Could not download extracted document content: {exc}"
            ) from exc

    # ----------------------------------------------
    # LIST DOCUMENTS
    # ----------------------------------------------

    def list_documents(self) -> list[dict]:

        documents = []

        for blob in self.documents.list_blobs():

            documents.append({
                "name": blob.name,
                "size": blob.size,
                "last_modified": (
                    blob.last_modified.isoformat()
                    if blob.last_modified
                    else None
                )
            })

        return documents

    # ----------------------------------------------
    # DELETE ORIGINAL DOCUMENT
    # ----------------------------------------------

    def delete_document(
        self,
        blob_name: str
    ) -> dict:

        blob_client = self.documents.get_blob_client(
            blob_name
        )

        blob_client.delete_blob()

        return {
            "blob_name": blob_name,
            "status": "deleted"
        }

    # ----------------------------------------------
    # CLEANUP
    # ----------------------------------------------

    def close(self):

        self.client.close()
