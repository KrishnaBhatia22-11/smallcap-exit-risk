# Phase 6: a simple rule

It says how risky it was for a **buyer after a sharp rise**. It does not find scams, and it never shows that anybody manipulated a stock. Made by `uv run exitrisk rule` with rules version 1.1.0, code commit `824cdd33de5781a759d8496089da33f09abe846f`. The first real run used commit `824cdd33de5781a759d8496089da33f09abe846f`. The plan is `docs/rule_plan_phase6.md`. **Tune was not opened yet.**

## 1. The rule (rule-v1)

- Share price under Rs 20: high risk
- Share price Rs 20 to under Rs 40: medium risk
- Share price Rs 40 to under Rs 80: medium risk
- Share price Rs 80 to under Rs 200: low risk
- Share price Rs 200 or more: low risk

Learned on all main crash jumps of 2012 to 2019. Saved in `config/rule_v1.json`.

## 2. Gate

Gate: **PASSED**. It is about correctness, not about a good score.

- yes: the plan (commit `4ddda40`) came before the first run and was not changed since
- yes: 1,000 shuffles of the endings give between 20.0% and 22.1% on average. Luck is 20%
- yes: the second implementation agrees: 15,164 answers, 0 differences
- yes: the ranges of the second implementation, with other draws, differ by at most 0.3 points
- yes: working everything out twice gives the same numbers
- yes: the jumps and endings are those of Phases 4 and 5
- yes: the last jump is from 2021-12-31, and the calendar ends before 2022-01-01, where the sealed part starts

## 3. The candidates on train

Learned on all earlier years, tested on the next one, 2015 to 2019. Luck finds 20%.

| rule | jumps | bad endings | found in the riskiest 20% | 95% range | against the chosen rule | AUC | average precision |
|---|---|---|---|---|---|---|---|
| R0 everybody the same | 1,515 | 210 | 20.0% | 20.0% to 20.0% | -21.9 to -10.1 | 0.500 | 0.165 |
| R1 share price **(chosen)** | 1,515 | 210 | 36.4% | 30.1% to 41.9% |  | 0.661 | 0.241 |
| R2 nine boxes | 1,515 | 210 | 27.3% | 18.4% to 30.1% | -19.9 to -2.6 | 0.541 | 0.212 |
| R3 points card | 1,515 | 210 | 37.5% | 31.3% to 42.7% | -2.9 to +4.8 | 0.667 | 0.262 |

Chosen: **R1 share price**, the simplest one within 2 points of the best. Its range stays above 20%, so on train it does better than luck.

### Groups of risk, on the test years

|  | group | jumps | bad endings | rate |
|---|---|---|---|---|
| R1 share price | low | 625 | 50 | 8.0% |
| R1 share price | medium | 599 | 83 | 13.9% |
| R1 share price | high | 291 | 77 | 26.5% |

### Year by year

| year | jumps | crashes | found |
|---|---|---|---|
| 2015 | 438 | 66 | 38.1% |
| 2016 | 379 | 44 | 35.6% |
| 2017 | 436 | 33 | 50.7% |
| 2018 | 190 | 50 | 24.7% |
| 2019 | 72 | 17 | 38.1% |

### What the chosen rule had learned before each test year

| test year | learned from | cut points | high from | low to |
|---|---|---|---|---|
| 2015 | 758 | raw_price 20, 40, 80, 150 | 4 | 1 |
| 2016 | 1,157 | raw_price 20, 40, 80, 150 | 4 | 1 |
| 2017 | 1,592 | raw_price 20, 40, 80, 150 | 4 | 1 |
| 2018 | 1,945 | raw_price 20, 40, 80, 200 | 4 | 1 |
| 2019 | 2,274 | raw_price 20, 40, 80, 200 | 4 | 1 |

### Without one whole year

| without | R0 | R1 | R2 | R3 | chosen |
|---|---|---|---|---|---|
| 2,012 | 20.0% | 36.4% | 27.5% | 37.4% | R1 |
| 2,013 | 20.0% | 36.4% | 25.8% | 37.8% | R1 |
| 2,014 | 20.0% | 35.7% | 24.6% | 37.0% | R1 |
| 2,015 | 20.0% | 35.6% | 29.2% | 36.5% | R1 |
| 2,016 | 20.0% | 36.6% | 28.4% | 37.2% | R1 |
| 2,017 | 20.0% | 33.7% | 27.4% | 35.1% | R1 |
| 2,018 | 20.0% | 40.0% | 24.3% | 39.5% | R1 |
| 2,019 | 20.0% | 36.2% | 28.9% | 37.7% | R1 |

## 4. The one look at tune

[X] Tune was not opened. The frozen rule must be in Git first.

## 5. The rough card for being trapped

**Warning: it rests on about 100 trapped cases in train.**

- It was locked at its upper limit on 1 day or more: 1 point
- Its normal daily trading is under 0.2 times that of the middle small stock: 1 point
- 0 points: **low** risk
- 1 points: **medium** risk
- 2 points: **high** risk

|  | jumps | trapped | found in the riskiest 20% | 95% range | AUC | average precision |
|---|---|---|---|---|---|---|
| train, 2015 to 2019 | 1,445 | 93 | 49.8% | 42.6% to 58.3% | 0.715 | 0.198 |

|  | group | jumps | bad endings | rate |
|---|---|---|---|---|
| train, 2015 to 2019 | low | 851 | 22 | 2.6% |
| train, 2015 to 2019 | medium | 483 | 37 | 7.7% |
| train, 2015 to 2019 | high | 111 | 34 | 30.6% |

## 6. Proofs

### Shuffled endings

| rule | average | shuffles as good as the real endings |
|---|---|---|
| R0 everybody the same | 20.0% | 1000 of 1000 |
| R1 share price | 21.1% | 0 of 1000 |
| R2 nine boxes | 20.6% | 5 of 1000 |
| R3 points card | 22.1% | 0 of 1000 |
| trapped card | 20.1% | 0 of 1000 |

### The ranges again, with other draws

| rule | ours | again |
|---|---|---|
| R0 everybody the same | 20.0% to 20.0% | 20.0% to 20.0% |
| R1 share price | 30.1% to 41.9% | 30.4% to 41.8% |
| R2 nine boxes | 18.4% to 30.1% | 18.1% to 30.0% |
| R3 points card | 31.3% to 42.7% | 31.1% to 42.5% |

## 7. Our guesses

| question | guess | found | our guess was |
|---|---|---|---|
| main score of R1 on train | 30% to 42% | 36.4% | right |
| main score of R2 on train | 18% to 28% | 27.3% | right |
| main score of R3 on train | 32% to 45% | 37.5% | right |
| main score of rule-v1 on tune | 25% to 45% | [X] | [X] |
| crash rate of the high group on train | 15% to 25% | 26.5% | wrong |
| main score of the trapped card on train | 25% to 45% | 49.8% | wrong |
| the chosen rule | R1 or R3 | R1 | right |
