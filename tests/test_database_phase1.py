
import tempfile
import unittest
from pathlib import Path

from app.database import ChatDatabase


class DatabasePhase1Tests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "chat.db"
        self.db = ChatDatabase(self.db_path)

    def tearDown(self):
        if self.db and self.db.conn:
            self.db.close()
        self.temp_dir.cleanup()

    def test_users_table(self):
        self.db.register_user("nagarjuna")
        users = self.db.get_users()

        usernames = [user["username"] for user in users]

        self.assertIn("nagarjuna", usernames)

    def test_rooms_table(self):
        rooms = self.db.get_rooms()
        names = [room["name"] for room in rooms]

        self.assertIn("general", names)
        self.assertIn("random", names)
        self.assertIn("help", names)

    def test_create_custom_room(self):
        self.db.ensure_room("testing")

        rooms = self.db.get_rooms()
        names = [room["name"] for room in rooms]

        self.assertIn("testing", names)

    def test_room_message_persistence(self):
        self.db.save(
            "general",
            "nagarjuna",
            "Hello everyone!"
        )

        history = self.db.room_history("general")

        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["from"], "nagarjuna")
        self.assertEqual(history[0]["text"], "Hello everyone!")

    def test_dm_persistence(self):
        self.db.save(
            "direct",
            "nagarjuna",
            "Hello bro",
            recipient="pragna",
            kind="dm"
        )

        history = self.db.dm_history("nagarjuna", "pragna")

        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["from"], "nagarjuna")
        self.assertEqual(history[0]["to"], "pragna")
        self.assertEqual(history[0]["text"], "Hello bro")

    def test_database_survives_reconnection(self):
        self.db.save(
            "general",
            "nagarjuna",
            "Persistent message"
        )

        self.db.close()
        self.db = ChatDatabase(self.db_path)

        history = self.db.room_history("general")

        self.assertEqual(len(history), 1)
        self.assertEqual(
            history[0]["text"],
            "Persistent message"
        )

    def test_message_count(self):
        self.db.save("general", "user1", "Message one")
        self.db.save("general", "user2", "Message two")

        self.assertEqual(self.db.message_count(), 2)


if __name__ == "__main__":
    unittest.main()
