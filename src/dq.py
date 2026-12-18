"""Parse tests/dq_tests.sql and run tests by layer. Results go to table dq_results (+ dq_failures with the bad keys)."""
import re, pandas as pd
from config import *
from sqlrun import render

HDR = re.compile(r'^-- @test (.*)$', re.M)

def parse(path=ROOT / "tests" / "dq_tests.sql"):
    text = path.read_text()
    parts = HDR.split(text)
    tests = []
    for hdr, body in zip(parts[1::2], parts[2::2]):
        attrs = dict(re.findall(r'(\w+)=(?:"([^"]*)"|(\S+))', hdr) and
                     [(k, a or b) for k, a, b in re.findall(r'(\w+)=(?:"([^"]*)"|(\S+))', hdr)])
        sql = "\n".join(l for l in body.splitlines() if not l.strip().startswith("-- ----")).strip().rstrip(";")
        tests.append(dict(id=attrs["id"], layer=attrs["layer"], gate=int(attrs["gate"]),
                          version=attrs["version"], desc=attrs["desc"], sql=sql))
    return tests

def run(con, layers, keep_keys=50):
    tests = [t for t in parse() if t["layer"] in layers]
    con.execute("CREATE TABLE IF NOT EXISTS dq_results(test_id TEXT, layer TEXT, version TEXT, gate INT, description TEXT, rows_failed INT, status TEXT)")
    con.execute("CREATE TABLE IF NOT EXISTS dq_failures(test_id TEXT, bad_key TEXT)")
    for t in tests:
        con.execute("DELETE FROM dq_results WHERE test_id=?", (t["id"],)); con.execute("DELETE FROM dq_failures WHERE test_id=?", (t["id"],))
    out = []
    for t in tests:
        rows = [r[0] for r in con.execute(render(t["sql"])).fetchall()]
        keys = rows if t["layer"] == "raw" else rows[:keep_keys]       # raw keys are all kept, they are scored
        con.executemany("INSERT INTO dq_failures VALUES (?,?)", [(t["id"], str(k)) for k in keys])
        status = "PASS" if not rows else "FAIL"
        con.execute("INSERT INTO dq_results VALUES (?,?,?,?,?,?,?)", (t["id"], t["layer"], t["version"], t["gate"], t["desc"], len(rows), status))
        out.append((t["id"], t["layer"], t["version"], status, len(rows), t["desc"]))
    con.commit()
    return out

def show(results):
    for tid, layer, ver, status, n, desc in results:
        mark = "ok  " if status == "PASS" else "FAIL"
        print(f"  [{mark}] {tid} ({layer},{ver}) rows_failed={n:>7,}  {desc}")

def export_csv(con):
    df = pd.read_sql("SELECT * FROM dq_results ORDER BY layer DESC, test_id", con)
    df.to_csv(OUT_DIR / "test_results.csv", index=False)
    return df
