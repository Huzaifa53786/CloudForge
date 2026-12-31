
from app.services.retrieval_service import RetrievalService
from app.services.generation_service import GenerationService


DOCUMENT_ID = "doc-650e4d6569a04c0fba1bd19d29ca8617"


def main():

    retrieval = RetrievalService()
    generation = GenerationService()

    question = (
        "Who founded Microsoft and in which year?"
    )

    try:

        print("\nCLOUDFORGE RAG QUESTION")
        print("----------------------")
        print(question)

        # Step 1: Retrieve relevant document passages.
        passages = retrieval.search(
            question=question,
            top_k=3,
            document_id=DOCUMENT_ID,
        )

        print(f"\nRetrieved passages: {len(passages)}")

        # Step 2: Generate a grounded answer.
        result = generation.generate_answer(
            question=question,
            retrieved_passages=passages,
            answer_length="standard",
        )

        print("\nGENERATED ANSWER")
        print("----------------")
        print(result["answer"])

        print("\nSOURCES")
        print("-------")

        for source in result["sources"]:

            print(
                f"[{source['source_id']}] "
                f"{source['filename']} - "
                f"{source['location']}"
            )

        print("\nGENERATION DETAILS")
        print("------------------")
        print(f"Status: {result['status']}")
        print(f"Grounded: {result['grounded']}")
        print(f"Deployment: {result.get('deployment')}")

        if result.get("usage"):
            print(f"Token usage: {result['usage']}")

        print("\nCLOUDFORGE RAG TEST COMPLETED.")

    finally:
        retrieval.close()
        generation.close()


if __name__ == "__main__":
    main()
