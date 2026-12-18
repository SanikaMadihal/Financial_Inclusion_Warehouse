# Task 10 - Financial Inclusion Analytics Warehouse

Synthetic microfinance data -> SQLite warehouse -> data-quality tests -> KPIs -> dashboard.
Three ideas run through it, each visible in the output:

1. **The pipeline grades itself.** The generator plants 8 known defects and writes an answer key; `src/score_seeded.py` checks which tests caught which planted rows and whether any survive into the final tables (`output/scorecard.md`). Gate tests are proven alive by `tests/mutation_check.py`.
2. **Every number carries a trust label.** `sql/kpi/20_trust.sql` counts the rows behind each KPI that were rebuilt, rule-corrected, removed or unreconciled; the dashboard shows it as a green/amber label under each view (and in each PNG footer).
3. **The dashboard tells a story.** `src/insights.py` computes three headline findings from the final tables (`output/insights.md`), shown above the four views. The 2023 agri stress it surfaces is a shock I planted in the generator.

## Run it (Python 3.10+)
```bash
pip install -r requirements.txt
python run_pipeline.py --png        # ~50 s: generate -> load -> profile -> tests -> SQL models -> KPIs -> scorecard -> hand check
python tests/mutation_check.py      # proves each gate test fails on a deliberately broken table
streamlit run dashboard/app.py      # live dashboard (4 views)
```
Fixed seed, so every run produces the same data. The dashboard uses a light cream theme set in `.streamlit/config.toml` (run Streamlit from this folder).

To package and check a submission: `python make_zip.py <SRN>` (writes `../<SRN>.zip`), then `python verify_zip.py ../<SRN>.zip` (unzips into a temp folder, builds a fresh virtual env, runs the whole pipeline). `data/raw/` and `data/warehouse.db` (~600 MB) are rebuilt by the pipeline and are not in the zip.

## Where things are
| Brief requirement | File |
|---|---|
| Synthetic data (52,000 loans, ~500k payments, Jan 2022 - Dec 2024) | `src/generate_data.py` |
| Seeded problems + answer key | `output/seeded_problems_list.csv` (keys in `data/raw/seeded_problems.csv`) |
| Load + profile | `src/load_raw.py`, `src/profile.py` -> `output/profiling_report.md` |
| Star schema, grains, diagram | `sql/marts/`, `docs/schema.png` |
| Repeatable SQL models | `sql/staging/`, `sql/marts/`, `sql/kpi/` (run in order by `run_pipeline.py`) |
| 20+ automated tests (44 total) | `tests/dq_tests.sql`, results in `output/test_results.csv` |
| Caught vs missed, and what was done | `output/scorecard.md` |
| KPIs with exact formulas | `docs/KPI_definitions.md`, `sql/kpi/10_kpi.sql` |
| Dashboard (4 views) | `dashboard/app.py`, PNGs in `docs/dashboard_*.png` |
| Hand-verified number | `output/hand_check.md` |
| Trust labels / findings | `sql/kpi/20_trust.sql`, `src/insights.py` -> `output/insights.md` |
| Half-page write-up | `docs/writeup.md` |

## Tests, in short
- **Raw layer (22 tests, detective):** run on the data as delivered; failures are logged and scored against the answer key. `R01-R20` are a generic checklist; `R21-R22` were added after the first scorecard showed what it missed.
- **Mart layer (22 tests, gate):** run after cleaning; any failure stops the pipeline. They include reconciliations (raw rows = clean + duplicates + quarantined; rupees in `fact_payment` vs `fact_loan_month`) and a recompute of DPD from payments.

## Honest limits
- All data is invented. Default rates, the 2023 "Kharif stress" and the digital curve are my assumptions.
- No write-offs are modelled, so PAR for short-tenure products is high.
- The PNGs in `docs/` are matplotlib renders of the same KPI tables; the live Streamlit app was smoke-tested headlessly, not screenshotted.
- Duplicate removal keeps the first row, which is safe only because the planted duplicates are identical.
