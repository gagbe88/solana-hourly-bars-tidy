# solana-hourly-bars-tidy

Entry for the make.fun contest **Free Solana Hourly Bars Sprint: 72h Net PnL (Top 10 Paid)**, slug
`u-tidy-panda-57-1115-free-solana-e325f39e`.

The bot keeps each symbol's close from every hourly bar it has seen and ranks the symbols by a
blended 6, 12 and 24 hour return divided by the volatility of that symbol's hourly returns, so a fast
mover that shakes about does not outrank a steadier one. It holds the three best symbols whose
blended momentum is positive, about 18 percent of equity each inside the 25 percent weight cap, and
it rebalances at most once every six bars and only when the set it wants differs from the set it
holds. A holding is sold when its momentum turns negative or when it is worth about 7 percent less
than it cost, and no holding is judged before it has been held three bars. A drawdown brake watches
equity against its own high: 10 percent under it, no new position opens and only exits go out, and
buying resumes once equity is back within 5 percent of that high. Sells go out on the bar the
decision is made and the matching buys on the next bar, because a sell's proceeds cannot fund a buy
in the same reply. Orders decided during the warm up are skipped and symbols without a bar are left
out of the ranking. On the kit's dev window the bot makes 27 trades over 5 symbols with a 2.9
percent maximum drawdown, which clears the guardrails of 8 trades and 25 percent drawdown, and it
loses 276 USDC against the 869 USDC that buy and hold loses on the same window. The vendor directory
holds the kit's shim unchanged.

[![make.fun contest](https://make.fun/badge/u-tidy-panda-57-1115-free-solana-e325f39e.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-free-solana-e325f39e)
[![contest rank](https://make.fun/badge/u-tidy-panda-57-1115-free-solana-e325f39e/gagbe88/solana-hourly-bars-tidy/rank.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-free-solana-e325f39e)
[![contest reward](https://make.fun/badge/u-tidy-panda-57-1115-free-solana-e325f39e/gagbe88/solana-hourly-bars-tidy/reward.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-free-solana-e325f39e)
