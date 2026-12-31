"""Per-user unit preferences in SQLite. Stores only a Discord user ID and a unit choice."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from .units import Units


class PrefsStore:
    def __init__(self, path: str | Path) -> None:
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        # Calls are synchronous and run on the event loop. That is fine for one tiny table
        # on a local volume; revisit (asyncio.to_thread) if traffic grows.
        self._db = sqlite3.connect(str(path))
        # Overwrite deleted rows so /forgetme actually removes the data from the file.
        self._db.execute("PRAGMA secure_delete = ON")
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS prefs ("
            " user_id INTEGER PRIMARY KEY,"
            " units TEXT NOT NULL CHECK (units IN ('metric', 'imperial')))"
        )
        self._db.commit()

    def get_units(self, user_id: int) -> Units:
        row = self._db.execute("SELECT units FROM prefs WHERE user_id = ?", (user_id,)).fetchone()
        return Units(row[0]) if row else Units.METRIC

    def set_units(self, user_id: int, units: Units) -> None:
        self._db.execute(
            "INSERT INTO prefs (user_id, units) VALUES (?, ?)"
            " ON CONFLICT(user_id) DO UPDATE SET units = excluded.units",
            (user_id, units.value),
        )
        self._db.commit()

    def delete(self, user_id: int) -> None:
        self._db.execute("DELETE FROM prefs WHERE user_id = ?", (user_id,))
        self._db.commit()

    def close(self) -> None:
        self._db.close()
