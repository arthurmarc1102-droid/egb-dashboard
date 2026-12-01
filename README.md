# EGB Dashboard

Dashboard of euro-area government bond (EGB) markets, built on public daily data. Live page: https://arthurmarc1102-droid.github.io/egb-dashboard/

Author: Arthur Marc. Plain HTML, CSS and JavaScript (D3 for charts). The page reads static JSON files from `data/`; nothing is fetched from a data provider by the browser.

## What it shows

17 screens in 5 spaces.

- **Brief**: a daily note written by the page from the data, the largest moves, the most stretched levels, next events.
- **Markets**: yields and spreads to Germany (Monitor, Curves), policy rates, short rates (ECB decisions priced by Eurex futures, a swap curve against the euro short-term rate computed from futures, swap spreads, bills against swaps), German inflation-linked bonds (real yields, breakevens), the two euro area curves of the ECB, and benchmark yields of Finland, the United States, the United Kingdom and Japan.
- **Relative value**: every spread, slope, butterfly and box with z-scores and percentiles; a builder for any weighted structure; regressions, betas and correlations; PCA, carry and roll-down, rich / cheap against a fitted curve; z-score backtests with costs and no look-ahead.
- **Futures & supply**: ten Eurex bond futures (settlement, deliverable baskets, basis, implied repo and cheapest to deliver for the German contracts, futures-implied yields, calendar roll), options on bond futures (implied volatility, smile, risk reversal), auctions, Eurosystem holdings by country.
- **News & sources**: official headlines, calendar, and for every number its source, method and limits.

Every table and chart exports to CSV. The page gives no recommendation.

## Status

- Data refreshed each weekday by GitHub Actions (`.github/workflows/update.yml`, about 19:17 UTC and 06:23 UTC). Yield history since January 2015; Eurex history since 30 September 2026 (Eurex serves about 44 trading days, the script archives them).
- Daily yields: Germany (Bundesbank par curve), France (TEC indices), Spain (Banco de Espana), Belgium (National Bank of Belgium), Portugal (Banco de Portugal), Netherlands at 5 and 10 years (Riksbank). Italy and Austria: monthly averages only (Eurostat); the only daily Italian series are the yields implied by the BTP futures.
- Yields are official daily fixings, mostly taken around midday, not closing prices. Spreads to Germany use the Bundesbank par curve and read about 5 bp tighter than press spreads built on the benchmark Bund.
- French TEC indices (Euronext Paris) and Eurex data are shown with the written authorisation of their publishers.
- Swaps are computed from Eurex futures, not quoted; implied volatilities are computed from Eurex settlement prices. Euribor fixings are not shown (licence).
- Portuguese, Dutch, Finnish, US, UK and Japanese yields originate from LSEG and are redistributed by central banks (Banco de Portugal, Sveriges Riksbank).
- German, Spanish and Italian auction results and the event calendar are refreshed automatically. French results are not: the AFT site refuses scripted access.

## Checks

Before each publication the data and the page are checked. If a core check fails, nothing is published; an optional section (options, inflation, short rates, bills, Eurosystem holdings, other markets, euro area curves) whose check fails is withdrawn alone.

- `pipeline/verify.py` and `pipeline/verify_*.py`: ranges, freshness, and a second, independent calculation of the computed figures (bond yields, basis and cheapest to deliver, futures-implied yields, implied volatilities, swap curve, euro area curves, bill spreads, sums of the Eurosystem files).
- `pipeline/page_check.mjs`: every screen opened in a headless browser, desktop and phone; the figures on screen are compared with the data files.
- `tests/`: the brief and the lab figures (backtests, PCA, fitted curve, carry) are recomputed by independent Python code (`pipeline/check_home.py`, `pipeline/check_lab.py`) and compared with the page.
- Result of the last run: `data/raw/verify.txt`. Comparisons with outside sources (press closes, Bank of England, Ministry of Finance Japan, ECB published rates): `docs/04_recoupements.md`.

## Layout

- `index.html`, `data/`: the page and its data (served by GitHub Pages). `data/raw/`: archives (Eurex settlements, baskets, option prices, Riksbank yields, ECB files) and the logs of the last run.
- `pipeline/update.py`: downloads, checks and builds the data files; one module per optional section (`options.py`, `inflation.py`, `stir.py`, `bills.py`, `eurosystem.py`, `world.py`, `eacurve.py`), `auctions.py`, and `sources.py` for the source list and known limits. `pipeline/probe.py`: download tests run on GitHub before a source is used.
- `src/`: page sources (`index.html`, `style.css`, `app.js`, and one file per group of screens). `python3 build.py` assembles them into `index.html`.
- `preview.png`: picture shown when the link is shared.
- `docs/`: source audit, architecture, plan, journal and outside comparisons (in French).
