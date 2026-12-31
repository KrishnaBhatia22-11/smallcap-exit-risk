# Web price check: 10 of the 20 rows

This file records a comparison that the owner reported. It was not made by a command. The owner's own file,
`phase2_manual_check.csv`, was not changed.

**In one line:** 10 of the 20 rows were compared with public price pages. Nine match, and one has a likely
explanation. **The training years, 2012 to 2019, are not checked at all.**

## Who did it, and how

- On 2026-12-31 the planning chat, an AI assistant, compared the rows with public price pages: EquityPandit,
  Yahoo Finance and Goodreturns. The owner did **not** do it by hand.
- The coding assistant that keeps this repo did not open those pages. It copied down the result and looked for a
  cause for SGIL in our own data.
- Which website was used for which row was not recorded: [X].

## Result

| date | symbol | open, high, low, close | volume | result |
|---|---|---|---|---|
| 2021-05-05 | EMKAY | match | match | ok |
| 2022-06-08 | SGIL | all four about 2.4% lower on the website | match | likely explained, see below |
| 2022-08-11 | TNPL | match | match | ok |
| 2023-07-31 | EMAMIREAL | match | match | ok |
| 2023-08-31 | GUFICBIO | match | match | ok |
| 2024-04-04 | PDMJEPAPER | match | match | ok |
| 2024-12-24 | KSOLVES | match | match | ok |
| 2025-03-27 | GMRAIRPORT | match | match | ok |
| 2025-08-21 | DIL | match | match | ok |
| 2026-07-01 | RICOAUTO | match | match | ok |

## SGIL: why the website may be lower

Our `actions.parquet` has two later actions for SGIL:

| ex-date | action | adjusted in our data |
|---|---|---|
| 2024-09-11 | rights issue, 1 new share for 10 old ones, "Premium Rs 315" | no. The publisher never adjusts rights issues |
| 2025-09-17 | dividend of Re 1 | yes, by 0.17% |

The last raw close before the rights issue was Rs 443.10. The new shares were cheaper, so each share is worth a
little less afterwards. A website that adjusts for this lowers all older prices:

- If the new shares cost Rs 325 (a premium of 315 plus a face value of 10): (10 x 443.10 + 325) / 11 = 432.36.
  That is **2.42% lower**, which fits.
- If they cost Rs 315: 431.45, or 2.63% lower.

The face value is not in our data, so the Rs 325 is an assumption. **This is a likely cause, not a proven one.**
Our own price for that day is the raw price, as it should be.

What it means for the study: our prices are not adjusted for rights issues. That is known. A jump with a rights
issue inside its 30 days is marked and stays out of the main rates.

## Still open

These 10 rows are **not checked**. This must be done **before Phase 4 starts**.

| date | symbol | period |
|---|---|---|
| 2012-01-06 | ADORWELD | train |
| 2013-09-02 | SHILPI | train |
| 2014-05-22 | WELSPUNIND | train |
| 2015-02-02 | GOLDENTOBC | train |
| 2016-06-10 | PARABDRUGS | train |
| 2016-10-30 | LLOYDELENG | train |
| 2017-04-07 | AIFL | train |
| 2018-03-06 | MERCK | train |
| 2019-02-27 | HONAUT | train |
| 2020-01-08 | ADANIGAS | tune |

All checked rows are from 2021 or later. Nobody may say that the prices of the training years were checked
against another source.
