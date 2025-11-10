"""
Delete all collections in the Chroma database
"""

import chromadb
import os
from dotenv import load_dotenv

load_dotenv()

client = chromadb.CloudClient(
    api_key=os.getenv("CHROMA_API_KEY"),
    tenant=os.getenv("CHROMA_TENANT"),
    database=os.getenv("CHROMA_DATABASE"),
)

collections = client.list_collections()
for collection in collections:
    client.delete_collection(name=collection.name)