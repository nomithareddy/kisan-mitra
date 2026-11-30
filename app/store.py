"""Transactional, browser-scoped SQLite storage."""
import json
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from sqlalchemy import create_engine, event


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class Store:
    def __init__(self, directory, database_url=None):
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        self.database = directory / "conversations.sqlite3"
        self.engine = create_engine(database_url or f"sqlite:///{self.database.absolute()}",
                                    connect_args={"timeout": 12})

        @event.listens_for(self.engine, "connect")
        def enable_foreign_keys(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")

        with self.connect() as db:
            db.exec_driver_sql("PRAGMA journal_mode=WAL")
            schema = """
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY, owner TEXT NOT NULL,
                    language TEXT NOT NULL, created TEXT NOT NULL, updated TEXT NOT NULL,
                    title TEXT NOT NULL DEFAULT '', context TEXT NOT NULL DEFAULT '{}',
                    messages TEXT NOT NULL DEFAULT '[]', revision INTEGER NOT NULL DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS conversation_owner ON conversations(owner, updated DESC);
                CREATE TABLE IF NOT EXISTS media (
                    id TEXT PRIMARY KEY, conversation TEXT NOT NULL REFERENCES conversations(id),
                    kind TEXT NOT NULL, preview BLOB NOT NULL, evidence TEXT NOT NULL
                );
            """
            for statement in schema.split(";"):
                if statement.strip():
                    db.exec_driver_sql(statement)

    @contextmanager
    def connect(self):
        with self.engine.begin() as db:
            yield db

    @staticmethod
    def unpack(row):
        data = dict(row._mapping)
        data.pop("owner", None)
        for field in ("context", "messages"):
            data[field] = json.loads(data[field])
        return data

    def create(self, owner, language):
        identifier, now = uuid4().hex, timestamp()
        with self.connect() as db:
            db.exec_driver_sql(
                "INSERT INTO conversations (id, owner, language, created, updated) VALUES (?,?,?,?,?)",
                (identifier, owner, language, now, now),
            )
        return self.get(owner, identifier)

    def get(self, owner, identifier):
        with self.connect() as db:
            row = db.exec_driver_sql(
                "SELECT * FROM conversations WHERE owner=? AND id=?", (owner, identifier)
            ).fetchone()
            return self.unpack(row) if row else None

    def list(self, owner):
        with self.connect() as db:
            rows = db.exec_driver_sql("""
                SELECT * FROM conversations WHERE owner=? AND messages!='[]'
                ORDER BY updated DESC LIMIT 100
            """, (owner,))
            return [
                {**{key: item[key] for key in ("id", "title", "language", "created", "updated")},
                 "crop": item["context"].get("crop"),
                 "problem": next((m["text"] for m in item["messages"] if m["role"] == "user"), ""),
                 "recommendation": next((m["text"] for m in reversed(item["messages"])
                                         if m["role"] == "assistant"), "")}
                for item in map(self.unpack, rows)
            ]

    def save(self, owner, item, messages, context, title, language, attachment=None):
        with self.connect() as db:
            changed = db.exec_driver_sql("""
                UPDATE conversations SET messages=?, context=?, title=?, language=?, updated=?,
                    revision=revision+1 WHERE owner=? AND id=? AND revision=?
            """, (json.dumps(messages, ensure_ascii=False), json.dumps(context, ensure_ascii=False),
                  title, language, timestamp(), owner, item["id"], item["revision"])).rowcount
            if changed and attachment:
                db.exec_driver_sql("INSERT INTO media VALUES (?,?,?,?,?)", (
                    attachment["id"], item["id"], attachment["kind"],
                    attachment["preview"], json.dumps(attachment["evidence"]),
                ))
            return bool(changed)

    def preview(self, owner, identifier):
        with self.connect() as db:
            row = db.exec_driver_sql("""
                SELECT preview FROM media JOIN conversations ON conversations.id=media.conversation
                WHERE media.id=? AND conversations.owner=?
            """, (identifier, owner)).fetchone()
            return row[0] if row else None

    def delete(self, owner, identifier):
        with self.connect() as db:
            db.exec_driver_sql("""
                DELETE FROM media WHERE conversation IN
                    (SELECT id FROM conversations WHERE id=? AND owner=?)
            """, (identifier, owner))
            return bool(db.exec_driver_sql(
                "DELETE FROM conversations WHERE id=? AND owner=?", (identifier, owner),
            ).rowcount)
