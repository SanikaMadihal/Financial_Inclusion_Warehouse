"""
Build the submission zip.   Usage:  python make_zip.py 01FE23BCS001
Creates ../<SRN>.zip containing the project (inside a folder named <SRN>), leaving out the virtual env,
the rebuilt data/database (the pipeline regenerates them), caches and any other zip files.
"""
import sys, zipfile, pathlib

if len(sys.argv) != 2 or "/" in sys.argv[1] or "\\" in sys.argv[1] or sys.argv[1].lower().endswith(".zip"):
    sys.exit("Usage: python make_zip.py <SRN>      e.g.  python make_zip.py 01FE23BCS001")
srn = sys.argv[1].strip()
root = pathlib.Path(__file__).resolve().parent
out = root.parent / f"{srn}.zip"
skip_dirs = {".venv", "venv", "__pycache__", ".git", ".pytest_cache", ".ipynb_checkpoints"}
n = 0
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_dir() or skip_dirs & set(p.relative_to(root).parts):
            continue
        if rel.startswith("data/raw/") or rel == "data/warehouse.db" or p.suffix in {".zip", ".pyc"}:
            continue
        z.write(p, f"{srn}/{rel}"); n += 1
print(f"wrote {out}  ({n} files, {out.stat().st_size/1e6:.2f} MB)")
