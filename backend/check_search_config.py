
import os
from urllib.parse import urlsplit

from dotenv import load_dotenv

load_dotenv()

endpoint = os.getenv("AZURE_SEARCH_ENDPOINT", "")
admin_key = os.getenv("AZURE_SEARCH_ADMIN_KEY", "")
index_name = os.getenv("AZURE_SEARCH_INDEX_NAME", "")

parsed = urlsplit(endpoint)

print("\nCLOUDFORGE AZURE SEARCH CONFIGURATION")
print("-------------------------------------")
print(f"Endpoint domain: {parsed.hostname}")
print(f"Endpoint protocol: {parsed.scheme}")
print(f"Admin key configured: {bool(admin_key)}")
print(f"Index name: {index_name}")

if (
    parsed.scheme == "https"
    and parsed.hostname
    and parsed.hostname.endswith(".search.windows.net")
    and admin_key
    and index_name
):
    print("\nCONFIGURATION CHECK PASSED.")
else:
    print("\nCONFIGURATION INCOMPLETE.")
