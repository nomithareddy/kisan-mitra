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
                CREATE TABLE IF NOT EXISTS farm_profiles (
                    owner TEXT PRIMARY KEY, details TEXT NOT NULL,
                    revision INTEGER NOT NULL DEFAULT 1
                );
                CREATE TABLE IF NOT EXISTS farm_plans (
                    owner TEXT PRIMARY KEY, settings TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS farm_records (
                    owner TEXT NOT NULL, id TEXT NOT NULL, kind TEXT NOT NULL,
                    amount_paise INTEGER NOT NULL CHECK (amount_paise > 0),
                    crop TEXT, field TEXT NOT NULL, item TEXT, occurred TEXT NOT NULL, created TEXT NOT NULL,
                    PRIMARY KEY (owner, id), CHECK (kind IN ('sale', 'wage', 'expense'))
                );
                CREATE INDEX IF NOT EXISTS records_owner_date ON farm_records(owner, occurred DESC, created DESC);
            """
            for statement in schema.split(";"):
                if statement.strip():
                    db.exec_driver_sql(statement)

    @contextmanager
    def connect(self):
        with self.engine.begin() as db:
            yield db

    def get_profile(self, owner):
        with self.connect() as db:
            row = db.exec_driver_sql(
                "SELECT details, revision FROM farm_profiles WHERE owner=?", (owner,),
            ).fetchone()
        return {"profile": json.loads(row[0]), "revision": row[1]} if row else {"profile": None, "revision": 0}

    def save_profile(self, owner, profile, revision):
        details = json.dumps(profile, ensure_ascii=False)
        with self.connect() as db:
            if revision == 0:
                changed = db.exec_driver_sql(
                    "INSERT INTO farm_profiles (owner, details) VALUES (?,?) ON CONFLICT(owner) DO NOTHING",
                    (owner, details),
                ).rowcount
            else:
                changed = db.exec_driver_sql(
                    "UPDATE farm_profiles SET details=?, revision=revision+1 WHERE owner=? AND revision=?",
                    (details, owner, revision),
                ).rowcount
        return {"profile": profile, "revision": revision + 1} if changed else None

    def plan_settings(self, owner, changes=None):
        with self.connect() as db:
            if changes:
                db.exec_driver_sql("""
                    INSERT INTO farm_plans (owner, settings) VALUES (?,?)
                    ON CONFLICT(owner) DO UPDATE SET settings=json_patch(farm_plans.settings, excluded.settings)
                """, (owner, json.dumps(changes, ensure_ascii=False)))
            row = db.exec_driver_sql("SELECT settings FROM farm_plans WHERE owner=?", (owner,)).fetchone()
        return json.loads(row[0]) if row else {}

    def add_record(self, owner, entry):
        fields = ("id", "kind", "amount_paise", "crop", "field", "item", "occurred")
        with self.connect() as db:
            db.exec_driver_sql("""
                INSERT INTO farm_records (owner, id, kind, amount_paise, crop, field, item, occurred, created)
                VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(owner,id) DO NOTHING
            """, (owner, *(entry[field] for field in fields), timestamp()))
            saved = db.exec_driver_sql("""
                SELECT id, kind, amount_paise, crop, field, item, occurred FROM farm_records WHERE owner=? AND id=?
            """, (owner, entry["id"])).mappings().one()
        return dict(saved) if all(saved[field] == entry[field] for field in fields) else None

    def farm_records(self, owner, crop=None, field=""):
        scope = "WHERE owner=? AND (? IS NULL OR crop=?) AND (?='' OR field=?)"
        params = (owner, crop, crop, field, field)
        with self.connect() as db:
            entries = db.exec_driver_sql(f"""
                SELECT id, kind, amount_paise, crop, field, item, occurred FROM farm_records {scope}
                ORDER BY occurred DESC, created DESC, rowid DESC LIMIT 30
            """, params).mappings().all()
            groups = db.exec_driver_sql(f"""
                SELECT crop, field, COUNT(*) AS count,
                    SUM(CASE WHEN kind='sale' THEN amount_paise ELSE 0 END) AS sales,
                    SUM(CASE WHEN kind IN ('wage','expense') THEN amount_paise ELSE 0 END) AS costs
                FROM farm_records {scope} GROUP BY crop, field ORDER BY COUNT(*) DESC, crop, field
            """, params).mappings().all()
        totals = {name: sum(group[name] for group in groups) for name in ("sales", "costs", "count")}
        return {"entries": list(map(dict, entries)), "groups": list(map(dict, groups)), "totals": totals,
                "scope": {"crop": crop, "field": field}}

    def remove_record(self, owner, identifier):
        with self.connect() as db:
            return bool(db.exec_driver_sql("DELETE FROM farm_records WHERE owner=? AND id=?", (owner, identifier)).rowcount)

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
