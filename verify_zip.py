"""
Clean-room test of a submission zip.   Usage:  python verify_zip.py ../01FE23BCS001.zip
Unzips into a temp folder, creates a fresh virtual env, installs requirements, runs the pipeline and checks the result.
(add --no-venv to reuse the current Python instead of creating a new env; faster, less strict)
"""
import sys, zipfile, tempfile, subprocess, pathlib, os, re

args = [a for a in sys.argv[1:] if not a.startswith("--")]
if len(args) != 1: sys.exit("Usage: python verify_zip.py <path-to-zip> [--no-venv]")
zpath = pathlib.Path(args[0]).resolve()
tmp = pathlib.Path(tempfile.mkdtemp(prefix="verify_"))
with zipfile.ZipFile(zpath) as z: z.extractall(tmp)
proj = next(p for p in tmp.iterdir() if p.is_dir())
print(f"unzipped to {proj}")
if "--no-venv" in sys.argv:
    py = sys.executable
else:
    print("creating fresh virtual environment + installing requirements (a few minutes)...")
    subprocess.check_call([sys.executable, "-m", "venv", str(tmp / "env")])
    py = str(tmp / "env" / ("Scripts/python.exe" if os.name == "nt" else "bin/python"))
    subprocess.check_call([py, "-m", "pip", "install", "-q", "-r", "requirements.txt"], cwd=proj)
r = subprocess.run([py, "run_pipeline.py", "--png"], cwd=proj, capture_output=True, text=True)
tail = r.stdout.strip().splitlines()[-3:]
print("\n".join(tail))
ok = r.returncode == 0 and any("Gate tests failed: 0" in l for l in tail)
need = ["output/scorecard.md", "output/hand_check.md", "output/insights.md", "output/test_results.csv", "docs/schema.png", "docs/writeup.md", "docs/KPI_definitions.md"]
missing = [f for f in need if not (proj / f).exists()]
print("PASS" if ok and not missing else f"FAIL (exit={r.returncode}, missing={missing})\n{r.stderr[-800:]}")
sys.exit(0 if ok and not missing else 1)
