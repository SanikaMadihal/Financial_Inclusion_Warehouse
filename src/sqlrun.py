"""Tiny helpers: render {{PLACEHOLDERS}} in .sql files, run them in order."""
import sqlite3, re, time
from config import *

PARAMS = {"AS_OF": AS_OF, "FIRST_DATE": FIRST_DISBURSEMENT, "LAST_DISB": LAST_DISBURSEMENT,
          "UPI_PAISE_FROM": UPI_PAISE_FROM}

def render(sql: str) -> str:
    return re.sub(r"\{\{(\w+)\}\}", lambda m: PARAMS[m.group(1)], sql)

def connect():
    con = sqlite3.connect(DB_PATH)
    con.execute("PRAGMA journal_mode=OFF"); con.execute("PRAGMA synchronous=OFF")
    return con

def run_folder(con, folder):
    for f in sorted((ROOT / "sql" / folder).glob("*.sql")):
        t = time.time()
        con.executescript(render(f.read_text()))
        con.commit()
        print(f"  ran sql/{folder}/{f.name:<28} {time.time()-t:5.1f}s")
