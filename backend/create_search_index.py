
from app.services.search_index_service import SearchIndexService


def main():

    service = SearchIndexService()

    try:

        index = service.create_index_if_missing()

        print("\nCLOUDFORGE SEARCH INDEX VERIFIED")
        print("--------------------------------")

        print(f"Index name: {index.name}")
        print(f"Total fields: {len(index.fields)}")

        vector_field = next(
            field
            for field in index.fields
            if field.name == "content_vector"
        )

        print(f"Vector field: {vector_field.name}")
        print(
            "Vector dimensions: "
            f"{vector_field.vector_search_dimensions}"
        )

        print("\nSEARCH INDEX TEST PASSED.")

    finally:
        service.close()


if __name__ == "__main__":
    main()
