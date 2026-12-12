import tempfile, unittest
from pathlib import Path
from app.database import ChatDatabase

class DatabaseTests(unittest.TestCase):
    def test_room_and_dm_history(self):
        with tempfile.TemporaryDirectory() as d:
            db=ChatDatabase(Path(d)/"test.db")
            db.save("general","alice","hello")
            self.assertEqual(db.room_history("general")[0]["text"],"hello")
            db.save("direct","alice","private","bob","dm")
            self.assertEqual(db.dm_history("bob","alice")[0]["text"],"private")
            db.close()

if __name__=="__main__": unittest.main()
