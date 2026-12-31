# Phase 2 data quality report

Made by `uv run exitrisk panel`. Do not edit by hand. Source: `tejhq/indian-markets` at `627518cf9afbce750ebb25e9c4ef8e222f369585`.

These are counts about the data. No jump, locked day, crash, trapped case, exit gap or rate was calculated.

## Problems found, worst first

### 1. Silence is not failure, and the data does not say which it is

**Found.** 563 companies made their last trade more than 60 trading days before the end. The reason is not in the data. Only 2 merger actions exist, so a bank that merged into another looks the same as a company that collapsed.

**What it could do.** The stopped-trading rule would count good mergers as bad endings. Rates could be too high.

### 2. Many companies vanish on the same day

**Found.** On 2015-01-29, 19 companies had their last trade and 21 more began a long gap. So many on one day points to a change in the market or in the source, not to separate failures. The cause is not proven.

**What it could do.** They could be counted as holders who could not sell. Rates could be too high.

### 3. Small companies have many missing days from April 2013 to early 2014

**Found.** Companies have 40,693 added no-trade rows in 2013, against 12,817 in 2012 and 17,596 in 2014. The data does not say if these stocks did not trade or if the source left rows out.

**What it could do.** Days that look impossible to sell on may only be missing. Trapped cases in this period could be too high.

### 4. The price break rule mostly fires on tiny prices

**Found.** 1,974 of 2,031 company breaks follow a close of Rs 0.5 or less, in 34 stocks. One price step of 5 paise is half of a price of 10 paise. These are real trades, not errors.

**What it could do.** The rule would leave out jumps in the cheapest shares, which may be the riskiest. The main rates could be too low. The version with these jumps put back shows how much.

### 5. Some prices really are not adjusted

**Found.** The other 57 company breaks include share consolidations and rights issues with no adjustment. All 320 rights issues are unadjusted.

**What it could do.** A consolidation would look like a huge jump and a rights issue like a crash. The rules leave these windows out. Smaller errors, under 1.5 times, are not caught.

### 6. Some companies are cut in two

**Found.** 15 companies changed symbol and ISIN at the same time. The approved rule does not link them.

**What it could do.** The first half looks like a stock that stopped trading. Rates could be a little too high.

### 7. Series BZ is missing before July 2014

**Found.** BZ holds companies that break exchange rules. The files have no BZ rows for 2012 and 2013.

**What it could do.** A stock moved to BZ looks silent in the early years although it may have traded.

### 8. Delivery data is missing for whole series, not at random

**Found.** 610,218 trades have no delivery value, and 610,217 of them are in series BE or BZ.

**What it could do.** 'Missing' gives away that a stock is restricted. A model must not treat it as noise.

### 9. Some sessions are not normal days

**Found.** In 1 session(s) no company traded at all. Others were short or on a weekend. They stay in the calendar.

**What it could do.** Each one uses up a day of a 60-day window. A session without companies adds a no-trade row for every company.

## Size by year

| year | trading days | rows | real trades | added no-trade rows | stocks | company stocks | company trades | company added rows | rows without a valid top-500 list | days with an unknown price limit |
|---|---|---|---|---|---|---|---|---|---|---|
| 2012 | 252 | 392,352 | 379,065 | 13,287 | 1,601 | 1,562 | 370,384 | 12,817 | 0 | 55 |
| 2013 | 250 | 393,240 | 352,115 | 41,125 | 1,603 | 1,563 | 343,064 | 40,693 | 0 | 70 |
| 2014 | 244 | 384,547 | 366,370 | 18,177 | 1,601 | 1,556 | 356,580 | 17,596 | 0 | 66 |
| 2015 | 248 | 388,616 | 369,708 | 18,908 | 1,662 | 1,604 | 358,665 | 17,844 | 0 | 86 |
| 2016 | 247 | 399,679 | 383,076 | 16,603 | 1,689 | 1,625 | 370,498 | 14,527 | 0 | 81 |
| 2017 | 248 | 413,218 | 396,376 | 16,842 | 1,742 | 1,677 | 382,950 | 14,779 | 0 | 99 |
| 2018 | 246 | 420,648 | 406,387 | 14,261 | 1,755 | 1,683 | 391,162 | 13,185 | 0 | 78 |
| 2019 | 245 | 423,735 | 408,521 | 15,214 | 1,805 | 1,721 | 391,044 | 14,192 | 0 | 65 |
| 2020 | 252 | 444,415 | 428,336 | 16,079 | 1,863 | 1,751 | 407,243 | 15,515 | 0 | 56 |
| 2021 | 248 | 459,300 | 445,386 | 13,914 | 2,019 | 1,874 | 419,748 | 13,712 | 0 | 101 |
| 2022 | 248 | 494,930 | 481,855 | 13,075 | 2,121 | 1,940 | 448,040 | 13,001 | 0 | 144 |
| 2023 | 246 | 519,239 | 505,879 | 13,360 | 2,256 | 2,032 | 463,921 | 12,804 | 0 | 136 |
| 2024 | 249 | 561,207 | 547,291 | 13,916 | 2,420 | 2,136 | 494,868 | 13,783 | 0 | 201 |
| 2025 | 249 | 606,819 | 594,690 | 12,129 | 2,653 | 2,292 | 529,401 | 11,951 | 0 | 177 |
| 2026 | 205 | 561,493 | 555,140 | 6,353 | 3,044 | 2,648 | 487,470 | 6,181 | 0 | 120 |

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

4,891 pairs of symbol and ISIN became 3,819 stocks. 432 stocks had more than one symbol and 526 had more than one ISIN.

These pairs look related but do not meet the rule. They were **not** linked:

| reason | pairs |
|---|---|
| same symbol and company code, gap too long | 6 |
| same symbol, different company code | 8 |
| symbol and ISIN changed together | 51 |

| reason | old_symbol | old_isin | old_last | new_symbol | new_isin | new_first | gap_calendar_days |
|---|---|---|---|---|---|---|---|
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
| symbol and ISIN changed together | NANDAN | INE875G01022 | 2012-03-06 | NANDANEXIM | INE875G01030 | 2012-03-23 | 17 |
| symbol and ISIN changed together | PROVOGUE | INE968G01025 | 2012-03-06 | PROVOGE | INE968G01033 | 2012-03-26 | 20 |
| symbol and ISIN changed together | ARL | INE211C01029 | 2012-05-11 | ARVINDREM | INE211C01037 | 2012-06-08 | 28 |
| symbol and ISIN changed together | CINEMAX | INE704H01014 | 2012-05-16 | CINEPRO | INE704H01022 | 2012-06-13 | 28 |
| symbol and ISIN changed together | RESURGERE | INE774I01023 | 2012-06-13 | RMMIL | INE774I01031 | 2012-06-27 | 14 |
| symbol and ISIN changed together | FUTUREVENT | INE220J01017 | 2013-06-20 | FVIL | INE220J01025 | 2013-07-04 | 14 |
| symbol and ISIN changed together | CASTROL | INE172A01019 | 2014-02-26 | CASTROLIND | INE172A01027 | 2014-03-14 | 16 |
| symbol and ISIN changed together | GULFOILCOR | INE077F01027 | 2014-06-03 | GULFCORP | INE077F01035 | 2014-06-26 | 23 |
| symbol and ISIN changed together | PALREDTECH | INE218G01025 | 2016-04-25 | PALREDTEC | INE218G01033 | 2016-05-09 | 14 |
| symbol and ISIN changed together | IGOLD | INF109K01FV4 | 2016-06-09 | INV20 | INF109KB1WY5 | 2016-06-28 | 19 |
| symbol and ISIN changed together | BHARATIWIN | INF109KB15Y7 | 2018-04-18 | ICICI500 | INF109KC1CZ3 | 2018-05-16 | 28 |
| symbol and ISIN changed together | ESL | INE481K01013 | 2018-06-11 | ELECTROSL | INE481K01021 | 2018-06-19 | 8 |
| symbol and ISIN changed together | SIGNET | INE529F01027 | 2018-08-10 | SIGIND | INE529F01035 | 2018-08-29 | 19 |
| symbol and ISIN changed together | MONNETISPA | INE743C01013 | 2018-08-28 | AIONJSW | INE743C01021 | 2018-09-14 | 17 |
| symbol and ISIN changed together | OCLINDIA | INE00R701017 | 2019-01-04 | DALBHARAT | INE00R701025 | 2019-01-22 | 18 |
| symbol and ISIN changed together | IPRU5008 | INF109KC1E27 | 2019-07-18 | ICICIBANKP | INF109KC1E35 | 2019-08-14 | 27 |
| symbol and ISIN changed together | NETFNV20 | INF204KA17D8 | 2019-12-19 | BANKBEES | INF204KB15I9 | 2019-12-20 | 1 |
| symbol and ISIN changed together | NETFNV20 | INF204KA17D8 | 2019-12-19 | GOLDBEES | INF204KB17I5 | 2019-12-20 | 1 |
| symbol and ISIN changed together | NETFNV20 | INF204KA17D8 | 2019-12-19 | HNGSNGBEES | INF204KB19I1 | 2019-12-20 | 1 |
| symbol and ISIN changed together | NETFNV20 | INF204KA17D8 | 2019-12-19 | NIFTYBEES | INF204KB14I2 | 2019-12-20 | 1 |
| symbol and ISIN changed together | NETFNV20 | INF204KA17D8 | 2019-12-19 | PSUBNKBEES | INF204KB16I7 | 2019-12-20 | 1 |
| symbol and ISIN changed together | ALOKTEXT | INE270A01011 | 2020-01-30 | ALOKINDS | INE270A01029 | 2020-02-19 | 20 |
| symbol and ISIN changed together | SUBEX | INE754A01014 | 2020-10-21 | SUBEXLTD | INE754A01055 | 2020-11-05 | 15 |
| symbol and ISIN changed together | ICICI500 | INF109KC1CZ3 | 2021-10-28 | ICICICONSU | INF109KC1V42 | 2021-11-02 | 5 |
| symbol and ISIN changed together | MOLOWVOL | INF247L01BA3 | 2022-08-11 | MOQUALITY | INF247L01BH8 | 2022-08-26 | 15 |
| symbol and ISIN changed together | MOMOMENTUM | INF247L01AX7 | 2022-08-11 | MOQUALITY | INF247L01BH8 | 2022-08-26 | 15 |
| symbol and ISIN changed together | MOLOWVOL | INF247L01BA3 | 2022-08-11 | MOVALUE | INF247L01BE5 | 2022-08-26 | 15 |
| symbol and ISIN changed together | MOMOMENTUM | INF247L01AX7 | 2022-08-11 | MOVALUE | INF247L01BE5 | 2022-08-26 | 15 |
| symbol and ISIN changed together | HDFCNIFBAN | INF179KC1AN8 | 2024-02-01 | HDFCPSUBK | INF179KC1HW4 | 2024-02-07 | 6 |
| symbol and ISIN changed together | HDFCNIFIT | INF179KC1DX1 | 2024-02-01 | HDFCPSUBK | INF179KC1HW4 | 2024-02-07 | 6 |
| symbol and ISIN changed together | HDFCPVTBAN | INF179KC1DW3 | 2024-02-01 | HDFCPSUBK | INF179KC1HW4 | 2024-02-07 | 6 |
| symbol and ISIN changed together | HDFCSENSEX | INF179KC1973 | 2024-02-01 | HDFCPSUBK | INF179KC1HW4 | 2024-02-07 | 6 |
| symbol and ISIN changed together | GOLDETFADD | INF740KA1SW3 | 2025-12-12 | MIDCAPADD | INF740KA1WW5 | 2025-12-18 | 6 |
| symbol and ISIN changed together | BANKETFADD | INF740KA1RX3 | 2025-12-12 | MIDCAPADD | INF740KA1WW5 | 2025-12-18 | 6 |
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
| company | 3,198 | 6,215,038 | yes |
| dvr | 4 | 11,935 | no |
| fund | 385 | 391,615 | no |
| rights_entitlement | 232 | 1,607 | no |

## Calendar

3,677 sessions from 2012-01-02 to 2026-10-30. These are unusual. None was removed.

| date | weekday | instruments | companies | turnover / usual day | weekend | short_session |
|---|---|---|---|---|---|---|
| 2012-01-07 | Saturday | 1,345 | 1,317 | 0.11 | True | True |
| 2012-03-03 | Saturday | 1,374 | 1,345 | 0.09 | True | True |
| 2012-04-28 | Saturday | 1,315 | 1,286 | 0.09 | True | True |
| 2012-09-08 | Saturday | 1,355 | 1,326 | 0.11 | True | True |
| 2012-11-11 | Sunday | 14 | 0 | 0.14 | True | True |
| 2012-11-13 | Tuesday | 1,491 | 1,455 | 0.31 | False | True |
| 2013-05-11 | Saturday | 1,249 | 1,219 | 0.09 | True | True |
| 2013-11-03 | Sunday | 1,279 | 1,241 | 0.19 | True | True |
| 2014-03-22 | Saturday | 1,342 | 1,313 | 0.1 | True | True |
| 2014-10-23 | Thursday | 1,456 | 1,416 | 0.16 | False | True |
| 2015-02-28 | Saturday | 1,459 | 1,414 | 1.09 | True | False |
| 2015-11-11 | Wednesday | 1,434 | 1,396 | 0.18 | False | True |
| 2016-10-30 | Sunday | 1,559 | 1,512 | 0.16 | True | True |
| 2017-07-10 | Monday | 1,568 | 1,516 | 0.26 | False | True |
| 2017-10-19 | Thursday | 1,583 | 1,535 | 0.19 | False | True |
| 2018-11-07 | Wednesday | 1,619 | 1,562 | 0.13 | False | True |
| 2019-10-27 | Sunday | 1,643 | 1,570 | 0.14 | True | True |
| 2020-02-01 | Saturday | 1,667 | 1,588 | 1 | True | False |
| 2020-11-14 | Saturday | 1,717 | 1,627 | 0.15 | True | True |
| 2021-11-04 | Thursday | 1,831 | 1,720 | 0.17 | False | True |
| 2022-10-24 | Monday | 1,999 | 1,849 | 0.21 | False | True |
| 2023-11-12 | Sunday | 2,094 | 1,911 | 0.22 | True | True |
| 2024-01-20 | Saturday | 2,114 | 1,927 | 0.65 | True | False |
| 2024-03-02 | Saturday | 2,129 | 1,934 | 0.11 | True | True |
| 2024-05-18 | Saturday | 2,155 | 1,957 | 0.14 | True | True |
| 2024-11-01 | Friday | 2,247 | 2,026 | 0.18 | False | True |
| 2025-02-01 | Saturday | 2,290 | 2,066 | 1.08 | True | False |
| 2025-10-21 | Tuesday | 2,460 | 2,181 | 0.2 | False | True |
| 2026-02-01 | Sunday | 2,541 | 2,231 | 0.94 | True | False |

## Corporate actions

| type | adjusted | not_adjusted | unclear |
|---|---|---|---|
| agm | 0 | 9,959 | 0 |
| bonus | 506 | 0 | 12 |
| buyback | 0 | 351 | 0 |
| demerger | 143 | 21 | 0 |
| dividend | 18,676 | 1 | 422 |
| merger | 0 | 2 | 0 |
| other | 0 | 111 | 0 |
| rights | 0 | 325 | 0 |
| split | 570 | 0 | 2 |

How the stock was found:

| matched_by | actions |
|---|---|
| isin | 28,731 |
| isin_outside_history | 288 |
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

## Price breaks

A tiny price is a last close of Rs 0.5 or less.

| year | companies, tiny price | companies, other | not companies | all |
|---|---|---|---|---|
| 2012 | 0 | 2 | 0 | 2 |
| 2013 | 136 | 4 | 0 | 140 |
| 2014 | 128 | 2 | 0 | 130 |
| 2015 | 296 | 2 | 0 | 298 |
| 2016 | 315 | 1 | 1 | 317 |
| 2017 | 192 | 0 | 0 | 192 |
| 2018 | 162 | 0 | 0 | 162 |
| 2019 | 500 | 2 | 0 | 502 |
| 2020 | 228 | 1 | 4 | 233 |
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
| 2024-09-10 | SHEKHAWATI | 2024-08-27 | 86.43 | 9.799 |  |
| 2024-09-03 | CCCL | 2023-05-24 | 10.9 | 7.267 |  |
| 2014-01-14 | COROENGG | 2014-01-10 | 53.7 | 0.16 | rights |
| 2025-12-18 | VIVIMEDLAB | 2023-07-31 | 28 | 5.657 |  |
| 2026-04-20 | BATLIBOI | 2012-06-20 | 85 | 5.414 |  |
| 2015-06-03 | ADANIENT | 2015-06-02 | 573.3 | 5.224 | demerger |
| 2016-11-15 | KINGFA | 2015-01-29 | 1,103.9 | 4.072 |  |
| 2026-08-18 | LAKSHMIMIL | 2015-01-29 | 8,505 | 3.609 |  |
| 2024-03-26 | TIL | 2024-03-21 | 157.15 | 0.282 | rights |
| 2024-05-27 | UEL | 2024-05-21 | 153.3 | 3.5 | demerger |
| 2026-02-18 | SADHNANIQ | 2026-02-17 | 1.66 | 0.296 | rights |
| 2021-07-22 | PVP | 2019-10-29 | 5.5 | 3.235 |  |

## Top-500 list

Rows on days without a valid list: 0. The list also holds funds and DVRs, so it has fewer than 500 companies.

## Delivery

Missing values stay empty.

| series | trades | missing |
|---|---|---|
| BE | 541,723 | 541,723 |
| BZ | 68,494 | 68,494 |
| EQ | 6,009,978 | 1 |

## Last trade

| silent trading days | companies |
|---|---|
| 0 (traded on the last day) | 2,594 |
| 1 to 5 | 35 |
| 6 to 60 | 6 |
| more than 60 | 563 |

Dates on which several companies had their last trade:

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
| 2012 | 1,562 | 55 | 26 |
| 2013 | 1,563 | 214 | 247 |
| 2014 | 1,556 | 112 | 87 |
| 2015 | 1,604 | 86 | 72 |
| 2016 | 1,625 | 74 | 44 |
| 2017 | 1,677 | 57 | 70 |
| 2018 | 1,683 | 51 | 85 |
| 2019 | 1,721 | 62 | 58 |
| 2020 | 1,751 | 62 | 23 |
| 2021 | 1,874 | 60 | 33 |
| 2022 | 1,940 | 70 | 12 |
| 2023 | 2,032 | 60 | 15 |
| 2024 | 2,136 | 60 | 11 |
| 2025 | 2,292 | 50 | 8 |
| 2026 | 2,648 | 25 | 26 |

## Time and memory

The build used about 2.4 GB of memory at most. It works through one year at a time.
