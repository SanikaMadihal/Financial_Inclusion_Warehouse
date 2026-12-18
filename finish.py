"""
ONE FILE TO FINISH THE SUBMISSION.
    python finish.py 01FE23BCS001            (use your real SRN)
    python finish.py 01FE23BCS001 --fresh-venv   (slower, stricter: builds a brand-new virtual env first)

It (1) builds ../<SRN>.zip without the venv / database / raw data, (2) unzips it into a temp folder,
(3) runs the whole pipeline there, (4) prints PASS or FAIL. It uses the Python you run it with,
so you never need a path to .venv. Activate your venv first (the prompt shows "(.venv)"), or just use `python`.
"""
import sys, os, re, zipfile, tempfile, subprocess, pathlib, shutil

args = [a for a in sys.argv[1:] if not a.startswith("--")]
srn = args[0].strip() if args else input("Enter your SRN (e.g. 01FE23BCS001): ").strip() if sys.stdin.isatty() else ""
if not re.fullmatch(r"[A-Za-z0-9_-]{4,30}", srn) or srn.upper() in {"YOUR_SRN", "SRN_NO", "SRN"}:
    sys.exit(f"'{srn}' is not a real SRN. Usage: python finish.py 01FE23BCS001")

root = pathlib.Path(__file__).resolve().parent
out = root.parent / f"{srn}.zip"
skip_dirs = {".venv", "venv", "env", "__pycache__", ".git", ".pytest_cache", ".ipynb_checkpoints"}

# ---------------------------------------------------------------- 1. build the zip
n = 0
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if p.is_dir() or skip_dirs & set(rel.parts): continue
        r = rel.as_posix()
        if r.startswith("data/raw/") or r == "data/warehouse.db" or p.suffix in {".zip", ".pyc"}: continue
        z.write(p, f"{srn}/{r}"); n += 1
print(f"[1/3] wrote {out}  ({n} files, {out.stat().st_size/1e6:.2f} MB)")

# ---------------------------------------------------------------- 2. check what is inside
with zipfile.ZipFile(out) as z: names = z.namelist()
bad = [x for x in names if re.search(r"(^|/)(\.venv|venv|env)/|warehouse\.db|/data/raw/|__pycache__|\.zip$", x)]
need = ["run_pipeline.py", "README.md", "requirements.txt", "docs/writeup.md", "docs/KPI_definitions.md", "docs/schema.png", "tests/dq_tests.sql", "dashboard/app.py"]
missing = [f for f in need if f"{srn}/{f}" not in names]
print(f"[2/3] zip contents: {'OK' if not bad and not missing else 'PROBLEM'}  (unwanted: {bad[:3] or 'none'}, missing: {missing or 'none'})")

# ---------------------------------------------------------------- 3. run it from scratch in a temp folder
tmp = pathlib.Path(tempfile.mkdtemp(prefix="verify_"))
with zipfile.ZipFile(out) as z: z.extractall(tmp)
proj = tmp / srn
py = sys.executable
env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")

def fresh_venv():
    print("      creating a fresh virtual env + installing requirements (a few minutes)...")
    subprocess.check_call([sys.executable, "-m", "venv", str(tmp / "env")])
    p_ = str(tmp / "env" / ("Scripts/python.exe" if os.name == "nt" else "bin/python"))
    subprocess.check_call([p_, "-m", "pip", "install", "-q", "-r", "requirements.txt"], cwd=proj)
    return p_

if "--fresh-venv" in sys.argv:
    py = fresh_venv()
else:
    # use the current Python if it already has everything; otherwise try to install; if that fails, use a fresh venv
    import importlib.util
    missing_mods = [m for m in ["pandas", "numpy", "matplotlib", "tabulate", "streamlit", "altair"] if importlib.util.find_spec(m) is None]
    if missing_mods:
        print(f"      this Python is missing: {', '.join(missing_mods)} -> installing from requirements.txt ...")
        try:
            subprocess.check_call([py, "-m", "pip", "install", "-q", "-r", "requirements.txt"], cwd=proj)
        except subprocess.CalledProcessError:
            print("      could not install into this Python -> falling back to a fresh virtual env")
            py = fresh_venv()
print("      running the full pipeline in the temp copy (about 1-2 minutes)...")
r = subprocess.run([py, "run_pipeline.py", "--png"], cwd=proj, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
tail = [l for l in r.stdout.strip().splitlines() if l.strip()][-2:]
ok = r.returncode == 0 and any("Gate tests failed: 0" in l for l in tail)
made = [f for f in ["output/scorecard.md", "output/hand_check.md", "output/insights.md", "output/test_results.csv"] if (proj / f).exists()]
print("      " + "\n      ".join(tail))
if ok and not bad and not missing and len(made) == 4:
    print(f"[3/3] PASS  ->  send this file: {out}")
    shutil.rmtree(tmp, ignore_errors=True)
else:
    print(f"[3/3] FAIL (exit={r.returncode}). Last error output:\n{r.stderr[-1500:]}\n(temp copy kept at {proj})")
    sys.exit(1)
