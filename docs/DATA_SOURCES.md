# Data source strategy

Provider choice is driven by league coverage, historical depth, timestamp quality, xG/lineup/odds availability, rate limits, cost, uptime and data licensing—not marketing claims.

## Free-first source stack

### 1. OpenFootball / football.json — no-key fixtures and results
- Public-domain CC0-1.0 dataset.
- Useful for historical and current-season fixtures/results across several national leagues.
- Latest season datasets are refreshed daily by repository automation; upstream source data can still lag or be incomplete.
- Current 2026/27 files integrated into FUT: England Premier League and Championship, Germany Bundesliga, Spain La Liga, France Ligue 1, Italy Serie A, Netherlands Eredivisie and Portugal Primeira Liga, plus Brazil Série A (calendar-year 2026 dataset).
- Provides dates and scores, not xG, injuries, confirmed lineups or odds.
- FUT stores date-only records as `match_date`; it never invents a kickoff time.
- A protected importer stores normalized fixtures/results and a hashed source snapshot in PostgreSQL.

Repository: https://github.com/openfootball/football.json
Dataset: https://github.com/openfootball/football.json/tree/master/2026-27
Licence: CC0-1.0.

### 2. football-data.org — registered free-tier supplement
- Free tier currently lists 12 competitions and 10 requests/minute.
- Provides fixtures, results and league tables; scores/schedules may be delayed.
- Coverage is limited to competitions returned by the user's free account, not all global football.
- FUT imports selected scheduled fixtures with verified UTC kickoff timestamps through a server-side token; the daily job stays within the free plan's 10 requests/minute limit.
- The production Vercel environment currently has no `FOOTBALL_DATA_API_TOKEN` configured, so this optional feed is not active until the user adds one.
- The application footer includes the provider's required attribution.

Register: https://www.football-data.org/client/register
Coverage: https://www.football-data.org/coverage
Pricing: https://www.football-data.org/pricing

### 3. StatsBomb Open Data — event-level research
- Valuable event-level research data for selected competitions and seasons.
- Use it for xG experiments and model research, not as a universal live feed.
- Respect the dataset's attribution and usage terms; it is not a substitute for a licensed current xG feed.
- Not currently ingested into production or used to train the deployed model.

Repository: https://github.com/hudl/open-data

### 4. Openplay — large historical event/xG snapshot (candidate)
- The published project README describes approximately 26,536 event-covered matches and 41.6 million events across major European leagues and selected international competitions, with shot-level xG.
- Its stated dataset licence is CC BY 4.0 with attribution to "openplay (Noah Bair)".
- The project also says the underlying event data was collected from public WhoScored pages showing an Opta feed and is not affiliated with or endorsed by the underlying rights holders. The dataset author's CC BY grant does not by itself settle every third-party rights question.
- This is a static historical snapshot, not a current fixture/lineup/odds feed. It is not yet imported or used for production training. Before commercial use, verify the actual release assets, provenance, redistribution conditions and third-party rights.
- If approved, use match-level team stats and shot-level xG as historical model features; do not ingest all 41.6 million event rows into the transactional Neon database.

Project: https://github.com/lmmaster/openplay
Licence statement: https://github.com/lmmaster/openplay/blob/main/LICENSE
Dataset README: https://github.com/lmmaster/openplay/blob/main/README.md

## Paid candidates (not enabled under the current free budget)

- Sportmonks Football API: candidate for broader normalized match stats, xG, lineups and odds. Verify exact competition/season coverage, add-on pricing, quotas and commercial data rights.
- API-Football: alternative for fixtures, lineups, statistics and injuries; verify plan coverage.
- The Odds API: odds-focused supplement, not a substitute for match-performance data.

## Selection and data-quality rules

- Keep providers modular; normalize IDs and retain original provider IDs.
- A provider's "global" marketing claim is not proof of complete coverage.
- Verify competition coverage before showing a competition as supported.
- Keep source timestamps, payload hashes, provider identifiers and licence references.
- Unknown values remain null, never zero.
- Do not train on future information or infer a kickoff time from a date-only record.
- Do not redistribute raw provider payloads unless provider terms explicitly permit it.


### 5. Additional open-source research feeds

- **StatsBomb Open Data:** selected competitions/seasons with match, event, lineup
  and shot-level data, including shot xG. It is not a universal live feed and
  must be used with StatsBomb attribution and logo requirements when publishing
  derived research. It is currently kept outside production training pending
  review of usage rights. Source: https://github.com/hudl/open-data
- **Openplay:** promising historical event/xG snapshot, but its upstream data
  provenance and third-party rights require review before use in a commercial
  bookmaker-style product. It is not yet integrated. Source: https://github.com/lmmaster/openplay
- **OpenFootball historical seasons:** the CC0 football.json repository contains
  many historical league datasets beyond the nine current-season files currently
  whitelisted by FUT. Current importer support remains restricted to its explicit
  allowlist; do not assume every historical dataset is already imported.
  Source: https://github.com/openfootball/football.json
- **OpenLigaDB:** free community results/fixture API, strongest for German
  competitions. It is a candidate secondary results connector, not yet integrated
  or relied upon for current forecasts. Source: https://api.openligadb.de

No source above provides a complete, reliable, free, global live feed of fixtures,
xG, injuries, confirmed lineups and bookmaker odds. FUT must show provider coverage
and freshness per competition rather than imply worldwide completeness.


### 6. Excluded pending explicit data rights

- **Football-Data.co.uk:** valuable historical results, match statistics and bookmaker
  odds, including closing prices, but its published fair-use policy says the free
  files are for private/academic research and excludes commercial products and AI
  data-training projects. FUT will not ingest or train on these files for a deployed
  product without explicit permission or a suitable commercial licence.
  Policy: https://www.football-data.co.uk/contact.php
