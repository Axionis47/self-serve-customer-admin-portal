import json
import sqlite3
from contextlib import closing
from dataclasses import asdict
from pathlib import Path

from portal.domain.admin import Conflict, Kind, Version


class SqliteVersions:
    def __init__(self, path: Path) -> None:
        self.path = path

    def initialize(self, fixtures: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS revisions (
                    tenant TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    number INTEGER NOT NULL,
                    data TEXT NOT NULL,
                    PRIMARY KEY (tenant, kind, number)
                )
                """
            )
            for tenant, documents in fixtures.items():
                for kind, revisions in documents.items():
                    connection.executemany(
                        "INSERT OR IGNORE INTO revisions VALUES (?, ?, ?, ?)",
                        [(tenant, kind, item["number"], json.dumps(item)) for item in revisions],
                    )

    def history(self, tenant: str, kind: Kind) -> list[Version]:
        with closing(sqlite3.connect(self.path)) as connection:
            rows = connection.execute(
                """
                SELECT data FROM revisions
                WHERE tenant = ? AND kind = ? ORDER BY number DESC
                """,
                (tenant, kind),
            )
            return [Version(**json.loads(data)) for (data,) in rows]

    def append(self, tenant: str, kind: Kind, expected_version: int, version: Version) -> Version:
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            (current,) = connection.execute(
                "SELECT max(number) FROM revisions WHERE tenant = ? AND kind = ?",
                (tenant, kind),
            ).fetchone()
            if current != expected_version:
                raise Conflict(f"Version {current} is active. Reload before publishing your changes.")
            connection.execute(
                "INSERT INTO revisions VALUES (?, ?, ?, ?)",
                (tenant, kind, version.number, json.dumps(asdict(version))),
            )
        return version
