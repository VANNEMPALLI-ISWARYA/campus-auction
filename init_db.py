import sqlite3
from config import Config

conn = sqlite3.connect(Config.DATABASE)
cur = conn.cursor()

with open("schema.sql", "r") as f:
    cur.executescript(f.read())

conn.commit()
conn.close()
print("Database initialized successfully!")
