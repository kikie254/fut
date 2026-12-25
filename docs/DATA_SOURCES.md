# Data source strategy

Provider choice must be driven by league coverage, historical depth, timestamp quality, xG/lineup/odds availability, rate limits, cost, uptime and data licensing—not marketing claims.

## Recommended staged approach

### Prototype / low-cost
- **football-data.org** — fixtures, results, tables and basic competition data. Useful for a simple first integration; free tier is limited and does not replace deep xG, injuries or odds.
- **StatsBomb Open Data** — valuable event-level research data for selected competitions and seasons. Use it for model research and xG experiments, not as a universal live feed. Respect attribution and dataset terms.
- **ClubElo** — team-strength ratings can be a useful independent feature where access and terms permit.
- **football-data.co.uk** — historical results, selected match stats and odds can support research. Verify its current terms before automated ingestion, model training or commercial use.

### Production candidate
- **Sportmonks Football API** — strong candidate when xG, lineups, statistics, odds and broad league coverage are required in one normalized feed. Validate exact competition/season coverage, add-on pricing, retention rights and API quotas before committing.
- **API-Football** — alternative to benchmark for fixtures, lineups, statistics, injuries and odds. Confirm exact league coverage and plan limits.
- **The Odds API** — odds-focused supplement; not a substitute for match-performance data. Confirm historical odds availability and market coverage for the required plan.

## Selection rule
Do not integrate multiple paid feeds at once. Run a short proof of coverage for the target leagues (EPL, La Liga, Bundesliga, Serie A, Ligue 1, UCL and selected African leagues), compare fixture ID mapping, historical seasons, xG, confirmed lineups, injury data, odds snapshots, rate limits and legal rights. Choose one primary provider and one fallback only after evidence.

## Data licensing
Publicly accessible does not mean unrestricted. Store provider name, licence/terms URL, permitted use, retention policy and attribution in source metadata. Do not redistribute raw provider payloads unless explicitly permitted.
