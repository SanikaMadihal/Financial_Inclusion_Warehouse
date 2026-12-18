"""
One command rebuilds everything:   python run_pipeline.py [--regen] [--png]
  generate (if needed) -> load raw -> profile -> raw tests -> staging -> marts -> KPIs -> gate tests -> scorecard -> hand check
"""
import sys, time, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))
from config import *
import generate_data, load_raw, profile, dq, sqlrun, score_seeded, hand_check, insights

def step(msg): print(f"\n=== {msg}")

def main():
    t0 = time.time()
    OUT_DIR.mkdir(exist_ok=True)
    if "--regen" in sys.argv or not (RAW_DIR / "loans.csv").exists():
        step("1. generate synthetic data"); generate_data.main()
    if DB_PATH.exists(): DB_PATH.unlink()
    con = sqlrun.connect()
    step("2. load raw files"); load_raw.main(con)
    step("3. profile raw data"); profile.main(con)
    step("4. raw-layer tests (detective: failures are logged, not fatal)")
    dq.show(dq.run(con, ["raw"]))
    step("5. staging models"); sqlrun.run_folder(con, "staging")
    step("6. marts (star schema)"); sqlrun.run_folder(con, "marts")
    step("7. KPI layer"); sqlrun.run_folder(con, "kpi")
    step("7b. insights (the story)"); insights.main(con)
    step("8. mart-layer tests (gate: any failure stops the pipeline)")
    res = dq.run(con, ["mart"]); dq.show(res)
    dq.export_csv(con)
    step("9. scorecard: tests vs planted problems"); score_seeded.main(con)
    step("10. hand check"); hand_check.main(con)
    if "--png" in sys.argv:
        step("11. dashboard PNGs"); sys.path.insert(0, "dashboard"); import render_png; render_png.main()
    failed = [r for r in res if r[3] == "FAIL"]
    print(f"\nDone in {time.time()-t0:.0f}s. Gate tests failed: {len(failed)}")
    sys.exit(1 if failed else 0)

if __name__ == "__main__":
    main()
