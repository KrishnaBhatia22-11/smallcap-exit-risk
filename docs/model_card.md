# Model card: `model-v1`

One page about the frozen model. All numbers come from `reports/phase7_models.md`.

**In one line.** A logistic regression with 12 facts that sorts sharp price rises by how risky they were for a buyer. **It is not shown to be
better than looking at the share price.** Use `rule-v1` unless the final test says otherwise.

| | |
|---|---|
| file | `config/model_v1.json`, tag `model-v1`, checksum `5897a65d...` inside the file |
| kind | logistic regression, penalty alpha 30, 12 weights and a constant |
| learned from | 2,383 jumps of 2012 to 2019, 254 of them crashes |
| answers | low, medium or high risk of a close 40% or more below the entry price within 60 trading days |
| never answers | a percentage, a price, or advice |
| made with | Python 3.12.10, scikit-learn 1.10.0. LightGBM 4.7.0 was the other candidate |

**For whom.** Students and readers of this study. Only for a less traded Indian stock that rose by 50% or more in 30 trading days, and by 50
points more than the market. For any other stock it knows nothing.

**How good is it?** Share of all crashes that lie among the riskiest 20% of jumps. Luck gives 20%.

| | 2015 to 2019 | 2020 and 2021 | without Covid windows |
|---|---|---|---|
| **model-v1** | 42.9% (33.4% to 48.1%) | **23.7%** (7.5% to 65.0%) | 42.9% (17.4% to 69.2%) |
| share price, `rule-v1` | 36.4% (30.1% to 41.9%) | **36.2%** (25.9% to 53.6%) | 43.4% (30.1% to 58.8%) |

**What it gets wrong**

- **Its percentages are wrong, in both directions.** Twice as many crashed as it said in 2015 to 2019, and about half as many in 2020 and 2021
- It misses dear shares that crash: 8 of its 10 worst misses cost more than Rs 300
- Its lead was gone in 2020 and 2021. With the Covid windows it fell far behind, without them it was level. We did not search for the reason, because
  that would be a second look at these years
- A stock that is locked every day looks calmer to it. KEMROCK got "medium" for a crash, and then nobody could sell for days

**The rough model for being trapped** is in the same file. It rests on 100 cases, 97% of them at price limits of 2% or 5%. It found
54.8% and 43.4% of the trapped jumps, and is not shown to be better than the card of Phase 6. Never quote it without this warning.

**Fair use.** Goes with, never causes. It says nothing about why a price moved, and never that anybody manipulated a stock. It is no advice.

**Next test.** Jumps of 2022 and later are sealed. They will be opened once, for this file as it is, next to `rule-v1`.
