# Phase 6: a simple rule

It says how risky it was for a **buyer after a sharp rise**. It does not find scams, and it never shows that anybody manipulated a stock. Made by `uv run exitrisk rule` with rules version 1.1.0, code commit `ec637626eef1ced28e63f12b1932bb82808bf77c`. The first real run used commit `824cdd33de5781a759d8496089da33f09abe846f`. The plan is `docs/rule_plan_phase6.md`.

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
- yes: the second implementation agrees: 15,276 answers, 0 differences
- yes: the ranges of the second implementation, with other draws, differ by at most 0.3 points
- yes: every score, cut point and choice comes out the same twice
- yes: each opened jump, scored alone from its facts, gets the same group as in the list
- yes: the files of features and labels are those checked in Phase 5, with the jumps and endings of Phase 4
- yes: the locked rules equal the tag `definitions-v1.1.0`
- yes: the last jump that was opened is from 2021-08-13. The calendar ends on 2021-12-31, and the sealed part starts on 2022-01-01
- yes: rule-v1 was in Git (commit `5c4a4f2`) before tune was opened, and it was not changed since
- yes: tune gives the same numbers as in the one look

## 3. The candidates on train

Learned on all earlier years, tested on the next one, 2015 to 2019. Luck finds 20%.

**These scores are flattering.** The facts were chosen after we had seen how price, rise and swings go with crashes in these same years. Tune is not new either. Only the years from 2022 on are a real test. The ranges draw whole quarters only and keep the learned rule as it is, so they are a little too narrow.

| rule | jumps | bad endings | found in the riskiest 20% | 95% range | against the chosen rule | AUC | average precision |
|---|---|---|---|---|---|---|---|
| R0 everybody the same | 1,515 | 210 | 20.0% | 20.0% to 20.0% | -21.9 to -10.1 | 0.500 | 0.165 |
| R1 share price **(chosen)** | 1,515 | 210 | 36.4% | 30.1% to 41.9% |  | 0.661 | 0.241 |
| R2 nine boxes | 1,515 | 210 | 27.3% | 18.4% to 30.1% | -19.9 to -2.6 | 0.541 | 0.212 |
| R3 points card | 1,515 | 210 | 37.5% | 31.3% to 42.7% | -2.9 to +4.8 | 0.667 | 0.262 |

Chosen: **R1 share price**, the simplest one within 2 points of the best. Its range stays above 20%, so on train it does better than luck, **but on years whose link between facts and crashes we had seen**.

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
| 2012 | 20.0% | 36.4% | 27.5% | 37.4% | R1 |
| 2013 | 20.0% | 36.4% | 25.8% | 37.8% | R1 |
| 2014 | 20.0% | 35.7% | 24.6% | 37.0% | R1 |
| 2015 | 20.0% | 35.6% | 29.2% | 36.5% | R1 |
| 2016 | 20.0% | 36.6% | 28.4% | 37.2% | R1 |
| 2017 | 20.0% | 33.7% | 27.4% | 35.1% | R1 |
| 2018 | 20.0% | 40.0% | 24.3% | 39.5% | R1 |
| 2019 | 20.0% | 36.2% | 28.9% | 37.7% | R1 |

## 4. The one look at tune

Opened on 2027-01-01T14:58:33+00:00 with commit `2240212`, after rule-v1 was committed and tagged. Nothing was changed afterwards. Tune has 7 quarters, so the ranges are rough. The rules that were not chosen are here for information only.

### All of tune

| rule | jumps | bad endings | found in the riskiest 20% | 95% range | against the chosen rule | AUC | average precision |
|---|---|---|---|---|---|---|---|
| R0 everybody the same | 1,061 | 86 | 20.0% | 20.0% to 20.0% | -33.6 to -5.9 | 0.500 | 0.093 |
| R1 share price **(chosen)** | 1,061 | 86 | 36.2% | 25.9% to 53.6% |  | 0.640 | 0.137 |
| R2 nine boxes | 1,061 | 86 | 13.0% | 7.2% to 26.8% | -30.6 to -14.7 | 0.459 | 0.084 |
| R3 points card | 1,061 | 86 | 27.0% | 16.8% to 51.0% | -16.3 to +5.4 | 0.587 | 0.112 |

### Without Covid windows

| rule | jumps | bad endings | found in the riskiest 20% | 95% range | against the chosen rule | AUC | average precision |
|---|---|---|---|---|---|---|---|
| R0 everybody the same | 976 | 42 | 20.0% | 20.0% to 20.0% | -38.8 to -10.1 | 0.500 | 0.044 |
| R1 share price **(chosen)** | 976 | 42 | 43.4% | 30.1% to 58.8% |  | 0.734 | 0.084 |
| R2 nine boxes | 976 | 42 | 18.8% | 11.3% to 31.3% | -32.9 to -13.5 | 0.571 | 0.054 |
| R3 points card | 976 | 42 | 41.0% | 24.0% to 56.5% | -12.7 to +11.4 | 0.702 | 0.078 |

### Groups of risk on tune

|  | group | jumps | bad endings | rate |
|---|---|---|---|---|
| All of tune | low | 465 | 20 | 4.3% |
| All of tune | medium | 364 | 30 | 8.2% |
| All of tune | high | 232 | 36 | 15.5% |
| Without Covid windows | low | 435 | 4 | 0.9% |
| Without Covid windows | medium | 339 | 19 | 5.6% |
| Without Covid windows | high | 202 | 19 | 9.4% |

**It held up**: the plan asks for a main score above 20% and a higher crash rate in the high group than in the low one, with and without Covid windows.

**These words are easy to earn.** On the years 2015 to 2019, 669 of 1,000 shuffles of the endings would have held up too, by pure luck. So look at the range. The whole range lies above 20%, with and without Covid windows.

## 5. The rough card for being trapped

**Warning: it rests on few cases:** 100 trapped among 1,700 learning jumps, and for the first test year only 5 among 150.

- It was locked at its upper limit on 1 day or more: 1 point
- Its normal daily trading is under 0.2 times that of the middle small stock: 1 point
- 0 points: **low** risk
- 1 points: **medium** risk
- 2 points: **high** risk

|  | jumps | trapped | found in the riskiest 20% | 95% range | AUC | average precision |
|---|---|---|---|---|---|---|
| train, 2015 to 2019 | 1,445 | 93 | 49.8% | 42.6% to 58.3% | 0.715 | 0.198 |
| tune: All of tune | 1,001 | 129 | 42.5% | 36.2% to 49.7% | 0.738 | 0.246 |
| tune: Without Covid windows | 924 | 108 | 42.1% | 35.0% to 49.7% | 0.738 | 0.220 |

|  | group | jumps | bad endings | rate |
|---|---|---|---|---|
| train, 2015 to 2019 | low | 851 | 22 | 2.6% |
| train, 2015 to 2019 | medium | 483 | 37 | 7.7% |
| train, 2015 to 2019 | high | 111 | 34 | 30.6% |
| tune: All of tune | low | 516 | 18 | 3.5% |
| tune: All of tune | medium | 346 | 68 | 19.7% |
| tune: All of tune | high | 139 | 43 | 30.9% |
| tune: Without Covid windows | low | 484 | 15 | 3.1% |
| tune: Without Covid windows | medium | 317 | 59 | 18.6% |
| tune: Without Covid windows | high | 123 | 34 | 27.6% |

## 6. Proofs

### Shuffled endings

| rule | average | shuffles as good as the real endings | shuffles that would have "held up" |
|---|---|---|---|
| R0 everybody the same | 20.0% | 1000 of 1000 | 0 of 1000 |
| R1 share price | 21.1% | 0 of 1000 | 669 of 1000 |
| R2 nine boxes | 20.6% | 5 of 1000 | 448 of 1000 |
| R3 points card | 22.1% | 0 of 1000 | 811 of 1000 |
| trapped card | 20.1% | 0 of 1000 | 489 of 1000 |

An average above 20% is no error: a shuffle inside a quarter keeps the differences between quarters, and a rule can pick these up.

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
| main score of rule-v1 on tune | 25% to 45% | 36.2% | right |
| crash rate of the high group on train | 15% to 25% | 26.5% | wrong |
| main score of the trapped card on train | 25% to 45% | 49.8% | wrong |
| the chosen rule | R1 or R3 | R1 | right |
