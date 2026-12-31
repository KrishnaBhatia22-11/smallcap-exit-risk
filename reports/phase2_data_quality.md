# Phase 2 data quality report

Made by `uv run exitrisk panel`. Do not edit by hand. Source: `tejhq/indian-markets` at `627518cf9afbce750ebb25e9c4ef8e222f369585`.

These are counts about the data. No jump, locked day, crash, trapped case, exit gap or rate was calculated.

## Problems found, worst first

### 1. Silence is not failure, and the data does not say which it is

**Found.** 494 companies are labelled stopped: at least 60 silent trading days up to the end, and no later stock of the same company. The reason is not in the data. Only 2 merger actions exist, so a bank that merged into another looks the same as a company that collapsed.

**What it could do.** The stopped-trading rule would count mergers as bad endings. Rates could be too high.

### 2. Some companies are cut in two

**Found.** 15 companies that changed symbol and ISIN together were joined. 55 others are followed by a new stock with the same company code, but do not meet the rule, mostly because the gap is longer than 30 calendar days. They are labelled 'came_back_later', not 'stopped'. The same code is strong evidence of the same company, not proof.

**What it could do.** Prices before and after a join cannot be compared, because the publisher's adjustment factor starts again. Every join is a price break, so jumps near one stay out of the main rates. The second half of the others must build up its history again. Holders of the first half still could not sell during the gap.

### 3. Many companies vanish on the same day

**Found.** 18 companies are labelled as a mass stop, with their last trade on 2015-01-29. 21 more began a long gap then. So many on one day points to a change in the market or in the source, not to separate failures. The cause is not proven.

**What it could do.** They could be counted as holders who could not sell. Stopped results are therefore shown with and without them.

### 4. Small companies have many missing days from April 2013 to early 2014

**Found.** Companies have 40,702 added no-trade rows in 2013, against 11,357 in 2012 and 17,622 in 2014. The data does not say if these stocks did not trade or if the source left rows out.

**What it could do.** Days that look impossible to sell on may only be missing. Trapped cases in this period could be too high, so the main trapped results start on 2014-07-01.

### 5. Series BZ is missing before July 2014

**Found.** BZ holds companies that broke listing rules. The files have no BZ rows for 2012 and 2013.

**What it could do.** A stock moved to BZ looks silent in the early years although it may have traded.

### 6. Large price steps without an adjustment

**Found.** Apart from tiny prices, 65 company breaks remain. 30 of them come after more than 20 trading days without a trade, so they can be real moves. The others include share consolidations and rights issues with no adjustment. All 316 rights issues of companies are unadjusted.

**What it could do.** A consolidation would look like a huge jump and a rights issue like a crash. The rules leave these windows out. Steps under 1.5 times are caught only on the day of an adjusted action.

### 7. An adjustment can be made and still be wrong

**Found.** After 5 adjusted actions of companies the opening step is still above 1.25 times, or below 1 divided by it. 'Adjusted' only means that the publisher applied the filed ratio. They are listed under Corporate actions.

**What it could do.** All of these now count as price breaks. Smaller steps are not caught and would look like real moves.

### 8. Price limits after a large dividend

**Found.** On 334 company ex-dates a dividend moved the price by more than 5%. The exchange's previous close is still the old price there, so a normal day could look locked.

**What it could do.** Little now: the limit is unknown on a day with dividends of 2% or more of the last raw close, and when the amount is missing. Dividends that are not in the actions file are not caught.

### 9. Delivery data is missing for whole series, not at random

**Found.** 610,218 trades have no delivery value, and 610,217 of them are in series BE or BZ.

**What it could do.** 'Missing' gives away that a stock is restricted. A model must not treat it as noise.

### 10. Some sessions are not normal days

**Found.** 28 trading days were short or on a weekend. They stay in the calendar. In 1 session(s) no company traded at all, so that date is not a trading day.

**What it could do.** Each short day uses up a day of a 60-day window. Stocks that skip it get a no-trade row.

### 11. Most price breaks are tiny prices, and do no harm

**Found.** 1,975 of 2,040 company breaks follow a close of Rs 0.5 or less, in 35 stocks. One price step of 5 paise is half of a price of 10 paise. These are real trades, not errors.

**What it could do.** In 0 of them the stock closed at Rs 5 or more in the 95 trading days before. Only those could leave out a jump, because cheaper stocks cannot jump under the rules.

### 12. A few actions are filed under the wrong company

**Found.** In 2 actions the ISIN and the symbol point to two different companies. The symbol was used.

**What it could do.** Nothing so far: they are dividends, which create no event.

## Size by year

| year | trading days | rows | real trades | added no-trade rows | stocks | company stocks | company trades | company added rows | rows without a valid top-500 list | days with an unknown price limit |
|---|---|---|---|---|---|---|---|---|---|---|
| 2012 | 251 | 390,856 | 379,051 | 11,805 | 1,596 | 1,557 | 370,384 | 11,357 | 0 | 460 |
| 2013 | 250 | 393,249 | 352,115 | 41,134 | 1,602 | 1,562 | 343,064 | 40,702 | 0 | 573 |
| 2014 | 244 | 384,573 | 366,370 | 18,203 | 1,599 | 1,554 | 356,580 | 17,622 | 0 | 306 |
| 2015 | 248 | 388,616 | 369,708 | 18,908 | 1,662 | 1,604 | 358,665 | 17,844 | 0 | 271 |
| 2016 | 247 | 399,688 | 383,076 | 16,612 | 1,688 | 1,624 | 370,498 | 14,536 | 0 | 217 |
| 2017 | 248 | 413,218 | 396,376 | 16,842 | 1,742 | 1,676 | 382,894 | 14,778 | 0 | 182 |
| 2018 | 246 | 420,674 | 406,387 | 14,287 | 1,752 | 1,679 | 390,934 | 13,193 | 0 | 190 |
| 2019 | 245 | 423,746 | 408,521 | 15,225 | 1,804 | 1,719 | 390,799 | 14,203 | 0 | 294 |
| 2020 | 252 | 444,439 | 428,336 | 16,103 | 1,861 | 1,748 | 406,991 | 15,539 | 0 | 300 |
| 2021 | 248 | 459,300 | 445,386 | 13,914 | 2,019 | 1,873 | 419,500 | 13,712 | 0 | 246 |
| 2022 | 248 | 494,930 | 481,855 | 13,075 | 2,121 | 1,939 | 447,792 | 13,001 | 0 | 338 |
| 2023 | 246 | 519,239 | 505,879 | 13,360 | 2,256 | 2,031 | 463,675 | 12,804 | 0 | 294 |
| 2024 | 249 | 561,207 | 547,291 | 13,916 | 2,420 | 2,135 | 494,619 | 13,783 | 0 | 282 |
| 2025 | 249 | 606,819 | 594,690 | 12,129 | 2,653 | 2,291 | 529,152 | 11,951 | 0 | 277 |
| 2026 | 205 | 561,493 | 555,140 | 6,353 | 3,044 | 2,647 | 487,265 | 6,181 | 0 | 253 |

## Checks against the source files

Every number should be 0.

| check | problems |
|---|---|
| difference in row count | 0 |
| source rows missing from the panel | 0 |
| panel trades not in the source | 0 |
| repeated stock and day | 0 |
| rows outside first and last trade | 0 |
| stock-days missing or too many | 0 |
| added rows that look like trades | 0 |
| added rows without a carried price | 0 |
| added rows with a wrong carried price | 0 |

Odd prices in real trades:

| check | rows |
|---|---|
| high below low | 0 |
| close outside low-high | 0 |
| open outside low-high | 0 |
| zero, negative or missing price | 0 |

## Raw against adjusted prices

Raw 2012 has 379,065 rows and adjusted 2012 has 379,065. Different values in all 11 compared columns together: 0. They match, so the other raw years were not downloaded.

## Stock identity

4,891 pairs of symbol and ISIN became 3,804 stocks. 441 stocks had more than one symbol and 539 had more than one ISIN.

Links made:

| reason | links |
|---|---|
| new ISIN, same symbol | 568 |
| same company code, new symbol and ISIN | 15 |

Companies that came back with a new symbol and a new ISIN, and were joined. The first day after each join counts as a price break, whatever the step:

| old_symbol | old_isin | old_last | new_symbol | new_isin | new_first | gap_calendar_days |
|---|---|---|---|---|---|---|
| NANDAN | INE875G01022 | 2012-03-06 | NANDANEXIM | INE875G01030 | 2012-03-23 | 17 |
| PROVOGUE | INE968G01025 | 2012-03-06 | PROVOGE | INE968G01033 | 2012-03-26 | 20 |
| ARL | INE211C01029 | 2012-05-11 | ARVINDREM | INE211C01037 | 2012-06-08 | 28 |
| CINEMAX | INE704H01014 | 2012-05-16 | CINEPRO | INE704H01022 | 2012-06-13 | 28 |
| RESURGERE | INE774I01023 | 2012-06-13 | RMMIL | INE774I01031 | 2012-06-27 | 14 |
| FUTUREVENT | INE220J01017 | 2013-06-20 | FVIL | INE220J01025 | 2013-07-04 | 14 |
| CASTROL | INE172A01019 | 2014-02-26 | CASTROLIND | INE172A01027 | 2014-03-14 | 16 |
| GULFOILCOR | INE077F01027 | 2014-06-03 | GULFCORP | INE077F01035 | 2014-06-26 | 23 |
| PALREDTECH | INE218G01025 | 2016-04-25 | PALREDTEC | INE218G01033 | 2016-05-09 | 14 |
| ESL | INE481K01013 | 2018-06-11 | ELECTROSL | INE481K01021 | 2018-06-19 | 8 |
| SIGNET | INE529F01027 | 2018-08-10 | SIGIND | INE529F01035 | 2018-08-29 | 19 |
| MONNETISPA | INE743C01013 | 2018-08-28 | AIONJSW | INE743C01021 | 2018-09-14 | 17 |
| OCLINDIA | INE00R701017 | 2019-01-04 | DALBHARAT | INE00R701025 | 2019-01-22 | 18 |
| ALOKTEXT | INE270A01011 | 2020-01-30 | ALOKINDS | INE270A01029 | 2020-02-19 | 20 |
| SUBEX | INE754A01014 | 2020-10-21 | SUBEXLTD | INE754A01055 | 2020-11-05 | 15 |

These pairs look related but do not meet the rule. They were **not** linked:

| reason | pairs |
|---|---|
| same company code, new symbol and ISIN, gap too long | 51 |
| same symbol and company code, gap too long | 6 |
| same symbol, different company code | 8 |
| symbol and ISIN changed together | 36 |

| reason | old_symbol | old_isin | old_last | new_symbol | new_isin | new_first | gap_calendar_days |
|---|---|---|---|---|---|---|---|
| same company code, new symbol and ISIN, gap too long | EONELECT | INE076H01017 | 2012-05-07 | EON | INE076H01025 | 2012-06-07 | 31 |
| same company code, new symbol and ISIN, gap too long | MORARJETEX | INE161G01019 | 2012-08-10 | MORARJEE | INE161G01027 | 2012-09-18 | 39 |
| same company code, new symbol and ISIN, gap too long | NORTHGATE | INE217G01019 | 2012-07-11 | GREENFIRE | INE217G01027 | 2012-10-16 | 97 |
| same company code, new symbol and ISIN, gap too long | SUNCLAYTON | INE105A01027 | 2012-09-06 | SUNCLAYLTD | INE105A01035 | 2012-10-23 | 47 |
| same company code, new symbol and ISIN, gap too long | GUJSIDHCEM | INE542A01013 | 2013-02-21 | GSCLCEMENT | INE542A01039 | 2013-05-15 | 83 |
| same company code, new symbol and ISIN, gap too long | DUNCANSIND | INE508A01014 | 2013-05-22 | DUNCANSLTD | INE508A01022 | 2013-07-05 | 44 |
| same company code, new symbol and ISIN, gap too long | SUJANATOW | INE333I01028 | 2013-08-06 | SUJANATWR | INE333I01036 | 2013-09-11 | 36 |
| same company code, new symbol and ISIN, gap too long | PEACOCKIND | INE600A01019 | 2013-07-05 | PILIND | INE600A01027 | 2013-10-09 | 96 |
| same company code, new symbol and ISIN, gap too long | CILNOVA | INE672K01017 | 2013-12-04 | CNOVAPETRO | INE672K01025 | 2014-02-03 | 61 |
| same company code, new symbol and ISIN, gap too long | PALRED | INE218G01017 | 2015-07-07 | PALREDTECH | INE218G01025 | 2015-10-07 | 92 |
| same company code, new symbol and ISIN, gap too long | UTTAMVALUE | INE292A01015 | 2016-03-23 | UVSL | INE292A01023 | 2016-06-24 | 93 |
| same company code, new symbol and ISIN, gap too long | NGCT | INE970N01019 | 2016-08-24 | SPCENET | INE970N01027 | 2017-01-10 | 139 |
| same company code, new symbol and ISIN, gap too long | BHAGYNAGAR | INE458B01028 | 2017-03-09 | BHAGYANGR | INE458B01036 | 2017-05-17 | 69 |
| same company code, new symbol and ISIN, gap too long | TUBEINVEST | INE149A01025 | 2017-08-23 | TIFIN | INE149A01033 | 2017-09-25 | 33 |
| same company code, new symbol and ISIN, gap too long | SHIVTEX | INE705C01012 | 2017-11-02 | SHIVATEX | INE705C01020 | 2017-12-26 | 54 |
| same company code, new symbol and ISIN, gap too long | HBSTOCK | INE550B01014 | 2018-03-08 | HBSL | INE550B01022 | 2018-07-26 | 140 |
| same company code, new symbol and ISIN, gap too long | MANDHANA | INE087J01010 | 2019-02-13 | MIL | INE087J01028 | 2019-06-07 | 114 |
| same company code, new symbol and ISIN, gap too long | RUCHISOYA | INE619A01027 | 2019-11-13 | RUCHI | INE619A01035 | 2020-01-27 | 75 |
| same company code, new symbol and ISIN, gap too long | BAFNAPHARM | INE878I01014 | 2019-08-23 | BAFNAPH | INE878I01022 | 2020-03-02 | 192 |
| same company code, new symbol and ISIN, gap too long | RAJOIL | INE294G01018 | 2018-06-27 | ROML | INE294G01026 | 2020-10-07 | 833 |
| same company code, new symbol and ISIN, gap too long | ORCHIDPHAR | INE191A01019 | 2019-07-24 | ORCHPHARMA | INE191A01027 | 2020-11-03 | 468 |
| same company code, new symbol and ISIN, gap too long | ORTINLABSS | INE749B01012 | 2021-01-11 | ORTINLAB | INE749B01020 | 2021-03-30 | 78 |
| same company code, new symbol and ISIN, gap too long | NORTHGATE | INE217G01019 | 2012-07-11 | PROINDIA | INE217G01035 | 2021-05-20 | 3,235 |
| same company code, new symbol and ISIN, gap too long | PROSEED | INE217G01027 | 2021-02-01 | PROINDIA | INE217G01035 | 2021-05-20 | 108 |
| same company code, new symbol and ISIN, gap too long | CHEMPLAST | INE488A01027 | 2012-06-15 | CHEMPLASTS | INE488A01050 | 2021-08-24 | 3,357 |
| same company code, new symbol and ISIN, gap too long | ABMINTLTD | INE251C01017 | 2021-07-26 | ABMINTLLTD | INE251C01025 | 2021-09-13 | 49 |
| same company code, new symbol and ISIN, gap too long | DIGJAMLTD | INE731U01010 | 2021-03-02 | DIGJAMLMTD | INE731U01028 | 2021-10-18 | 230 |
| same company code, new symbol and ISIN, gap too long | 3IINFOTECH | INE748C01020 | 2021-08-27 | 3IINFOLTD | INE748C01038 | 2021-10-22 | 56 |
| same company code, new symbol and ISIN, gap too long | SELMCL | INE105I01012 | 2021-03-08 | SELMC | INE105I01020 | 2021-10-28 | 234 |
| same company code, new symbol and ISIN, gap too long | SEZAL | INE955I01036 | 2021-04-22 | SEJALLTD | INE955I01044 | 2021-12-13 | 235 |
| same company code, new symbol and ISIN, gap too long | MIC | INE287C01029 | 2021-06-21 | MICEL | INE287C01037 | 2021-12-20 | 182 |
| same company code, new symbol and ISIN, gap too long | RAJRAYON | INE533D01024 | 2021-10-22 | RAJRILTD | INE533D01032 | 2022-03-16 | 145 |
| same company code, new symbol and ISIN, gap too long | SUPPETRO | INE663A01017 | 2022-04-06 | SPLPETRO | INE663A01025 | 2022-05-24 | 48 |
| same company code, new symbol and ISIN, gap too long | BARTRONICS | INE855F01034 | 2022-11-17 | ASMS | INE855F01042 | 2023-02-09 | 84 |
| same company code, new symbol and ISIN, gap too long | PONDYOXIDE | INE063E01038 | 2015-01-07 | POCL | INE063E01046 | 2023-03-06 | 2,980 |
| same company code, new symbol and ISIN, gap too long | ANDHRACEMT | INE666E01012 | 2023-03-02 | ACL | INE666E01020 | 2023-05-10 | 69 |
| same company code, new symbol and ISIN, gap too long | DOLPHINOFF | INE920A01011 | 2020-05-26 | DOLPHIN | INE920A01029 | 2023-08-21 | 1,182 |
| same company code, new symbol and ISIN, gap too long | DIAPOWER | INE989C01012 | 2022-09-12 | DIACABS | INE989C01020 | 2023-09-18 | 371 |
| same company code, new symbol and ISIN, gap too long | SICAL | INE075B01012 | 2022-12-28 | SICALLOG | INE075B01020 | 2023-10-12 | 288 |
| same company code, new symbol and ISIN, gap too long | TANTIACONS | INE388G01018 | 2023-07-20 | TCLCONS | INE388G01026 | 2023-10-16 | 88 |
| same company code, new symbol and ISIN, gap too long | SABTN | INE416A01036 | 2024-01-23 | SABTNL | INE416A01044 | 2024-04-02 | 70 |
| same company code, new symbol and ISIN, gap too long | VICEROY | INE048C01017 | 2023-10-19 | VHLTD | INE048C01025 | 2024-04-03 | 167 |
| same company code, new symbol and ISIN, gap too long | UJAAS | INE899L01022 | 2023-11-02 | UEL | INE899L01030 | 2024-04-16 | 166 |
| same company code, new symbol and ISIN, gap too long | RNAVAL | INE542F01012 | 2023-07-13 | SWANDEF | INE542F01020 | 2025-01-21 | 558 |
| same company code, new symbol and ISIN, gap too long | HEXAWARE | INE093A01033 | 2020-10-30 | HEXT | INE093A01041 | 2025-02-19 | 1,573 |
| same company code, new symbol and ISIN, gap too long | CURATECH | INE117B01012 | 2021-04-12 | CURAA | INE117B01020 | 2025-03-24 | 1,442 |
| same company code, new symbol and ISIN, gap too long | INDOSOLAR | INE866K01015 | 2022-06-24 | WAAREEINDO | INE866K01023 | 2025-06-19 | 1,091 |
| same company code, new symbol and ISIN, gap too long | DHFL | INE202B01012 | 2021-06-11 | PIRAMALFIN | INE202B01038 | 2025-11-07 | 1,610 |
| same company code, new symbol and ISIN, gap too long | NTL | INE333I01036 | 2024-12-02 | NEUEON | INE333I01044 | 2025-12-23 | 386 |
| same company code, new symbol and ISIN, gap too long | SUJANATOW | INE333I01028 | 2013-08-06 | NEUEON | INE333I01044 | 2025-12-23 | 4,522 |
| same company code, new symbol and ISIN, gap too long | SPENTEX | INE376C01020 | 2024-01-11 | CLCIND | INE376C01038 | 2026-01-30 | 750 |
| same symbol and company code, gap too long | SUMEETINDS | INE235C01010 | 2024-10-17 | SUMEETINDS | INE235C01028 | 2025-06-19 | 245 |
| same symbol and company code, gap too long | EASTSILK | INE962C01027 | 2024-03-06 | EASTSILK | INE962C01035 | 2025-08-18 | 530 |
| same symbol and company code, gap too long | DSKULKARNI | INE891A01014 | 2018-03-20 | DSKULKARNI | INE891A01022 | 2026-08-03 | 3,058 |
| same symbol and company code, gap too long | BURNPUR | INE817H01014 | 2025-01-29 | BURNPUR | INE817H01022 | 2026-08-11 | 559 |
| same symbol and company code, gap too long | KSE | INE953E01014 | 2015-01-29 | KSE | INE953E01022 | 2026-08-17 | 4,218 |
| same symbol and company code, gap too long | MBECL | INE748A01016 | 2025-02-20 | MBECL | INE748A01024 | 2026-09-01 | 558 |
| same symbol, different company code | BANKBEES | INF732E01078 | 2019-12-19 | BANKBEES | INF204KB15I9 | 2019-12-20 | 1 |
| same symbol, different company code | GOLDBEES | INF732E01102 | 2019-12-19 | GOLDBEES | INF204KB17I5 | 2019-12-20 | 1 |
| same symbol, different company code | HNGSNGBEES | INF732E01227 | 2019-12-19 | HNGSNGBEES | INF204KB19I1 | 2019-12-20 | 1 |
| same symbol, different company code | NIFTYBEES | INF732E01011 | 2019-12-19 | NIFTYBEES | INF204KB14I2 | 2019-12-20 | 1 |
| same symbol, different company code | PSUBNKBEES | INF732E01110 | 2019-12-19 | PSUBNKBEES | INF204KB16I7 | 2019-12-20 | 1 |
| same symbol, different company code | KOTAKGOLD | INF373I01049 | 2021-07-22 | KOTAKGOLD | INF174KA1HJ8 | 2021-07-23 | 1 |
| same symbol, different company code | LICMFGOLD | INF397L01554 | 2026-03-05 | LICMFGOLD | INF767K01SM1 | 2026-03-06 | 1 |
| same symbol, different company code | PSUBANK | INF373I01023 | 2026-07-09 | PSUBANK | INF174KA1A86 | 2026-07-10 | 1 |
| symbol and ISIN changed together | IGOLD | INF109K01FV4 | 2016-06-09 | INV20 | INF109KB1WY5 | 2016-06-28 | 19 |
| symbol and ISIN changed together | BHARATIWIN | INF109KB15Y7 | 2018-04-18 | ICICI500 | INF109KC1CZ3 | 2018-05-16 | 28 |
| symbol and ISIN changed together | IPRU5008 | INF109KC1E27 | 2019-07-18 | ICICIBANKP | INF109KC1E35 | 2019-08-14 | 27 |
| symbol and ISIN changed together | NETFNV20 | INF204KA17D8 | 2019-12-19 | BANKBEES | INF204KB15I9 | 2019-12-20 | 1 |
| symbol and ISIN changed together | NETFNV20 | INF204KA17D8 | 2019-12-19 | GOLDBEES | INF204KB17I5 | 2019-12-20 | 1 |
| symbol and ISIN changed together | NETFNV20 | INF204KA17D8 | 2019-12-19 | HNGSNGBEES | INF204KB19I1 | 2019-12-20 | 1 |
| symbol and ISIN changed together | NETFNV20 | INF204KA17D8 | 2019-12-19 | NIFTYBEES | INF204KB14I2 | 2019-12-20 | 1 |
| symbol and ISIN changed together | NETFNV20 | INF204KA17D8 | 2019-12-19 | PSUBNKBEES | INF204KB16I7 | 2019-12-20 | 1 |
| symbol and ISIN changed together | ICICI500 | INF109KC1CZ3 | 2021-10-28 | ICICICONSU | INF109KC1V42 | 2021-11-02 | 5 |
| symbol and ISIN changed together | MOLOWVOL | INF247L01BA3 | 2022-08-11 | MOQUALITY | INF247L01BH8 | 2022-08-26 | 15 |
| symbol and ISIN changed together | MOMOMENTUM | INF247L01AX7 | 2022-08-11 | MOQUALITY | INF247L01BH8 | 2022-08-26 | 15 |
| symbol and ISIN changed together | MOLOWVOL | INF247L01BA3 | 2022-08-11 | MOVALUE | INF247L01BE5 | 2022-08-26 | 15 |
| symbol and ISIN changed together | MOMOMENTUM | INF247L01AX7 | 2022-08-11 | MOVALUE | INF247L01BE5 | 2022-08-26 | 15 |
| symbol and ISIN changed together | HDFCNIFBAN | INF179KC1AN8 | 2024-02-01 | HDFCPSUBK | INF179KC1HW4 | 2024-02-07 | 6 |
| symbol and ISIN changed together | HDFCNIFIT | INF179KC1DX1 | 2024-02-01 | HDFCPSUBK | INF179KC1HW4 | 2024-02-07 | 6 |
| symbol and ISIN changed together | HDFCPVTBAN | INF179KC1DW3 | 2024-02-01 | HDFCPSUBK | INF179KC1HW4 | 2024-02-07 | 6 |
| symbol and ISIN changed together | HDFCSENSEX | INF179KC1973 | 2024-02-01 | HDFCPSUBK | INF179KC1HW4 | 2024-02-07 | 6 |
| symbol and ISIN changed together | BANKETFADD | INF740KA1RX3 | 2025-12-12 | MIDCAPADD | INF740KA1WW5 | 2025-12-18 | 6 |
| symbol and ISIN changed together | GOLDETFADD | INF740KA1SW3 | 2025-12-12 | MIDCAPADD | INF740KA1WW5 | 2025-12-18 | 6 |
| symbol and ISIN changed together | ITETFADD | INF740KA1SX1 | 2025-12-12 | MIDCAPADD | INF740KA1WW5 | 2025-12-18 | 6 |
| symbol and ISIN changed together | NIFTY50ADD | INF740KA1CL0 | 2025-12-12 | MIDCAPADD | INF740KA1WW5 | 2025-12-18 | 6 |
| symbol and ISIN changed together | BANKETFADD | INF740KA1RX3 | 2025-12-12 | SMALLADD | INF740KA1WX3 | 2025-12-18 | 6 |
| symbol and ISIN changed together | GOLDETFADD | INF740KA1SW3 | 2025-12-12 | SMALLADD | INF740KA1WX3 | 2025-12-18 | 6 |
| symbol and ISIN changed together | ITETFADD | INF740KA1SX1 | 2025-12-12 | SMALLADD | INF740KA1WX3 | 2025-12-18 | 6 |
| symbol and ISIN changed together | NIFTY50ADD | INF740KA1CL0 | 2025-12-12 | SMALLADD | INF740KA1WX3 | 2025-12-18 | 6 |
| symbol and ISIN changed together | BANKETFADD | INF740KA1RX3 | 2025-12-12 | NEXT50ADD | INF740KA1XU7 | 2026-01-09 | 28 |
| symbol and ISIN changed together | GOLDETFADD | INF740KA1SW3 | 2025-12-12 | NEXT50ADD | INF740KA1XU7 | 2026-01-09 | 28 |
| symbol and ISIN changed together | ITETFADD | INF740KA1SX1 | 2025-12-12 | NEXT50ADD | INF740KA1XU7 | 2026-01-09 | 28 |
| symbol and ISIN changed together | NIFTY50ADD | INF740KA1CL0 | 2025-12-12 | NEXT50ADD | INF740KA1XU7 | 2026-01-09 | 28 |
| symbol and ISIN changed together | GROWWGOLD | INF666M01IW1 | 2026-02-05 | GROWWPSE | INF666M01NQ3 | 2026-02-11 | 6 |
| symbol and ISIN changed together | GROWWSLVR | INF666M01LA1 | 2026-02-05 | GROWWPSE | INF666M01NQ3 | 2026-02-11 | 6 |
| symbol and ISIN changed together | GROWWGOLD | INF666M01IW1 | 2026-02-05 | GROWWHOSPI | INF666M01OD9 | 2026-03-05 | 28 |
| symbol and ISIN changed together | GROWWSLVR | INF666M01LA1 | 2026-02-05 | GROWWHOSPI | INF666M01OD9 | 2026-03-05 | 28 |
| symbol and ISIN changed together | IVZINNIFTY | INF205K01DA9 | 2026-07-30 | IVZBANKNF | INF205KA1CB9 | 2026-08-21 | 22 |
| symbol and ISIN changed together | IVZINNIFTY | INF205K01DA9 | 2026-07-30 | IVZSENSEX | INF205KA1CA1 | 2026-08-21 | 22 |
| symbol and ISIN changed together | GSEC10ABSL | INF209KC1142 | 2026-10-19 | BIRLATOTAL | INF209KC1746 | 2026-10-27 | 8 |

## Kinds of security

| security_type | stocks | real trades | the study can use it |
|---|---|---|---|
| company | 3,182 | 6,212,812 | yes |
| dvr | 5 | 14,161 | no |
| fund | 385 | 391,601 | no |
| rights_entitlement | 232 | 1,607 | no |

## Calendar

3,676 trading days from 2012-01-02 to 2026-10-30. On these 28 the session was short or on a weekend. Companies traded, so they stay:

| date | weekday | instruments | companies | turnover / usual day | weekend | short_session |
|---|---|---|---|---|---|---|
| 2012-01-07 | Saturday | 1,345 | 1,317 | 0.11 | True | True |
| 2012-03-03 | Saturday | 1,374 | 1,345 | 0.09 | True | True |
| 2012-04-28 | Saturday | 1,315 | 1,286 | 0.09 | True | True |
| 2012-09-08 | Saturday | 1,355 | 1,326 | 0.11 | True | True |
| 2012-11-13 | Tuesday | 1,491 | 1,455 | 0.31 | False | True |
| 2013-05-11 | Saturday | 1,249 | 1,219 | 0.09 | True | True |
| 2013-11-03 | Sunday | 1,279 | 1,241 | 0.19 | True | True |
| 2014-03-22 | Saturday | 1,342 | 1,313 | 0.1 | True | True |
| 2014-10-23 | Thursday | 1,456 | 1,416 | 0.16 | False | True |
| 2015-02-28 | Saturday | 1,459 | 1,414 | 1.09 | True | False |
| 2015-11-11 | Wednesday | 1,434 | 1,396 | 0.18 | False | True |
| 2016-10-30 | Sunday | 1,559 | 1,512 | 0.16 | True | True |
| 2017-07-10 | Monday | 1,568 | 1,516 | 0.26 | False | True |
| 2017-10-19 | Thursday | 1,583 | 1,534 | 0.19 | False | True |
| 2018-11-07 | Wednesday | 1,619 | 1,562 | 0.13 | False | True |
| 2019-10-27 | Sunday | 1,643 | 1,569 | 0.14 | True | True |
| 2020-02-01 | Saturday | 1,667 | 1,587 | 1 | True | False |
| 2020-11-14 | Saturday | 1,717 | 1,626 | 0.15 | True | True |
| 2021-11-04 | Thursday | 1,831 | 1,719 | 0.17 | False | True |
| 2022-10-24 | Monday | 1,999 | 1,848 | 0.21 | False | True |
| 2023-11-12 | Sunday | 2,094 | 1,910 | 0.22 | True | True |
| 2024-01-20 | Saturday | 2,114 | 1,926 | 0.65 | True | False |
| 2024-03-02 | Saturday | 2,129 | 1,933 | 0.11 | True | True |
| 2024-05-18 | Saturday | 2,155 | 1,956 | 0.14 | True | True |
| 2024-11-01 | Friday | 2,247 | 2,025 | 0.18 | False | True |
| 2025-02-01 | Saturday | 2,290 | 2,065 | 1.08 | True | False |
| 2025-10-21 | Tuesday | 2,460 | 2,180 | 0.2 | False | True |
| 2026-02-01 | Sunday | 2,541 | 2,230 | 0.94 | True | False |

On these dates no company traded, so they are not trading days. 14 source rows, all of funds or other instruments, were left out of the panel:

| date | weekday | instruments | companies | turnover / usual day | weekend | short_session |
|---|---|---|---|---|---|---|
| 2012-11-11 | Sunday | 14 | 0 | 0.14 | True | True |

## Corporate actions

| type | adjusted | not_adjusted | unclear |
|---|---|---|---|
| agm | 0 | 9,959 | 0 |
| bonus | 506 | 0 | 12 |
| buyback | 0 | 351 | 0 |
| demerger | 143 | 21 | 0 |
| dividend | 18,678 | 0 | 421 |
| merger | 0 | 2 | 0 |
| other | 0 | 111 | 0 |
| rights | 0 | 325 | 0 |
| split | 570 | 0 | 2 |

How the stock was found:

| matched_by | actions |
|---|---|
| conflict | 2 |
| isin | 28,731 |
| isin_outside_history | 286 |
| symbol | 1,455 |
| unmatched | 627 |

Actions with no stock in the price files:

| type | unmatched |
|---|---|
| agm | 226 |
| dividend | 390 |
| other | 6 |
| rights | 5 |

Splits, bonuses and demergers that stay unclear:

| symbol | ex_date | type | expected_together | factor_change | raw_subject |
|---|---|---|---|---|---|
| COROMANDEL | 2012-07-13 | bonus |  | 0.988673 | Annual General Meeting/Dividend Rs.3/- Per Share/Scheme Of Arrangement - Bonus Debentures 1:1 (Purpose Revised) |
| ZEEL | 2014-03-03 | bonus |  | 1 | Bonus Preference Shares 21:1 |
| BLUEDART | 2014-11-17 | bonus |  | 1 | Scheme Of Arrangement - Issue Of Bonus Debentures |
| NTPC | 2015-03-20 | bonus |  | 1 | Scheme Of Arrangement - Bonus Debentures 1:1 |
| BRITANNIA | 2019-08-22 | bonus |  | 1 | Scheme Of Arangement- Bonus - 1 Debenture For 1 Equity Share Held |
| BRITANNIA | 2021-05-25 | bonus |  | 0.996301 | Scheme Of Arangement- Bonus - 1 Debenture For 1 Equity Share Held |
| RADIOCITY | 2023-01-13 | bonus |  | 1 | Scheme Of Arrangement - Bonus Ncrps 1:10 |
| TVSHLTD | 2023-03-24 | bonus |  | 1 | Bonus Ncrps 1:116 |
| TVSMOTOR | 2025-08-25 | bonus |  | 1 | Scheme Of Arrangement - Bonus Ncrps 4:1 |
| LICMFGOLD | 2026-03-06 | split | 0.01 |  | Derived from an unexplained price step; no exchange action was published: 14,401.80 on 2026-03-05 to 143.20 on 2026-03-06 |
| PSUBANK | 2026-07-10 | split | 0.1 |  | Derived from an unexplained price step; no exchange action was published: 822.75 on 2026-07-09 to 85.31 on 2026-07-10 |
| SIYSIL | 2026-08-21 | bonus |  | 1 | Scheme Of Arrangement - Bonus Ncrps 3:1 |
| SIYSIL | 2026-08-21 | bonus |  | 1 | Scheme Of Arrangement - Bonus Ncrps 4:1 |
| TVSHLTD | 2026-09-08 | bonus |  | 1 | Scheme Of Arrangement - Bonus Ncrps 46:1 |

Adjusted actions of companies that still leave a large step. 1 means no step is left:

| symbol | effective_date | type | factor_change | step_left |
|---|---|---|---|---|
| FEL | 2013-06-21 | demerger | 0.670748 | 1.342 |
| GULFPETRO | 2013-07-09 | bonus | 0.452381 | 1.816 |
| LAKSHVILAS | 2014-07-25 | dividend | 0.991047 | 0.755 |
| ADANIENT | 2015-06-03 | demerger | 0.172292 | 5.224 |
| PKTEA | 2015-10-06 | dividend | 0.994294 | 2.41 |

## Price breaks

A tiny price is a last close of Rs 0.5 or less.

| year | companies, tiny price | companies, other | not companies | all |
|---|---|---|---|---|
| 2012 | 1 | 6 | 0 | 7 |
| 2013 | 136 | 4 | 0 | 140 |
| 2014 | 128 | 3 | 0 | 131 |
| 2015 | 296 | 2 | 0 | 298 |
| 2016 | 315 | 2 | 1 | 318 |
| 2017 | 192 | 0 | 0 | 192 |
| 2018 | 162 | 1 | 0 | 163 |
| 2019 | 500 | 2 | 0 | 502 |
| 2020 | 228 | 2 | 4 | 234 |
| 2021 | 15 | 8 | 3 | 26 |
| 2022 | 1 | 3 | 10 | 14 |
| 2023 | 1 | 2 | 28 | 31 |
| 2024 | 0 | 10 | 16 | 26 |
| 2025 | 0 | 3 | 16 | 19 |
| 2026 | 0 | 17 | 27 | 44 |

The 20 largest company breaks:

| date | symbol | last_traded_date | open | open / last adjusted close | action that day |
|---|---|---|---|---|---|
| 2024-02-06 | KAUSHALYA | 2024-01-11 | 965.5 | 98.02 |  |
| 2023-09-26 | WINSOME | 2020-07-20 | 9 | 60 |  |
| 2026-04-20 | ARIHANT | 2022-02-03 | 970 | 24.464 |  |
| 2021-03-31 | LCCINFOTEC | 2018-07-02 | 5.7 | 22.8 |  |
| 2019-12-02 | NOESISIND | 2019-02-04 | 0.95 | 19 |  |
| 2022-12-23 | PARASPETRO | 2017-07-24 | 1.5 | 15 |  |
| 2021-11-01 | KRITI | 2015-01-29 | 118.75 | 14.571 |  |
| 2026-08-17 | LANCER | 2023-04-28 | 10.91 | 0.073 |  |
| 2012-06-08 | ARVINDREM | 2012-05-11 | 26.5 | 10.642 |  |
| 2012-06-27 | RMMIL | 2012-06-13 | 2.1 | 10.5 |  |
| 2024-09-10 | SHEKHAWATI | 2024-08-27 | 86.43 | 9.799 |  |
| 2018-08-29 | SIGIND | 2018-08-10 | 66 | 9.146 |  |
| 2024-09-03 | CCCL | 2023-05-24 | 10.9 | 7.267 |  |
| 2014-01-14 | COROENGG | 2014-01-10 | 53.7 | 0.16 | rights |
| 2025-12-18 | VIVIMEDLAB | 2023-07-31 | 28 | 5.657 |  |
| 2026-04-20 | BATLIBOI | 2012-06-20 | 85 | 5.414 |  |
| 2020-02-19 | ALOKINDS | 2020-01-30 | 17.7 | 5.364 |  |
| 2015-06-03 | ADANIENT | 2015-06-02 | 573.3 | 5.224 | demerger |
| 2016-11-15 | KINGFA | 2015-01-29 | 1,103.9 | 4.072 |  |
| 2026-08-18 | LAKSHMIMIL | 2015-01-29 | 8,505 | 3.609 |  |

## Top-500 list

Rows on days without a valid list: 0. The list also holds funds and DVRs, so it has fewer than 500 companies.

## Delivery

Missing values stay empty.

| series | trades | missing |
|---|---|---|
| BE | 541,723 | 541,723 |
| BZ | 68,494 | 68,494 |
| EQ | 6,009,964 | 1 |

## Last trade

How each company's history ends. 'stopped' means at least 60 silent trading days up to the end of the data. A stop is a mass stop if at least 10 companies share the last trade date. These labels use the future and must never be a feature.

| stop_label | mass_stop | companies |
|---|---|---|
| came_back_later | False | 55 |
| stop_unconfirmed | False | 40 |
| stopped | False | 476 |
| stopped | True | 18 |
| trading | False | 2,593 |

Dates on which several companies had their last trade, leaving out those that may still trade:

| last_traded_date | companies | symbols |
|---|---|---|
| 2015-01-29 | 19 | AMLSTEEL, APLAB, COROENGG, DALMIAREF, INFODRIVE, JEYPORE, KARURKCP, KSE, MARG, NEHAINT, NEOCORP, NOL, OSWALMIN, PANASONIC, PANCHSHEEL, PRITHVISOF, RANKLIN, SAVERA, SOUISPAT |
| 2016-06-13 | 6 | ARVINDREM, CMAHENDRA, COREEDUTEC, INNOIND, PLETHICO, TECPRO |
| 2013-09-16 | 5 | ASHCONIUL, CREWBOS, DHANUS, KOUTONS, TAKSHEEL |
| 2013-12-09 | 5 | AMAR, AQUA, EDSERV, GEODESIC, KLGSYSTEL |
| 2015-01-23 | 5 | BODHTREE, JUMBO, KANDAGIRI, MANJEERA, SRICHAMUND |
| 2020-03-09 | 5 | ICSA, LEEL, MVL, SITASHREE, XLENERGY |
| 2021-08-30 | 5 | ALCHEM, ARCOTECH, CHROMATIC, EUROMULTI, SHIRPUR-G |
| 2015-01-28 | 4 | ALPINEHOU, KLRF, SUPER, VTXIND |

Dates before a gap of more than 20 trading days:

| last_traded_date | companies that came back |
|---|---|
| 2015-01-29 | 21 |
| 2013-04-05 | 13 |
| 2017-08-07 | 10 |
| 2023-10-25 | 10 |
| 2020-03-11 | 9 |
| 2017-09-04 | 8 |
| 2017-10-03 | 6 |
| 2018-01-01 | 6 |

## Weekly trading and long gaps

A weekly trader here has at least 8 gaps of 5 to 9 calendar days in the year. This is a data finding. It is not the study's weekly rule.

| year | company stocks | weekly traders | long gaps ended |
|---|---|---|---|
| 2012 | 1,557 | 55 | 26 |
| 2013 | 1,562 | 214 | 247 |
| 2014 | 1,554 | 112 | 87 |
| 2015 | 1,604 | 86 | 72 |
| 2016 | 1,624 | 74 | 44 |
| 2017 | 1,676 | 57 | 70 |
| 2018 | 1,679 | 51 | 85 |
| 2019 | 1,719 | 62 | 58 |
| 2020 | 1,748 | 62 | 23 |
| 2021 | 1,873 | 60 | 33 |
| 2022 | 1,939 | 70 | 12 |
| 2023 | 2,031 | 60 | 15 |
| 2024 | 2,135 | 60 | 11 |
| 2025 | 2,291 | 50 | 8 |
| 2026 | 2,647 | 25 | 26 |

## Time and memory

The build used about 2.7 GB of memory at most. It works through one year at a time.
