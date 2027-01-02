# Start here: a guided tour in 10 steps

This tour follows **one real share** through the whole project: from a row in the raw data to one of the numbers in the main result. It takes about
15 minutes. You need to know nothing about shares, and nothing has to be installed. Steps 5 to 8 can be tried on your computer.

The share has the symbol **INDBANK**, and its jump day is 23 January 2018. Nobody picked it for its story. It was
[drawn by lot](../reports/phase4_manual_check.csv) as one of 20 cases. It crashed, but **about 90 of 100 jumps did not**. Nothing here says that
anybody did something wrong.

| step | question | folder |
|---|---|---|
| [1](#step-1-what-is-the-question) | What is the question? | [`docs/`](README.md) |
| [2](#step-2-where-does-the-data-come-from) | Where does the data come from? | [`src/exitrisk/ingest/`](../src/exitrisk/ingest/README.md) |
| [3](#step-3-can-we-trust-the-data) | Can we trust the data? | [`src/exitrisk/clean/`](../src/exitrisk/clean/README.md) |
| [4](#step-4-is-it-a-small-share) | Is it a small share? | [`src/exitrisk/jumps/`](../src/exitrisk/jumps/README.md) |
| [5](#step-5-did-it-jump) | Did it jump? | [`src/exitrisk/jumps/`](../src/exitrisk/jumps/README.md) |
| [6](#step-6-what-happened-to-a-buyer) | What happened to a buyer? | [`src/exitrisk/outcomes/`](../src/exitrisk/outcomes/README.md) |
| [7](#step-7-what-could-be-known-that-evening) | What could be known that evening? | [`src/exitrisk/features/`](../src/exitrisk/features/README.md) |
| [8](#step-8-what-would-the-rule-and-the-model-have-said) | What would the rule and the model have said? | [`src/exitrisk/models/`](../src/exitrisk/models/README.md) |
| [9](#step-9-from-one-share-to-the-result) | How does one share become a result? | [`src/exitrisk/evaluate/`](../src/exitrisk/evaluate/README.md) |
| [10](#step-10-why-should-you-believe-it) | Why should you believe it? | [`src/exitrisk/proofs/`](../src/exitrisk/proofs/README.md), [`tests/`](../tests/README.md) |

## Step 1: what is the question?

A small share rises sharply. Somebody buys late. How often does the price then crash, and can the buyer still sell?

Before any number was worked out, every word got an exact meaning: jump, crash, trapped. These rules are **locked**, so nobody can bend them
after seeing a result.

*Look at:* [definitions.md](definitions.md) for the rules in words, [definitions.yaml](../config/definitions.yaml) for their numbers.

## Step 2: where does the data come from?

The exchange NSE publishes one file for every trading day. A public project on Hugging Face collected them. Our download takes **one fixed
version** and compares each file with its checksum, a kind of fingerprint. So everybody who repeats this study starts from the same files.

For INDBANK on 23 January 2018, the file for 2018 has one row: the closing price was **Rs 33.55**.

*Look at:* [data_card.md](data_card.md) for what is in the data, [data_manifest.json](../reports/data_manifest.json) for the checksums.

## Step 3: can we trust the data?

Raw rows are not enough. Companies change their names and codes. They split their shares, and a price of 100 becomes 50 without any loss. And on
some days nobody trades, so there is no row at all.

The cleaning step follows each company, uses prices that are corrected for splits, and **adds a marked row for each day without a trade**. Those
days matter most here: they are days on which nobody could sell.

INDBANK traded on every one of the 90 trading days up to its jump. So nothing had to be added for it in that time.

*Look at:* [phase2_data_quality.md](../reports/phase2_data_quality.md) for 12 problems, worst first, and [price_audit.md](../reports/price_audit.md) for the
comparison with other sources.

## Step 4: is it a small share?

"Small" means less traded: outside the list of the 500 most traded securities. The share must also have 60 days of history, trade on most days, and
cost at least Rs 5. This is checked **30 trading days before** the jump, because the jump itself can push a share into the top 500.

INDBANK passed on 11 December 2017, when it cost **Rs 20.80**.

*Look at:* [small.py](../src/exitrisk/jumps/small.py)

## Step 5: did it jump?

Two conditions, and both must hold over the same 30 trading days:

| condition | INDBANK | passed? |
|---|---|---|
| the share itself rose by 50% or more | from 20.80 to 33.55: **+61.3%** | yes |
| it beat the typical small share by 50 points or more | 61.3 minus 5.0: **56.3 points** | yes |

So 23 January 2018 is a jump, one of 3,497 in 2012 to 2021. For each of them the code also looks for up to five **similar shares**: same day, nearly the same
price and trading, but no jump. Without them nobody could say whether a crash rate is high.

*Look at:* [detect.py](../src/exitrisk/jumps/detect.py), [comparison.py](../src/exitrisk/jumps/comparison.py), and the report [phase3_jumps.md](../reports/phase3_jumps.md)

*Try it,* after the first five commands of the [README](../README.md#run-it-yourself-on-windows):

```powershell
uv run python -c "import polars as pl; t = pl.read_parquet('data/processed/jumps/jumps.parquet'); print(t.filter((pl.col('symbol') == 'INDBANK') & (pl.col('date').dt.year() == 2018)).select('date', 'start_date', 'last_raw_close', 'stock_return', 'excess_return').to_dicts())"
```

## Step 6: what happened to a buyer?

Now the clock moves forward, for 60 trading days.

| day | what happened |
|---|---|
| 24 January 2018 | The share traded normally, so somebody could buy. **Entry** is the closing price, Rs 34.30 |
| | The crash line is 40% lower: 34.30 x 0.60 = **Rs 20.58** |
| 31 January 2018 | It closed at 30.70, more than 10% under entry. Our imagined holder decides to sell |
| 1 February 2018 | The holder sells at 30.10, a loss of 12.2% |
| 8 March 2018 | The share closed at 19.95, under the crash line: **a crash** |

Was the holder **trapped**? No. There were never three days in a row without a chance to sell. The crash only hit those who stayed.

*Look at:* [crash.py](../src/exitrisk/outcomes/crash.py), [trapped.py](../src/exitrisk/outcomes/trapped.py), and [phase4_explained.md](phase4_explained.md), which also tells the story of a share
whose holders really were trapped.

*Try it,* after the same commands:

```powershell
uv run python -c "import polars as pl; t = pl.read_parquet('data/processed/outcomes/jump_outcomes.parquet'); print(t.filter((pl.col('symbol') == 'INDBANK') & (pl.col('date').dt.year() == 2018)).select('future_entry_date', 'future_entry_price', 'future_crashed', 'future_trapped').to_dicts())"
```

The names start with `future_` as a warning: nobody could know them on the jump day.

## Step 7: what could be known that evening?

Go back to the evening of 23 January 2018. Which facts were on the table? The project writes down 20 for each jump. Some of them for INDBANK:

| fact | value |
|---|---|
| price of one share | Rs 33.55 |
| its own rise | 61.3% |
| trading during the rise, against normal | 3.2 times |
| its normal trading, against the typical small share | 0.44 times |
| days stuck at the upper limit | 0 |

The danger here is a **leak**: a fact that secretly knows the future. So the code deletes everything after the jump day and works out all facts again. If one
value changes, something peeked. None did.

*Look at:* [catalog.py](../src/exitrisk/features/catalog.py) for the list, [phase5_explained.md](phase5_explained.md) for INDBANK's whole card, [phase5_features.md](../reports/phase5_features.md) for the checks

## Step 8: what would the rule and the model have said?

The **simple rule** looks only at the price of one share: under Rs 20 high risk, Rs 20 to under Rs 80 medium, Rs 80 or more low. The **model** weighs 12 facts. Both were
frozen before they met the years 2020 and 2021.

You can ask both. This works right after `uv sync` and needs no data:

```powershell
uv run exitrisk rule --fact raw_price=33.55
uv run exitrisk model --fact raw_price=33.55 --fact own_return=0.61 --fact market_return=0.05 --fact largest_day_share=0.25 --fact fall_from_high=0 --fact swing_before=0.0265 --fact swing_during=0.0481 --fact turnover_multiple=3.16 --fact turnover_vs_market=0.44 --fact upper_locked_days=0 --fact price_vs_past_high=0.313 --fact market_jump_share=0.098
```

Both answer **medium**, and INDBANK crashed. So medium does not mean safe, just as high does not mean doomed. This share also belongs to the years from which both learned. It is an
example, and no test.

*Look at:* [rule_v1.json](../config/rule_v1.json) and [model_v1.json](../config/model_v1.json), the two frozen files, and [phase7_explained.md](phase7_explained.md) for the sum behind the model's answer

## Step 9: from one share to the result

INDBANK is one of 3,426 jumps that could be compared, and one of **335** that crashed. 335 of 3,426 is **9.8%**. For each jump, its similar shares are averaged first, and then all of these averages: **4.4%**.

The difference is +5.4 points. How sure is that? Jumps come in waves, so the code draws whole quarters of the calendar by lot, again and again, and looks at how far the difference moves: from +3.9 to +7.1.

Then came the contest. In 2020 and 2021 the riskiest fifth by share price held 36.2% of the crashes. The fifth picked by the model held 23.7%. So machine learning was **not shown to be better**.

*Look at:* [paired.py](../src/exitrisk/evaluate/paired.py), [resample.py](../src/exitrisk/evaluate/resample.py), and the reports [phase4_outcomes.md](../reports/phase4_outcomes.md) and [phase7_models.md](../reports/phase7_models.md)

## Step 10: why should you believe it?

Do not simply believe it. Check:

- **Was the plan first?** [analysis_plan_phase4.md](analysis_plan_phase4.md) was saved in Git before the first result
- **Does other code agree?** [second_outcomes.py](../src/exitrisk/proofs/second_outcomes.py) works everything out again: 20,651 windows, 0 differences. The same AI wrote both, so it is no independent check
- **Does the method invent a difference?** Ordinary shares treated as jumps show none, in 20 tries
- **What went wrong?** Every [phase record](phases/phase_04.md) lists its mistakes, and [PROJECT_STATE.md](PROJECT_STATE.md) has a table of corrections
- **What is still open?** The years from 2022 on are sealed. The final test is prepared and has not been run

**Where next?** Back to the [README](../README.md#where-to-read-next), which has a reading path for recruiters, students and researchers.
