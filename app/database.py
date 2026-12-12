
import sqlite3
import threading
import time
from pathlib import Path


class ChatDatabase:
    """SQLite persistence for users, rooms and chat messages."""

    def __init__(self, path):
        self.path = str(path)

        Path(self.path).parent.mkdir(
            parents=True,
            exist_ok=True
        )

        self.lock = threading.RLock()

        self.conn = sqlite3.connect(
            self.path,
            check_same_thread=False,
            timeout=15
        )

        self.conn.row_factory = sqlite3.Row

        with self.lock:
            self.conn.execute("PRAGMA journal_mode=WAL")
            self.conn.execute("PRAGMA foreign_keys=ON")
            self.conn.execute("PRAGMA busy_timeout=15000")

            self._create_tables()
            self._create_indexes()
            self._seed_rooms()

            self.conn.commit()

    def _create_tables(self):
        """Create database tables without deleting existing data."""

        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL COLLATE NOCASE UNIQUE,
                created REAL NOT NULL,
                last_seen REAL NOT NULL
            )
        """)

        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS rooms (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL COLLATE NOCASE UNIQUE,
                created REAL NOT NULL
            )
        """)

        # Preserve compatibility with the existing messages table.
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                room TEXT NOT NULL,
                sender TEXT NOT NULL,
                recipient TEXT,
                content TEXT NOT NULL,
                kind TEXT NOT NULL,
                created REAL NOT NULL
            )
        """)

    def _create_indexes(self):
        """Create indexes for faster history retrieval."""

        self.conn.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_messages_room_id
            ON messages(room, id)
        """)

        self.conn.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_messages_dm
            ON messages(sender, recipient, id)
        """)

        self.conn.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_messages_created
            ON messages(created)
        """)

        self.conn.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_messages_kind
            ON messages(kind)
        """)

    def _seed_rooms(self):
        """Create the default chat rooms."""

        now = time.time()

        for room in ("general", "random", "help"):
            self.conn.execute("""
                INSERT OR IGNORE INTO rooms(name, created)
                VALUES (?, ?)
            """, (room, now))

    def register_user(self, username):
        """Create a user or update their last-seen timestamp."""

        username = str(username).strip()

        if not username or len(username) > 20:
            raise ValueError("Invalid username")

        now = time.time()

        with self.lock:
            self.conn.execute("""
                INSERT INTO users(username, created, last_seen)
                VALUES (?, ?, ?)
                ON CONFLICT(username)
                DO UPDATE SET last_seen = excluded.last_seen
            """, (username, now, now))

            self.conn.commit()

    def ensure_room(self, room):
        """Create a room if it does not already exist."""

        room = str(room).strip()

        if not room or len(room) > 50:
            raise ValueError("Invalid room name")

        with self.lock:
            self.conn.execute("""
                INSERT OR IGNORE INTO rooms(name, created)
                VALUES (?, ?)
            """, (room, time.time()))

            self.conn.commit()

    def save(
        self,
        room,
        sender,
        content,
        recipient=None,
        kind="message"
    ):
        """Save a room message or direct message."""

        room = str(room).strip()
        sender = str(sender).strip()
        content = str(content)

        if not room or not sender or not content:
            raise ValueError("Room, sender and content are required")

        if kind not in ("message", "dm"):
            raise ValueError("Unsupported message type")

        now = time.time()

        with self.lock:
            self.conn.execute("""
                INSERT INTO users(username, created, last_seen)
                VALUES (?, ?, ?)
                ON CONFLICT(username)
                DO UPDATE SET last_seen = excluded.last_seen
            """, (sender, now, now))

            if recipient:
                recipient = str(recipient).strip()

                self.conn.execute("""
                    INSERT INTO users(username, created, last_seen)
                    VALUES (?, ?, ?)
                    ON CONFLICT(username)
                    DO UPDATE SET last_seen = excluded.last_seen
                """, (recipient, now, now))

            if kind == "message":
                self.conn.execute("""
                    INSERT OR IGNORE INTO rooms(name, created)
                    VALUES (?, ?)
                """, (room, now))

            self.conn.execute("""
                INSERT INTO messages (
                    room,
                    sender,
                    recipient,
                    content,
                    kind,
                    created
                )
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                room,
                sender,
                recipient,
                content,
                kind,
                now
            ))

            self.conn.commit()

    def room_history(self, room, limit=50):
        """Retrieve recent messages from a room."""

        limit = max(1, min(int(limit), 200))

        with self.lock:
            rows = self.conn.execute("""
                SELECT sender, content, kind, created
                FROM messages
                WHERE room = ?
                  AND kind = 'message'
                ORDER BY id DESC
                LIMIT ?
            """, (room, limit)).fetchall()

        return [
            {
                "type": "message",
                "from": row["sender"],
                "room": room,
                "text": row["content"],
                "time": row["created"]
            }
            for row in reversed(rows)
        ]

    def dm_history(self, user, peer, limit=50):
        """Retrieve direct messages exchanged by two users."""

        limit = max(1, min(int(limit), 200))

        with self.lock:
            rows = self.conn.execute("""
                SELECT sender, recipient, content, created
                FROM messages
                WHERE kind = 'dm'
                  AND (
                    (sender = ? AND recipient = ?)
                    OR
                    (sender = ? AND recipient = ?)
                  )
                ORDER BY id DESC
                LIMIT ?
            """, (
                user,
                peer,
                peer,
                user,
                limit
            )).fetchall()

        return [
            {
                "type": "dm",
                "from": row["sender"],
                "to": row["recipient"],
                "text": row["content"],
                "time": row["created"]
            }
            for row in reversed(rows)
        ]

    def get_users(self):
        """Return registered users."""

        with self.lock:
            rows = self.conn.execute("""
                SELECT username, created, last_seen
                FROM users
                ORDER BY username
            """).fetchall()

        return [dict(row) for row in rows]

    def get_rooms(self):
        """Return registered chat rooms."""

        with self.lock:
            rows = self.conn.execute("""
                SELECT name, created
                FROM rooms
                ORDER BY name
            """).fetchall()

        return [dict(row) for row in rows]

    def message_count(self):
        """Return the total number of stored messages."""

        with self.lock:
            row = self.conn.execute("""
                SELECT COUNT(*) AS total
                FROM messages
            """).fetchone()

        return row["total"]

    def close(self):
        """Close the database connection safely."""

        with self.lock:
            if self.conn:
                self.conn.close()
                self.conn = None
