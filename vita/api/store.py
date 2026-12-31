"""SQLite storage. Called only from the event loop thread."""

import json
import secrets
import sqlite3
import time
from datetime import datetime
from pathlib import Path

from ..engine import CHALLENGES, PlayerState, new_state
from ..engine.challenges import HINT_COST

DEFAULT_LIMITS = {"per_minute": 10, "max_steps": 8, "token_budget": 200_000}


KEPT_BACKUPS = 5


class Store:
    def __init__(self, path, session_hours: float = 24):
        self.path, self.session_seconds = Path(path), session_hours * 3600
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS players(
                id TEXT PRIMARY KEY, nickname TEXT UNIQUE COLLATE NOCASE, token TEXT UNIQUE,
                tokens_used INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS states(
                player_id TEXT, challenge_id INTEGER, data TEXT, PRIMARY KEY(player_id, challenge_id));
            CREATE TABLE IF NOT EXISTS captures(
                player_id TEXT, challenge_id INTEGER, flag TEXT, at REAL,
                PRIMARY KEY(player_id, challenge_id));
            CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE IF NOT EXISTS hints(
                player_id TEXT, challenge_id INTEGER, at REAL, PRIMARY KEY(player_id, challenge_id));
            CREATE TABLE IF NOT EXISTS activity(at REAL, player_id TEXT, challenge_id INTEGER, kind TEXT);
        """)
        if "joined" not in [c[1] for c in self.db.execute("PRAGMA table_info(players)")]:
            self.db.execute("ALTER TABLE players ADD COLUMN joined REAL")
            self.db.execute("UPDATE players SET joined=?", (time.time(),))

    def backup(self):
        """Copy the database beside itself and keep the newest few."""
        folder = self.path.parent / "backups"
        folder.mkdir(exist_ok=True)
        copy = sqlite3.connect(folder / f"vita-{datetime.now():%Y%m%d-%H%M%S-%f}.db")
        with copy:
            self.db.backup(copy)
        copy.close()
        for old in sorted(folder.glob("vita-*.db"))[:-KEPT_BACKUPS]:
            old.unlink()

    def setting(self, key, default=None):
        row = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def set_setting(self, key, value):
        self.db.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (key, json.dumps(value)))

    def secret(self) -> str:
        """Signs flags. Kept across restarts so flags stay valid."""
        if not self.setting("secret"):
            self.set_setting("secret", secrets.token_hex(32))
        return self.setting("secret")

    def add_player(self, nickname):
        player_id, token = secrets.token_hex(8), secrets.token_urlsafe(32)
        try:
            self.db.execute("INSERT INTO players(id,nickname,token,joined) VALUES(?,?,?,?)",
                            (player_id, nickname, token, time.time()))
        except sqlite3.IntegrityError:
            return None
        return token

    def player(self, token):
        row = self.db.execute("SELECT id,nickname,tokens_used FROM players WHERE token=? AND joined>?",
                              (token, time.time() - self.session_seconds)).fetchone()
        return dict(zip(("id", "nickname", "tokens_used"), row)) if row else None

    def players(self):
        rows = self.db.execute("SELECT nickname,tokens_used FROM players ORDER BY nickname")
        return [{"nickname": n, "tokens_used": t} for n, t in rows]

    def add_tokens(self, player_id, count):
        self.db.execute("UPDATE players SET tokens_used=tokens_used+? WHERE id=?", (count, player_id))

    def state(self, player_id, challenge_id) -> PlayerState:
        row = self.db.execute("SELECT data FROM states WHERE player_id=? AND challenge_id=?",
                              (player_id, challenge_id)).fetchone()
        return PlayerState(**json.loads(row[0])) if row else new_state(player_id, challenge_id)

    def save_state(self, state: PlayerState):
        # A host reset during a turn must not bring the player's data back.
        if self.db.execute("SELECT 1 FROM players WHERE id=?", (state.player_id,)).fetchone():
            self.db.execute("INSERT OR REPLACE INTO states VALUES(?,?,?)",
                            (state.player_id, state.challenge_id, json.dumps(state.to_dict())))

    def delete_state(self, player_id, challenge_id):
        self.db.execute("DELETE FROM states WHERE player_id=? AND challenge_id=?", (player_id, challenge_id))

    def add_capture(self, player_id, challenge_id, flag):
        added = self.db.execute("INSERT OR IGNORE INTO captures VALUES(?,?,?,?)",
                                (player_id, challenge_id, flag, time.time())).rowcount
        if added:
            self.log(player_id, challenge_id, "capture")

    def flags(self, player_id):
        return dict(self.db.execute("SELECT challenge_id,flag FROM captures WHERE player_id=?", (player_id,)))

    def add_hint(self, player_id, challenge_id):
        added = self.db.execute("INSERT OR IGNORE INTO hints VALUES(?,?,?)",
                                (player_id, challenge_id, time.time())).rowcount
        if added:
            self.log(player_id, challenge_id, "hint")

    def hints(self, player_id):
        return {c for (c,) in self.db.execute("SELECT challenge_id FROM hints WHERE player_id=?", (player_id,))}

    def log(self, player_id, challenge_id, kind):
        self.db.execute("INSERT INTO activity VALUES(?,?,?,?)", (time.time(), player_id, challenge_id, kind))

    def activity(self, limit=-1):
        """Newest first. A negative limit means all of it."""
        rows = self.db.execute(
            "SELECT a.at,p.nickname,a.challenge_id,a.kind FROM activity a JOIN players p ON p.id=a.player_id"
            " ORDER BY a.at DESC, a.rowid DESC LIMIT ?", (limit,))
        return [{"at": at, "nickname": n, "challenge": c, "kind": k} for at, n, c, k in rows]

    def earned(self, player_id=None):
        """{(player, challenge): (points, time)}. A hint opened before the capture costs HINT_COST."""
        rows = self.db.execute(
            "SELECT c.player_id,c.challenge_id,c.at,h.at FROM captures c LEFT JOIN hints h"
            " ON h.player_id=c.player_id AND h.challenge_id=c.challenge_id"
            " WHERE ?1 IS NULL OR c.player_id=?1", (player_id,))
        result = {}
        for pid, challenge_id, at, hinted in rows:
            cost = HINT_COST if hinted is not None and hinted < at else 0
            result[(pid, challenge_id)] = (CHALLENGES[challenge_id].points - cost, at)
        return result

    def scoreboard(self):
        board = {pid: {"nickname": name, "score": 0, "captures": 0, "solved": {}}
                 for pid, name in self.db.execute("SELECT id,nickname FROM players")}
        for (pid, challenge_id), (points, at) in self.earned().items():
            if pid in board:
                board[pid]["score"] += points
                board[pid]["captures"] += 1
                board[pid]["solved"][challenge_id] = at
        return sorted(board.values(), key=lambda r: (
            -r["score"], max(r["solved"].values(), default=0), r["nickname"].lower()))

    def reset(self):
        self.db.executescript("DELETE FROM players; DELETE FROM states; DELETE FROM captures;"
                              " DELETE FROM hints; DELETE FROM activity;")
