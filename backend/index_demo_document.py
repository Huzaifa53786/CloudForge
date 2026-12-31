
from app.services.document_indexing import (
    DocumentIndexingService,
)


DOCUMENT_ID = "doc-650e4d6569a04c0fba1bd19d29ca8617"


def main():

    service = DocumentIndexingService()

    try:

        result = service.index_document(DOCUMENT_ID)

        print("\nCLOUDFORGE DOCUMENT INDEXING SUCCESSFUL")
        print("---------------------------------------")

        for key, value in result.items():
            print(f"{key}: {value}")

        print("\nDOCUMENT INDEXING TEST PASSED.")

    finally:
        service.close()


if __name__ == "__main__":
    main()
