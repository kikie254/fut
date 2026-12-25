# Data source strategy

Provider choice is driven by league coverage, historical depth, timestamp quality, xG/lineup/odds availability, rate limits, cost, uptime and data licensing—not marketing claims.

## Free-first source stack

### 1. OpenFootball / football.json — no-key fixtures and results
- Public-domain CC0-1.0 dataset.
- Useful for historical and current-season fixtures/results across several national leagues.
- Latest season datasets are refreshed daily by repository automation; upstream source data can still lag or be incomplete.
- Current 2026/27 files integrated into FUT: England Premier League and Championship, Germany Bundesliga, Spain La Liga, France Ligue 1, Italy Serie A, Netherlands Eredivisie and Portugal Primeira Liga.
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
- FUT supports competition discovery and scheduled fixtures through a server-side token.

Register: https://www.football-data.org/client/register
Coverage: https://www.football-data.org/coverage
Pricing: https://www.football-data.org/pricing

### 3. StatsBomb Open Data — event-level research
- Valuable event-level research data for selected competitions and seasons.
- Use it for xG experiments and model research, not as a universal live feed.
- Respect the dataset's attribution and usage terms.

Repository: https://github.com/statsbomb/open-data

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
