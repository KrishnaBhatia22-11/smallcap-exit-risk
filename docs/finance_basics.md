# Finance basics for this project

Short explanations for a beginner. The examples are made up.

## Price limits and circuits

Indian exchanges set a **price band** for most stocks: the price may move only so far from the previous
close in one day. Common bands are 2%, 5%, 10% and 20%. Stocks that also trade in futures and options
have no fixed band of this kind.

If a stock closed at Rs 100 and has a 5% band, today's price must stay between Rs 95 and Rs 105.

- **Upper circuit:** the price is stuck at Rs 105. Many people want to buy and almost nobody sells.
- **Lower circuit:** the price is stuck at Rs 95. Many people want to sell and almost nobody buys.

A lower circuit does not protect a holder. It can mean they **cannot get out**. If the stock hits the 5%
lower limit three days in a row, Rs 100 becomes 95.00, 90.25 and 85.74, perhaps without one chance to
sell.

There are also market-wide circuit breakers that pause all trading after a very large index move. This
project is about limits on single stocks.

## Splits

A company cuts each share into smaller ones. One share of Rs 1,000 becomes ten shares of Rs 100. You own
the same value, but the price chart drops by 90%. That is not a loss.

## Bonuses

A company gives free extra shares. In a **1:1 bonus** you get one new share for each one you hold. You have
twice as many shares, each worth about half. Again, that is not a loss.

**Adjusted prices** fix this. Old prices are multiplied by a factor so that they compare fairly with new
ones. For a 1:1 bonus the factor is 0.5.

## Rights issues and demergers

- **Rights issue:** holders may buy new shares below the market price. The price usually drops afterwards.
- **Demerger:** part of the company becomes a separate one. The old share gets cheaper, but holders also
  receive shares in the new company.

Both are harder to adjust for than a split.

## The ex-date

The first day on which a buyer no longer gets the dividend, bonus or other benefit. The price changes on
this day.

## Delivery percentage

Some people buy and sell on the same day. Others keep the shares, and those are **delivered**. If 1,000
shares trade and 400 are delivered, the delivery percentage is 40%. A low number means a lot of same-day
trading. It does not prove anything bad.

In the BE and BZ series every trade must be delivered, so this dataset gives no delivery figure for them.

## Liquidity

How easily you can sell without moving the price. A large stock may trade crores of rupees a day. A small one
may trade a few thousand. If you hold Rs 5 lakh of a stock that trades Rs 50,000 a day, you may need
many days to sell, even with no circuit.

## Survivorship bias

The mistake of studying only the ones that survived. If you test 100 stocks that still trade today, you miss
those that disappeared, and the results look too good. That is why this project keeps stocks that stopped
trading.

## Future information

Using something in a study that nobody knew at the time. If we said "exclude stocks that later stopped
trading", we would be using the future. This is also called look-ahead bias.

## Test yourself

**1. A stock closed at Rs 200 and has a 10% band. What are its limits today?**
Rs 180 and Rs 220.

**2. A stock is stuck at its lower circuit. Is it easy to sell?**
No. Sellers are waiting and there are almost no buyers.

**3. A stock drops from Rs 600 to Rs 300 on the day of a 1:1 bonus. Did holders lose half?**
No. They have twice as many shares, so the value is about the same.

**4. What is the adjustment factor for a split of one share into five?**
1/5, or 0.2. Old prices are multiplied by it.

**5. What is delivery percentage if 5,000 shares trade and 1,000 are delivered?**
20%.

**6. Why does this study use a median and not an average for the market return?**
One stock with a huge move would pull the average. The median is the middle one and hardly moves.

**7. You study only stocks that trade today. What is wrong?**
Survivorship bias. Failed stocks are missing, so the results look too good.

**8. A stock hits a 5% lower limit two days in a row. What is Rs 100 worth now?**
100 x 0.95 x 0.95 = Rs 90.25.

**9. Why must the study not check whether a stock is small on the jump day itself?**
The jump brings heavy trading, which can push the stock into the top 500. We check 30 days earlier.

**10. A stock has no trades for four days. Does that prove holders were trapped?**
No. Maybe nobody wanted to trade. Our rule also needs at least one lower-locked day.
