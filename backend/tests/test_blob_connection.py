from azure.storage.blob import BlobServiceClient, ContentSettings
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.storage.blob_storage import BlobStorageService


def main():

    storage = BlobStorageService()

    try:
        result = storage.test_connection()

        print("\nAZURE BLOB STORAGE CONNECTION SUCCESSFUL")
        print("---------------------------------------")
        print(f"Status: {result['status']}")
        print(f"Account: {result['account']}")

        for container in result["containers"]:
            print(f"Container: {container}")

    finally:
        storage.close()


if __name__ == "__main__":
    main()
