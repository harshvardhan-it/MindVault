"""MongoDB Atlas connection, index management, and collection helpers."""

import logging
from typing import Any, Optional

from pymongo import ASCENDING, DESCENDING, TEXT, MongoClient
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)

# Collection names
USERS_COL = "users"
KNOWLEDGE_ITEMS_COL = "knowledge_items"
DOCUMENTS_COL = "documents"
DOCUMENT_CHUNKS_COL = "document_chunks"
CONVERSATIONS_COL = "conversations"
GRAPH_NODES_COL = "graph_nodes"
GRAPH_EDGES_COL = "graph_edges"
INTEGRATIONS_COL = "integrations"


class DatabaseManager:
    """Manages PyMongo client lifecycle and database index initialization."""

    def __init__(self) -> None:
        self._client: Optional[MongoClient] = None
        self._db: Optional[Database] = None

    def connect(self, settings: Optional[Settings] = None) -> None:
        cfg = settings or get_settings()
        if cfg.environment == "test":
            # Tests inject a database explicitly; never let startup open a real
            # connection (or leave a half-initialised client behind on failure).
            logger.info("Skipping MongoDB connection in test environment.")
            return
        if not cfg.mongodb_configured:
            logger.warning("MONGODB_URI is not configured; database operations will be unavailable.")
            self._client = None
            self._db = None
            return

        client: Optional[MongoClient] = None
        try:
            client = MongoClient(
                cfg.mongodb_uri,
                serverSelectionTimeoutMS=5000,
                connectTimeoutMS=5000,
                socketTimeoutMS=20000,
            )
            client.admin.command("ping")
            # Only publish the connection after the probe succeeds, so a dead
            # cluster never leaves a live client attached to a null database.
            self._client = client
            self._db = client[cfg.mongodb_database]
            self.ensure_indexes(self._db)
            logger.info("Connected to MongoDB database '%s'.", cfg.mongodb_database)
        except PyMongoError as exc:
            logger.error("Failed to connect to MongoDB: %s", exc)
            if client is not None:
                try:
                    client.close()
                except Exception:
                    pass
            self._client = None
            self._db = None

    def set_database_for_testing(self, db: Database) -> None:
        """Inject a test database (e.g. mongomock) without network connection."""
        if self._client is not None:
            # An injected database must be authoritative; never leave a dead
            # client attached behind it, or connectivity checks keep failing.
            self._client.close()
            self._client = None
        self._db = db
        self.ensure_indexes(db)

    def disconnect(self) -> None:
        if self._client is not None:
            self._client.close()
        self._client = None
        self._db = None

    def get_db(self) -> Database:
        if self._db is None:
            raise RuntimeError("Database connection is not available.")
        return self._db

    def is_connected(self) -> bool:
        if self._db is None:
            return False
        if self._client is None:
            # Injected test database (e.g. mongomock)
            return True
        try:
            self._client.admin.command("ping")
            return True
        except PyMongoError:
            return False

    def ensure_indexes(self, db: Database) -> None:
        """Create standard B-tree and text indexes idempotently."""
        try:
            db[USERS_COL].create_index([("email", ASCENDING)], unique=True)

            db[KNOWLEDGE_ITEMS_COL].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
            db[KNOWLEDGE_ITEMS_COL].create_index(
                [("user_id", ASCENDING), ("type", ASCENDING), ("created_at", DESCENDING)]
            )
            db[KNOWLEDGE_ITEMS_COL].create_index([("user_id", ASCENDING), ("tags", ASCENDING)])
            db[KNOWLEDGE_ITEMS_COL].create_index(
                [("user_id", ASCENDING), ("source.provider", ASCENDING), ("source.external_id", ASCENDING)]
            )
            db[KNOWLEDGE_ITEMS_COL].create_index(
                [("title", TEXT), ("content", TEXT), ("tags", TEXT)],
                name="knowledge_text_search",
            )

            db[DOCUMENTS_COL].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
            db[DOCUMENTS_COL].create_index([("knowledge_item_id", ASCENDING)])

            db[DOCUMENT_CHUNKS_COL].create_index(
                [("user_id", ASCENDING), ("knowledge_item_id", ASCENDING), ("chunk_index", ASCENDING)]
            )

            db[CONVERSATIONS_COL].create_index([("user_id", ASCENDING), ("updated_at", DESCENDING)])

            db[GRAPH_NODES_COL].create_index(
                [("user_id", ASCENDING), ("knowledge_item_id", ASCENDING)], unique=True
            )
            db[GRAPH_EDGES_COL].create_index([("user_id", ASCENDING), ("relationship_type", ASCENDING)])
            db[GRAPH_EDGES_COL].create_index(
                [("user_id", ASCENDING), ("source_node_id", ASCENDING), ("target_node_id", ASCENDING)]
            )

            db[INTEGRATIONS_COL].create_index([("user_id", ASCENDING), ("provider", ASCENDING)], unique=True)
        except Exception as exc:
            logger.warning("Index creation encountered a non-fatal issue: %s", exc)

    def check_vector_search_available(self, index_name: str = "vector_index") -> dict[str, Any]:
        """Inspect whether MongoDB Atlas Search index exists on document_chunks."""
        if self._db is None:
            return {"available": False, "reason": "Database is not connected."}
        try:
            indexes = list(self._db[DOCUMENT_CHUNKS_COL].list_search_indexes())
            for idx in indexes:
                if idx.get("name") == index_name and idx.get("status", "READY") in ("READY", "PENDING"):
                    return {"available": True, "status": idx.get("status", "READY")}
            return {
                "available": False,
                "reason": f"Atlas Vector Search index '{index_name}' was not found on '{DOCUMENT_CHUNKS_COL}'.",
            }
        except Exception:
            return {
                "available": False,
                "reason": "Deployment does not support Atlas Search ($listSearchIndexes unavailable).",
            }


db_manager = DatabaseManager()


def get_database() -> Database:
    """FastAPI dependency providing the active MongoDB database."""
    return db_manager.get_db()
