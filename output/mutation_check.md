# Mutation check: does each gate test actually fail on a broken table?

| Test | Deliberate damage | Passes on real data | Fails on damaged data |
|---|---|:-:|:-:|
| M01 | insert a second dim_loan row for an existing loan | yes | yes (1 rows) |
| M03 | insert a duplicate fact_payment row | yes | yes (1 rows) |
| M04 | point one payment at a branch_key that does not exist | yes | yes (1 rows) |
| M06 | point one snapshot at a product_key that does not exist | yes | yes (1 rows) |
| M07 | make one payment negative | yes | yes (1 rows) |
| M08 | negative principal outstanding on one row | yes | yes (1 rows) |
| M09 | negative days past due on one row | yes | yes (1 rows) |
| M10 | re-introduce the paise problem on 5 UPI payments | yes | yes (5 rows) |
| M11 | delete the KA-02 Aug-2023 snapshot rows again | yes | yes (1 rows) |
| M12 | delete one mid-life snapshot row | yes | yes (1 rows) |
| M13 | silently lose 10 payments | yes | yes (1 rows) |
| M14 | inflate all payments by 1% | yes | yes (1 rows) |
| M15 | corrupt DPD on 300 reported rows | yes | yes (1 rows) |
| M17 | UPI amounts back in paise from mid-2023 | yes | yes (1 rows) |
| M18 | PAR90 larger than PAR30 | yes | yes (1 rows) |
| M22 | trust table drifts from the fact table by one row | yes | yes (1 rows) |
| M21 | DPD in nanoseconds (the bug I had in my own generator) | yes | yes (1 rows) |

17 of 17 tested gate tests are proven to fail when their table is broken.
