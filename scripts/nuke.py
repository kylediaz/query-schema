"""
Delete all collections in the Chroma database and reset the SQLite database
"""

import chromadb
import os
from pathlib import Path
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

db_path = Path("data/sources.db")
if db_path.exists():
    db_path.unlink()
    print(f"Deleted SQLite database: {db_path}")

for suffix in [".db-wal", ".db-shm"]:
    journal_path = db_path.with_suffix(db_path.suffix + suffix)
    if journal_path.exists():
        journal_path.unlink()
        print(f"Deleted SQLite journal file: {journal_path}")