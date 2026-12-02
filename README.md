# EGB Dashboard

Dashboard of euro-area government bond (EGB) markets, built on public daily data. Live page: https://arthurmarc1102-droid.github.io/egb-dashboard/

Author: Arthur Marc. Plain HTML, CSS and JavaScript (D3 for charts, served from `vendor/`). The page reads static JSON files from `data/`; nothing is fetched from a data provider by the browser.

## What it shows

18 screens in 5 spaces.

- **Brief**: a daily note written by the page from the data, the largest moves, the most stretched levels, next events.
- **Markets**: yields and spreads to Germany (Monitor, Curves), policy rates, short rates (ECB decisions priced by Eurex futures, a swap curve against the euro short-term rate computed from futures, swap spreads, bills against swaps), German inflation-linked bonds (real yields, breakevens), the two euro area curves of the ECB, and benchmark yields at the close for France, Finland, the United States, the United Kingdom and Japan.
- **Relative value**: every spread, slope, butterfly and box with z-scores and percentiles; German bonds one by one against the Bundesbank curve (rich / cheap by ISIN, spread between two bonds); a builder for any weighted structure; regressions, betas and correlations; PCA, carry and roll-down, rich / cheap against a fitted curve; z-score backtests with costs, traded at the next fixing, with a walk-forward test.
- **Futures & supply**: ten Eurex bond futures (settlement, deliverable baskets, basis, implied repo and cheapest to deliver for the German contracts, futures-implied yields, calendar roll), options on bond futures (implied volatility, smile, risk reversal), auctions, Eurosystem holdings by country.
- **News & sources**: official headlines, calendar, and for every number its source, method and limits.

Every table and chart exports to CSV. The page gives no recommendation.

## Status

- Data refreshed each weekday by GitHub Actions (`.github/workflows/update.yml`, about 19:17 UTC and 06:23 UTC). Yield history since January 2015; Eurex history since 30 September 2026 (Eurex serves about 44 trading days, the script archives them).
- Daily yields: Germany (Bundesbank par curve, recomputed to four decimals from the curve parameters the Bundesbank publishes and checked against its two-decimal figures), France (TEC indices), Spain (Banco de Espana), Belgium (National Bank of Belgium), Portugal (Banco de Portugal), Netherlands at 5 and 10 years (Riksbank), Italy at 3, 5, 10 and 30 years (benchmark BTPs of Banca d'Italia, table BMK0200, published once a month with the values to the end of the month before; the latest Italian days come from the BTP futures). Austria: monthly averages only (Eurostat).
- Yields are daily reference values set by their publishers, not all at the same time of day: midday for Germany and France, during the day for Italy, an average of the day for Spain, the close for Portugal and the Netherlands. A spread uses the German yield that matches (Bundesbank curve, or the German close of the Riksbank), and the page says which. Spreads on the Bundesbank curve read about 5 bp tighter than press spreads built on the benchmark Bund; the French spread is also shown close to close on one source.
- French TEC indices (Euronext Paris) and Eurex bond futures data: the author reports holding the written authorisation of their publishers (20 Nov 2026). The Eurex files added later (options, short-rate futures) are marked as to be confirmed on the Sources screen.
- Swaps are computed from Eurex futures, not quoted; implied volatilities are computed from Eurex settlement prices. Euribor fixings are not shown (licence).
- Italian yields: Banca d'Italia statistics (its conditions for statistics: source cited, content unchanged), the bank's elaborations on MTS prices; shown on that basis, removed on request.
- Portuguese, Dutch, Finnish, US, UK and Japanese yields and the French yields at the close originate from LSEG and are redistributed by central banks (Banco de Portugal, Sveriges Riksbank): shown on that basis, removed on request.
- German, Spanish and Italian auction results and the event calendar are refreshed automatically. French results are not: the AFT site refuses scripted access.

## Checks

Before each publication the data and the page are checked. If a core check fails, nothing is published; an optional section (options, inflation, short rates, bills, Eurosystem holdings, benchmark yields at the close, euro area curves, German bonds) whose check fails is withdrawn alone. A country other than Germany and France whose source is late does not stop the run: its rows carry the date of their last value.

- `pipeline/verify.py` and `pipeline/verify_*.py`: ranges, freshness, and a second, independent calculation of the computed figures (German par yields from the curve parameters, bond yields, basis, net basis, implied repo and cheapest to deliver, futures-implied yields, implied volatilities, swap curve, euro area curves, bill spreads, sums of the Eurosystem files).
- `pipeline/page_check.mjs`: every screen opened in a headless browser, desktop and phone; the figures on screen are compared with the data files.
- `tests/`: the brief and the lab figures (backtests, PCA, fitted curve, carry) are recomputed by independent Python code (`pipeline/check_home.py`, `pipeline/check_lab.py`) and compared with the page.
- Result of the last run: `data/raw/verify.txt`. Comparisons with outside sources (press closes, Bank of England, Ministry of Finance Japan, ECB published rates): `docs/04_recoupements.md`.

## Layout

- `index.html`, `vendor/`, `data/`: the page, the chart library and the data (served by GitHub Pages). `data/raw/`: archives (Eurex settlements, baskets, option prices, Riksbank yields, ECB files) and the logs of the last run.
- `pipeline/update.py`: downloads, checks and builds the data files; one module per optional section (`options.py`, `inflation.py`, `stir.py`, `bills.py`, `eurosystem.py`, `world.py`, `eacurve.py`, `bonds.py`), `auctions.py`, and `sources.py` for the source list and known limits. `pipeline/probe.py`: download tests run on GitHub before a source is used.
- `src/`: page sources (`index.html`, `style.css`, `app.js`, and one file per group of screens). `python3 build.py` assembles them into `index.html`.
- `preview.png`: picture shown when the link is shared.
- `docs/`: source audit, architecture, plan, journal and outside comparisons (in French).
