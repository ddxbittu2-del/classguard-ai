"""
MongoDB configuration for ClassGuard AI.

Uses Motor (the async MongoDB driver) so all database access integrates
cleanly with FastAPI's async request handling. Exposes the shared client,
database handle, and the three collections used by the app.
"""

import os

import certifi
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient

# Load environment variables from the .env file.
load_dotenv()

MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "classguard")

# A single AsyncIOMotorClient is created at import time and reused for the
# lifetime of the process (Motor manages an internal connection pool).
# `tlsCAFile=certifi.where()` ensures TLS verification works against MongoDB
# Atlas regardless of the host's system certificate store.
client = AsyncIOMotorClient(MONGODB_URL, tlsCAFile=certifi.where())

db = client[DB_NAME]

# Collections (Mongo's equivalent of tables).
users_collection = db["users"]
sessions_collection = db["sessions"]
transcripts_collection = db["transcripts"]
audit_logs_collection = db["audit_logs"]


async def init_db() -> None:
    """
    Create indexes on startup. Idempotent — safe to call every boot.

    - users.email is unique (enforces no duplicate accounts at the DB level).
    - session_id / user_id indexes speed up the common lookups.
    - review_status index powers the moderator review queue.
    """
    await users_collection.create_index("email", unique=True)
    await sessions_collection.create_index("user_id")
    await transcripts_collection.create_index("session_id")
    await transcripts_collection.create_index([("user_id", 1), ("review_status", 1)])
    await audit_logs_collection.create_index([("user_id", 1), ("timestamp", -1)])


async def ping() -> None:
    """Raise if the database is unreachable (used for a startup health check)."""
    await client.admin.command("ping")
