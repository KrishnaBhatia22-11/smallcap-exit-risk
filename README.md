# Pump-and-Dump Risk Radar

A study of what happened to buyers after small Indian shares shot up: how often the price crashed, and whether people could still sell.

**It is not a scam detector and not advice.** It describes prices of the past. It never says that anybody manipulated a stock.

*Full title: Pump-and-Dump Risk Radar: A Machine Learning System for Estimating Crash and Exit Risk After Sharp Price Rises in Small
Indian Stocks. The repo is called `smallcap-exit-risk`. The title is older than the results: this is a study, and no alarm that warns you.*

## In 30 seconds

| | |
|---|---|
| **The question** | After a small share rises sharply, how often does it crash within 60 trading days (about three months), and can holders get out? |
| **How often a crash?** | In 2012 to 2021, **9.8%** of 3,426 sharp rises ended in a crash: the price fell 40% or more. For similar shares that had not jumped it was **4.4%**. About 90 of 100 did **not** crash |
| **Could holders sell?** | Mostly yes. But after **7.6%** of the jumps they could not sell for three days or longer. For similar shares it was **2.0%** |
| **Machine learning** | Tried fairly, and **not shown to be better** than simply looking at the price of one share |
| **Where it stands** | The study of 2012 to 2021 is finished and published here. What happened after the jumps of 2022 and later is kept closed, unseen, for one final test. There is no public website yet |

New here? Take the [guided tour in 10 steps](docs/START_HERE.md). It follows one real share from raw data to result.

## Contents

1. [The problem, told as a story](#the-problem-told-as-a-story)
2. [What we found](#what-we-found)
3. [What these results do not show](#what-these-results-do-not-show)
4. [Key words](#key-words)
5. [How it works](#how-it-works)
6. [The data](#the-data)
7. [Every phase, and its biggest mistake](#every-phase-and-its-biggest-mistake)
8. [How we kept it honest](#how-we-kept-it-honest)
9. [Where things are](#where-things-are)
10. [Run it yourself on Windows](#run-it-yourself-on-windows)
11. [Commands, tests and GitHub Actions](#commands-tests-and-github-actions)
12. [Technology, and why](#technology-and-why)
13. [Status](#status)
14. [Limits](#limits)
15. [Questions and answers](#questions-and-answers)
16. [How AI was used](#how-ai-was-used)
17. [Licence](#licence)
18. [Where to read next](#where-to-read-next)

## The problem, told as a story

*Asha and the numbers in this story are made up.*

A small share costs Rs 40. Six weeks later it costs Rs 65, and everybody in Asha's chat group talks about it. Asha buys at Rs 65.

For a few days nothing happens. Then the price turns. Asha decides to sell, and learns something new: the exchange does not let this share
fall by more than 5% in one day. At that limit everybody wants to sell and nobody wants to buy. Asha's order waits. The next day is the
same, and the next. After four such days the price is Rs 53, and Asha has not sold a single share.

So a late buyer faces **two** dangers. The price can fall, and the door can be shut while it falls. Many tools warn about unusual price
moves. This project asks what happened afterwards to the people who bought.

## What we found

All results are for 2012 to 2021. Six words are enough to read them. The exact meanings stand under [Key words](#key-words).

- A **jump** is a sharp rise: 50% or more in about six weeks, and much more than other small shares
- A **crash** is a fall of 40% or more below the price of buying, within 60 trading days
- **Trapped** means unable to sell for three days in a row or longer
- A **similar share** had nearly the same price and trading on the same day, but no jump. It shows what is normal
- A **point** is the difference between two percentages. From 4% to 10% is 6 points
- A **95% range** shows how unsure a number is. With other luck it could have landed anywhere in there. If the range of a *difference* includes
  zero, we have not shown any difference. Our ranges are a little too narrow, so a result that only just stays clear of zero is weak

### Crashes were about twice as common

| | crashed | 95% range |
|---|---|---|
| after a jump: 335 of 3,426 | **9.8%** | 6.9% to 13.6% |
| similar shares without a jump, on the same days: 16,813 cases | **4.4%** | 2.6% to 7.3% |
| difference | **+5.4 points** | +3.9 to +7.1 |

Note: a jump has up to five similar shares. We first take their average for each jump, so that every jump counts once.

Part of this gap belongs to how wild these shares are anyway. Against shares that swung just as much *during* the rise, the gap is
smaller: +3.8 points (+2.3 to +5.3). We thought of that check only after seeing the results, so it counts as weaker evidence.
[Full report](reports/phase4_outcomes.md)

### Some holders could not sell

**197 of 2,593 jumps (7.6%) left holders trapped for three days or more**, against 2.0% for similar shares. The difference is +5.6
points (+4.1 to +7.4).

Two warnings belong to this number:

- Nearly all trapped shares had a narrow daily limit: the price may move only 2% or 5% in one day. This was so in 222 of all 229 cases (the 197 and 32 more, which have no similar share to compare with). With such a
  limit a share gets stuck more easily. So the holders were really stuck, but the reason may be the limit and not the jump.
  [Details](reports/phase5b_checks.md)
- Most who tried could sell. We imagined a holder for each of 2,706 jumps who wants to sell once the price is 10% down. In 1,898 cases that
  happened, and 1,785 of them could sell on the next trading day

### Many ended higher, but fewer than normal

After 60 trading days 39.8% of the jumps stood more than 5% **higher** (35.0% to 43.8%). For similar shares it was 44.9%. Put all jumps
in a row from worst to best, and the one in the middle had lost 2.9%.

### The price of one share says something

The cheaper the share, the more often it crashed. This became a simple rule, frozen under the name `rule-v1`:

| price of one share | risk group | crashed, 2015 to 2019 | crashed, 2020 and 2021 |
|---|---|---|---|
| under Rs 20 | high | 77 of 291, 26.5% | 36 of 232, 15.5% |
| Rs 20 to under Rs 80 | medium | 83 of 599, 13.9% | 30 of 364, 8.2% |
| Rs 80 or more | low | 50 of 625, 8.0% | 20 of 465, 4.3% |

The table starts in 2015, because the rule needs earlier years to learn from. The order of the groups stayed the same, but the percentages
moved a lot. So the rule may say "high" or "low", and never "your risk is
26%". Cheap shares also crash more often without a jump. [Report](reports/phase6_rule.md)

### Machine learning was not shown to be better

We asked each method to pick the 20 of 100 jumps that look most dangerous. Then we counted: how many **of all crashes** were among them? Pure
luck finds 20%. A perfect method finds all of them.

| method | 2015 to 2019 (95% range) | 2020 and 2021, one look (95% range) |
|---|---|---|
| share price, `rule-v1` | 36.4% (30.1% to 41.9%) | **36.2%** (25.9% to 53.6%) |
| logistic regression, `model-v1` | **42.9%** (33.4% to 48.1%) | 23.7% (7.5% to 65.0%) |
| LightGBM | 41.0% (30.4% to 47.2%) | 27.2% (5.7% to 50.0%) |

**How to read this:** the best number of each period is bold, but the ranges overlap widely. The model led by 6.5 points in the first years. The range of
that lead goes from -2.4 to +11.1, which includes zero, so it can be luck. In the later years it was behind by 12.5 points, and that can be luck too
(-25.4 to +20.5). The model also gives a chance of a crash for each share. These chances did not fit what really happened, so it may only say low,
medium or high.
[Report](reports/phase7_models.md), [model card](docs/model_card.md)

## What these results do not show

- **Not a cause.** Crashes were more common after jumps. That does not prove that the jump caused them
- **Not manipulation.** We see prices and trading, never intentions. "Pump-and-dump-like" describes a shape on a chart
- **Not a forecast.** Nothing here says what a share will do. What happened after the jumps of 2022 and later has not been looked at
- **Not 3,426 separate proofs.** Jumps come in waves: when the whole market is excited, many shares jump together. All of them come from
  only 37 quarters. Ten years have 40, but the first months are needed as history
- **Not a proven rule.** We had seen earlier that cheap shares crash more often. Only new years can test the rule
- **Not that machine learning cannot work.** Only that we could not show a gain with two models and 254 crashes to learn from

**Why the counts differ.** We found 3,497 jumps. In 3,426 of them somebody could buy, no price was doubtful, and a similar share existed. To
judge who was trapped we use 2,593: from July 2014 on, because the source leaves out some trading before, and from a share price of Rs 10, because
the daily limit of cheaper shares cannot be worked out well. Both limits were fixed before any result. Of the crashes, 340 were counted: 254 in 2012 to 2019 and 86
in 2020 and 2021. 5 of them had no similar share, so the main table shows 335.

## Key words

| word | meaning | example |
|---|---|---|
| **small share** | a company share that is *not* among the 500 most traded securities. We have no company sizes, so "small" means "less traded" | a large company that hardly trades can count as small |
| **jump** | a rise of 50% or more in 30 trading days, and 50 points more than the typical small share | Rs 100 becomes Rs 170 while the typical small share gains 10%: a jump |
| **entry** | the first day after the jump on which somebody could really buy | the share is stuck at its upper limit for two days. Entry is on the third |
| **crash** | a closing price 40% or more below entry, within 60 trading days | bought at Rs 100, and it closes at Rs 60 or less |
| **lower limit** | the lowest price the exchange allows on one day | yesterday Rs 100, limit 5%: today not below Rs 95 |
| **trapped** | three or more days in a row on which a holder could not sell, at least one of them stuck at the lower limit | stuck, no trade, stuck: trapped. It is not always a loss |
| **similar share** | a small share with nearly the same price and trading, on the same day, that did not jump. Each jump has up to 5 | jump: Rs 40, trading Rs 10 lakh a day. Similar: Rs 45 and Rs 9 lakh |
| **train, tune, test** | the years to learn from (2012 to 2019), to check once (2020 and 2021), and the closed ones (2022 and later) | like exercises, a mock exam and the real exam |
| **sealed** | the prices of these years are on the computer, but no one has looked at what happened after the jumps. We know only how many there were | an exam paper in a closed envelope |
| **locked, frozen** | a rule or a model that may not be changed any more | `rule-v1` |

Every rule with its reason and weak point is in [docs/definitions.md](docs/definitions.md). More words: [docs/finance_basics.md](docs/finance_basics.md).

## How it works

```mermaid
flowchart TD
    A["Public NSE data<br/>2012 to 2026"] --> B["1. Clean dataset"]
    B --> C["2. Find jumps<br/>and similar shares"]
    C --> S[["Years from 2022 on<br/>SEALED"]]
    C --> D["3. What happened<br/>in the next 60 days?"]
    C --> E["4. What was known<br/>on the jump day?"]
    D --> F["5. Simple rule<br/>share price"]
    E --> F
    F --> G["6. Machine learning<br/>against the rule"]
    G --> H["7. One final test<br/>prepared, not run"]
    S --> H
```

1. **Clean dataset.** Download one fixed version of the data. Follow each company through new names and codes, and mark the days on which
   nobody traded instead of hiding them.
2. **Jumps and similar shares.** Find each sharp rise. For each one pick up to five similar shares that did not jump on that day.
   Everything from 2022 on goes into a sealed file, and only counts per year are shown.
3. **Outcomes.** From the first day somebody could buy, watch 60 trading days. Did it crash? Could a holder sell? Do the same for the similar
   shares.
4. **Facts of the jump day.** Describe each jump by 20 facts that were known that evening. Nothing from a later day may slip in.
5. **Simple rule.** Find a rule that a person can use without a computer, freeze it, and check it once on 2020 and 2021.
6. **Machine learning.** Train two models on 12 of the facts. With few crashes, more facts would mean learning luck. To count as better they must beat
   the simple rule, by conditions written down first.
7. **Final test.** The frozen rule and the frozen model will meet the sealed years one single time. The model takes part although
   it did not win: this was promised in writing, and only new years can decide.

## The data

| | |
|---|---|
| **Source** | [tejhq/indian-markets](https://huggingface.co/datasets/tejhq/indian-markets) on Hugging Face, made from the daily files of NSE, one of India's two large stock exchanges. We use one fixed version with checksums |
| **Years** | 2 January 2012 to 30 October 2026 |
| **Size after cleaning** | 6,862,047 rows, of which 6,620,181 are real trading days of a share. 3,182 companies |
| **Cleaning** | links renamed companies, marks 241,866 days without a trade, checks splits and bonuses, flags price steps that nothing explains |
| **Checks** | raw prices equal NSE's own files on every shared row, compared by a script. For 2012 to 2021, 99.9% of daily moves agree with Yahoo Finance. [Price audit](reports/price_audit.md) |

**Known faults**

- No source is fully independent, because all of them start at NSE. No person checked the prices by hand
- The true daily price limits are not in the data. We work them out from prices
- 494 companies stopped trading, and the data does not say why. Silence is not failure
- On 134 days our adjustment is or may be wrong. Such days never count in the main results

The full list is in the [data card](docs/data_card.md).

**Rights.** No data file is in this repo. The makers of the dataset hold no licence of an exchange, so they cannot pass on any right to publish
prices. Whether charts of named shares may be shown in public is **not settled**. Until then we add no new ones, and the website stays
offline. We cannot tell you what you are allowed to do. Read the terms of NSE before you share or sell anything made from this data.

## Every phase, and its biggest mistake

"Mistake" includes dangers that were noticed in time. Most were found by a reviewer and repaired before any result was published. Each record
lists the rest.

| phase | why, and what was done | result | biggest mistake found |
|---|---|---|---|
| [0](docs/phases/phase_00.md) Data check | Is public data good enough? Looked closely at one year | usable, with a list of faults | we said the data covers all test outcomes. The last months cannot |
| [1](docs/phases/phase_01.md) Rules | Fix words before results. 22 rules, each with a test | rules in simple words | a share that got stuck and vanished was left out. That hid the worst cases |
| [2](docs/phases/phase_02.md) Clean data | One table to trust. 15 years built and checked | equal to its source | we reported 15 companies cut in two. It was 70 |
| [2b](docs/phases/phase_02b.md) Finish the rules | A crash rate alone means little. Added similar shares | rules ready | joining two halves of a company made one seem to fall 68% in a day |
| [3](docs/phases/phase_03.md) Jumps | Find them, distrust them. Two programs, same list | 3,497 jumps | the line for "the typical small share" ran too low, so 5,025 jumps were found at first |
| [4](docs/phases/phase_04.md) Outcomes | The main question. Jumps against similar shares | 9.8% against 4.4% | our text claimed too much. Part of the gap is how wild the shares are |
| [5](docs/phases/phase_05.md) Facts | What was known that day? 20 facts, four searches for facts that secretly know the future | none found | the report would have said "no leak found" whatever the checks gave |
| [5B](docs/phases/phase_05b.md) Outside questions | Two reviews doubted us. Six extra checks | main result stands | our first answer hid that 97% of trapped cases are at narrow limits |
| [6](docs/phases/phase_06.md) Simple rule | Something honest to beat. Four rules, one chosen | the share price | a second run, only to repair a sentence, would have used up the one look at 2020 and 2021 |
| [7](docs/phases/phase_07.md) Machine learning | Is it worth it? Two models, one frozen | not shown to be better | the one look at 2020 and 2021 would have been used up even if a check had failed |

## How we kept it honest

- **Rules first.** Every rule and the exact words for every possible result were written down before the result was seen. Git shows the order
- **Two kinds of unseen years.** The rule and the model never learned from 2020 and 2021. Each was checked there one single time. But these years are
  no secret: their crashes are part of the main result above, and we had seen that cheap shares crash more often in them. So they are only a
  mock exam. The real exam is 2022 and later, and its crashes nobody has seen
- **Everything twice.** A second program, written from the rules, had to give the same answers: 20,651 outcome windows with 0 differences,
  and 42,656 model answers with 0 differences. The same AI wrote both, so this catches slips, not shared misunderstandings
- **Leak checks.** A fact of the jump day must not know later prices. We deleted the later prices, and then filled in nonsense. None of the 20 facts changed for any jump. That is strong evidence, and no proof
- **Shuffled results.** We mixed up 1,000 times which jump crashed. The rule then fell to about 20%, which is luck
- **Broken on purpose.** We put mistakes into copies of the code to see if the tests notice. At first many did not, so we wrote better ones
- **Reviews.** From phase 1 on, a fresh reviewer tried to prove each phase wrong

**Where we were wrong**

- The rules were changed **twice** after jumps had been counted, though before any outcome was known. The first list had 5,025 jumps, the
  second 3,634, the locked one 3,497. All three are kept in [reports/](reports/README.md)
- Our model looked better for five years and then lost its lead. We did not search for a better one afterwards
- We guessed most results in advance, and published the wrong guesses too

The full list is under "Corrections" in the [project state](docs/PROJECT_STATE.md).

## Where things are

| folder | what is inside |
|---|---|
| [`docs/`](docs/README.md) | rules, plans, decisions, explanations in simple words, and one record for each phase |
| [`reports/`](reports/README.md) | results, written by the commands |
| [`config/`](config/README.md) | every rule number, the frozen rule and the frozen model |
| [`src/exitrisk/`](src/exitrisk/README.md) | the code, one folder for each step |
| [`tests/`](tests/README.md) | tests on tiny made-up tables |
| [`api/`](api/README.md), [`web/`](web/README.md), [`agent/`](agent/README.md), [`mcp_server/`](mcp_server/README.md) | places for later parts, such as the website. Here there is only a note in each. See [Status](#status) |
| `data/` | made on your computer by the download. Never in Git |

**Open these 10 first**

1. [docs/START_HERE.md](docs/START_HERE.md): the guided tour
2. [docs/phase4_explained.md](docs/phase4_explained.md): the main result in simple words
3. [reports/phase4_outcomes.md](reports/phase4_outcomes.md): the same with every number
4. [docs/definitions.md](docs/definitions.md): all rules
5. [docs/phase7_explained.md](docs/phase7_explained.md): what a model is, and why ours did not win
6. [docs/model_card.md](docs/model_card.md): one page about the frozen model
7. [docs/data_card.md](docs/data_card.md): the data and its limits
8. [config/definitions.yaml](config/definitions.yaml): every number of the rules
9. [src/exitrisk/jumps/detect.py](src/exitrisk/jumps/detect.py): the code that finds a jump
10. [docs/PROJECT_STATE.md](docs/PROJECT_STATE.md): where the project is today

## Run it yourself on Windows

**You need** Windows, [Git](https://git-scm.com/downloads), [uv](https://docs.astral.sh/uv/getting-started/installation/) and about 3 GB of free disk space. The finished folder takes 1.5 GB.
uv brings the right Python by itself. All of this was tried on Windows 11 with 24 GB of memory. Less was not tried. `jumps` is the hungriest: we saw it use more than 4 GB.

**Quick look, no data needed.** Open PowerShell:

```powershell
git clone https://github.com/KrishnaBhatia22-11/smallcap-exit-risk.git
cd smallcap-exit-risk
uv sync
uv run exitrisk rule --fact raw_price=33.55
```

The last line asks the frozen rule about a share that cost Rs 33.55 on its jump day. `raw_price` is the price people really paid that day. The
answer is "medium risk". That is the name of a group of past cases, no forecast for a share of today.

**The whole study.** Run these in this order. Together they take about 2 hours and 15 minutes, and the computer may work alone. Each one writes a report into
`reports/`. `git diff --stat reports` shows what differs from ours. On 2 January 2027 we did this in a fresh copy with a fresh download,
all but the long `features` step. Only times, memory and the printed code version differed, and no result. Running a command again is harmless. The looks at 2020 and 2021 are
already used and recorded, and the commands refuse to show the sealed years.

| command | what it does | time here |
|---|---|---|
| `uv run exitrisk download --years 2012-2026` | gets the data and checks every checksum | 2 minutes |
| `uv run exitrisk download --years 2012,2024 --raw` | two more files, to compare raw with adjusted prices | 9 seconds |
| `uv run exitrisk panel` | builds the clean dataset | 27 seconds |
| `uv run exitrisk jumps` | finds the jumps and tries to prove the list wrong | 19 minutes |
| `uv run exitrisk outcomes` | works out crashes and trapped holders | 14 minutes |
| `uv run exitrisk features` | describes each jump, then searches for leaks | 1 hour 25 minutes |
| `uv run exitrisk review-checks` | answers the questions of two outside reviews | 3 minutes |
| `uv run exitrisk rule` | judges the simple rules | 2 minutes |
| `uv run exitrisk model` | compares machine learning with the share price | 9 minutes |

**If something goes wrong**

| message | what to do |
|---|---|
| `uv` is not recognized | close PowerShell, open it again, and try `uv --version` |
| `commit the method before a real run` | you changed code or config. Throw your change away with `git restore src config`, or save it with a Git commit first. This is on purpose |
| `does not match its published checksum` | a download broke off. Run the same command again |
| `Run exitrisk outcomes first`, or `features` | a step is missing. Run the commands in the order above |
| the computer becomes very slow | close other programs. `panel` and `features` need the most memory |

## Commands, tests and GitHub Actions

All commands: `uv run exitrisk --help`. The four checks that every change must pass:

```powershell
uv run ruff check
uv run ruff format --check
uv run mypy
uv run pytest
```

`ruff` looks for sloppy code, `mypy` checks types, and `pytest` runs more than 1,100 tests in about 8 minutes. They use tiny made-up tables,
so they need neither data nor internet.

[GitHub Actions](https://github.com/KrishnaBhatia22-11/smallcap-exit-risk/actions) runs the same four checks on a fresh Windows computer after every push.
It does not download the data, so it cannot repeat the study. One of the tests compares the numbers on this page with the reports.

## Technology, and why

| part | used for | why this one |
|---|---|---|
| Python 3.12 | everything | well known for data work |
| [uv](https://docs.astral.sh/uv/) | installing | everybody gets exactly the same versions with one command |
| Polars, Parquet files | millions of rows | fast on a normal laptop, without a server |
| Pydantic, YAML | rule numbers | every number in one file, and a typing mistake stops the program |
| scikit-learn, LightGBM | the two models | well known, and fixed to one version so that results repeat |
| Typer | commands | one clear command for each step |
| Matplotlib | charts in reports | simple and stable |
| pytest, mypy, ruff | tests and checks | find slips before they reach a result |
| GitHub Actions | checks after each push | proves that the code works on another computer |

## Status

| part | state |
|---|---|
| Data, rules, jumps, outcomes, facts, simple rule, machine learning | **done and published here**, for 2012 to 2021 |
| Final test on 2022 and later | **prepared, not run.** These years are sealed. Only the number of jumps and shares per year is known |
| Backend (API) and website | **built, but not published.** A first version exists only on a local branch on the author's computer, not in this repo. It is not online, because nobody has yet settled whether these prices may be shown in public |
| Launch, AI agent, MCP server, live scoreboard and more | planned. See the [roadmap](docs/ROADMAP.md) |

## Limits

1. Jumps and similar shares are alike in price and trading only. A difference has more than one possible reason
2. Everything comes from 37 quarters. Our ranges are a little too narrow, most of all for 2020 and 2021
3. Daily price limits are worked out, not given. Results about being trapped depend on them
4. Buying and selling happen on paper: closing price, any amount, no costs
5. "Small" means "less traded". Shares of the special small-company exchange (SME) are not in the data

## Questions and answers

**Can I use this to decide what to buy or sell?**
No. It describes groups of past cases, not your share, and it knows nothing after 2021.

**Does a "high" risk group mean the share will crash?**
No. Even in the high group most did not: 77 of 291 crashed in 2015 to 2019, and 36 of 232 in 2020 and 2021.

**Can it find a pump-and-dump scheme?**
No. Good news can lead to the same shape on a chart. Who did what, and why, cannot be seen in prices.

**Why publish that the model did not win?**
Because that is the result, and the next person need not try the same again.

**Why are the newest years sealed?**
A test counts only if nobody has seen the answers. Once opened, those years can never be a fair test again.

**Is "trapped" the same as losing money?**
No. In 105 of 229 cases the price was not below entry when holders first got stuck. They simply could not sell.

## How AI was used

I worked with Claude as a planning partner, and Claude Code wrote most of the code and text. I chose the question, approved the rules before any
outcome was seen, and decided what to publish. The reviewers inside each phase were AI as well. An AI also looked at the charts of single jumps, and found
no wrong label. I have not checked those charts by hand.

What AI got wrong is written down openly: in the [run log](docs/run_log.md), in each [phase record](docs/phases/phase_07.md), and in the table above.

## Licence

**There is no licence yet.** You may read this repo and run it for yourself. Please ask before you reuse or republish the code or the text.
The data has its own terms, see [The data](#the-data).

## Where to read next

| you are | read this | time |
|---|---|---|
| a **recruiter** | [In 30 seconds](#in-30-seconds), [Every phase, and its biggest mistake](#every-phase-and-its-biggest-mistake), then the [model card](docs/model_card.md) | 5 minutes |
| a **student** | the [guided tour](docs/START_HERE.md), then phases [3](docs/phase3_explained.md), [4](docs/phase4_explained.md), [5](docs/phase5_explained.md), [6](docs/phase6_explained.md) and [7](docs/phase7_explained.md) in simple words | 1 hour |
| a **researcher** | [definitions](docs/definitions.md), the [plan written before the outcomes](docs/analysis_plan_phase4.md), the [main report](reports/phase4_outcomes.md), the [price audit](reports/price_audit.md) | 2 hours |
