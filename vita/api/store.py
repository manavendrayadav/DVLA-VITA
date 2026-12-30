"""SQLite storage. Called only from the event loop thread."""

import json
import secrets
import sqlite3
import time

from ..engine import CHALLENGES, PlayerState, new_state

DEFAULT_LIMITS = {"per_minute": 10, "max_steps": 8, "token_budget": 200_000}


class Store:
    def __init__(self, path):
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
        """)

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
            self.db.execute("INSERT INTO players(id,nickname,token) VALUES(?,?,?)",
                            (player_id, nickname, token))
        except sqlite3.IntegrityError:
            return None
        return token

    def player(self, token):
        row = self.db.execute("SELECT id,nickname,tokens_used FROM players WHERE token=?", (token,)).fetchone()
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
        self.db.execute("INSERT OR IGNORE INTO captures VALUES(?,?,?,?)",
                        (player_id, challenge_id, flag, time.time()))

    def flags(self, player_id):
        return dict(self.db.execute("SELECT challenge_id,flag FROM captures WHERE player_id=?", (player_id,)))

    def scoreboard(self):
        board = {pid: {"nickname": name, "score": 0, "captures": 0, "last": 0.0}
                 for pid, name in self.db.execute("SELECT id,nickname FROM players")}
        for pid, challenge_id, at in self.db.execute("SELECT player_id,challenge_id,at FROM captures"):
            if pid in board:
                board[pid]["score"] += CHALLENGES[challenge_id].points
                board[pid]["captures"] += 1
                board[pid]["last"] = max(board[pid]["last"], at)
        ranked = sorted(board.values(), key=lambda r: (-r["score"], r["last"], r["nickname"].lower()))
        return [{k: r[k] for k in ("nickname", "score", "captures")} for r in ranked]

    def reset(self):
        self.db.executescript("DELETE FROM players; DELETE FROM states; DELETE FROM captures;")
