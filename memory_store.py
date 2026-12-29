"""Optional MongoDB-backed long-term memory; the app remains functional without it."""
from datetime import datetime, timezone


class MemoryStore:
    def __init__(self):
        self.client = None
        self.collection = None
        self.error = None

    def configure(self, uri, database, collection):
        self.client = None
        self.collection = None
        self.error = None
        if not uri:
            return
        try:
            from pymongo import MongoClient
            client = MongoClient(uri, serverSelectionTimeoutMS=2500)
            client.admin.command("ping")
            self.client = client
            self.collection = client[database][collection]
        except Exception as exc:
            self.error = str(exc)

    def _write(self, document):
        if self.collection is None:
            return False
        try:
            self.collection.insert_one({**document, "created_at": datetime.now(timezone.utc)})
            return True
        except Exception as exc:
            self.error = str(exc)
            return False

    def save_repository(self, owner, repo, info):
        return self._write({
            "type": "repository",
            "owner": owner,
            "repo": repo,
            "full_name": info.get("full_name"),
            "description": info.get("description"),
            "stars": info.get("stargazers_count"),
        })

    def save_preference(self, key, value):
        return self._write({"type": "preference", "key": key, "value": value})
