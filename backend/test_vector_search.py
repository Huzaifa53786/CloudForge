
from app.services.retrieval_service import RetrievalService


# Search only inside our previously indexed demo document.
DOCUMENT_ID = "doc-650e4d6569a04c0fba1bd19d29ca8617"


def main():

    service = RetrievalService()

    question = (
        "What is CloudForge and which file formats does it support?"
    )

    try:

        print("\nCLOUDFORGE VECTOR SEARCH")
        print("-----------------------")
        print(f"Question: {question}")

        results = service.search(
            question=question,
            top_k=3,
            document_id=DOCUMENT_ID,
        )

        print(f"\nRetrieved passages: {len(results)}")

        if not results:
            print("\nNo matching passages found.")
            return

        for index, result in enumerate(results, start=1):

            source = result["source"]

            print(f"\nPASSAGE {index}")
            print("-----------------------")

            print(f"Filename: {result['filename']}")
            print(f"Document ID: {result['document_id']}")
            print(f"Chunk ID: {result['chunk_id']}")
            print(f"Relevance score: {result['score']}")
            print(f"Source: {source['location']}")

            print("\nRetrieved text:")
            print(result["content"])

        print("\nVECTOR SEARCH TEST PASSED.")

    finally:
        service.close()


if __name__ == "__main__":
    main()
