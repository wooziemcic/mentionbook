# MentionBook

MentionBook is a Streamlit application for exploring Kalshi World Cup 2026 announcer mention markets.

The core flow is:

`Tournament -> Match -> Mention -> Market Timeline`

MentionBook answers one research question: how did the market's YES probability for an announcer mention change over time?

## Data Architecture

MentionBook uses local processed Parquet datasets:

- `data/processed/markets/events.parquet`
- `data/processed/markets/markets.parquet`
- `data/processed/markets/market_metrics.parquet`
- `data/processed/candles/candles.parquet`
- `data/processed/tournament/knockout_matches.parquet`

UTC is the canonical storage timezone for raw JSON and processed Parquet. The UI converts timestamps to `America/New_York` at presentation time and includes the EST/EDT abbreviation in detailed timestamp displays.

The historical Streamlit UI reads local Parquet data and uses cached filtered candle loading for individual mention timelines. For active/current markets, MentionBook can also fetch a read-only live market snapshot from the Kalshi public REST API. Live values are separate current-state snapshots; they do not replace or mutate local historical analytics.

Completed-match timeline windows are maintained separately in `data/source/tournament/match_windows.json`. The source covers all 31 maintained knockout slots from the Round of 32 through the Final. Kickoff times come from the FIFA calendar API, and completed-match conclusion boundaries come from FIFA timeline `Match end` events. Future or unresolved slots with known kickoff times remain `kickoff_only` until a trusted `Match end` event exists. UTC stays canonical internally and the UI converts timestamps to `America/New_York` only for presentation. Match-only chart filtering is a UI view over local candle history; the full candle history remains stored and available.

## Analytics Methodology

Normalized candle `yes_price` is selected deterministically:

1. Use `price.close_dollars` when available.
2. Otherwise use the YES bid/ask midpoint when both closes are available.
3. Otherwise use `price.previous_dollars`.
4. Otherwise leave the probability unavailable.

This means not every probability observation is a trade. MentionBook distinguishes:

- Trade close observations
- Bid/ask midpoint observations
- Previous-trade fallback observations

Probability changes are shown in percentage points, not percent returns.

When a completed match has both an official kickoff timestamp and a FIFA timeline `Match end` timestamp, Mention Detail can default the chart to a `MATCH` view showing only observations from kickoff through match conclusion. `FULL HISTORY` remains available and preserves the complete market lifecycle. Existing summary metrics such as first observed, peak, low, and net move remain full-history analytics unless explicitly labeled otherwise.

## Match Replay Pitch

Mention Detail includes a Match Replay Pitch for markets whose match has a
complete maintained kickoff/end window. The pitch is a visual replay companion
for one selected mention market, not a tactical event map. It replays one minute
at a time from kickoff through the maintained match-end timestamp, including
extra time if the maintained window extends beyond 90 minutes.

At each replay minute, MentionBook uses the latest local market observation at
or before the selected timestamp. It never uses a future candle and does not
interpolate fake probabilities. The kickoff reference uses the latest
observation at or before kickoff; if none exists, it uses the first observation
inside the match window. The pitch shows YES probability as market
odds/probability, the kickoff probability, and change since kickoff in
percentage points.

The pitch progressively gains color based on match-window progress. It does not
infer football events, ball location, or match minute stoppage notation.
Keyboard arrow support is attempted with a lightweight page helper; visible
previous/next one-minute controls remain the reliable fallback in Streamlit.

Live current-state probability uses:

1. `last_price_dollars` when available.
2. Otherwise the YES bid/ask midpoint when both are available.
3. Otherwise unavailable.

MentionBook does not use `previous_price` as current live state.

## Freshness and Provenance

Live Kalshi snapshots are cached briefly and labeled by retrieval age:

- `fresh`: fetched within 60 seconds
- `aging`: fetched after 60 seconds and within 300 seconds
- `stale`: fetched more than 300 seconds ago

Freshness describes when MentionBook fetched the snapshot, not whether Kalshi has recently updated the market. The UI preserves both:

- `fetched_at`: when MentionBook retrieved the live response
- `updated_time`: Kalshi's market update timestamp when present

If live data is unavailable, MentionBook shows the local historical dataset and displays an explicit warning. It does not silently present old local data as current live data.

## Install

```powershell
pip install -r requirements.txt
```

## Build Data

```powershell
python scripts/ingest_world_cup.py
python scripts/rebuild_processed_data.py
python scripts/build_tournament.py
python scripts/build_analytics.py
```

Full ingestion builds the historical foundation. Incremental sync maintains that
foundation after Kalshi adds markets or publishes new candlesticks.

## Incremental Sync

MentionBook supports a read-only incremental sync pipeline:

```powershell
python scripts/sync_world_cup.py --dry-run
python scripts/sync_world_cup.py --event KXWCMENTION-26JUL09FRAMAR
python scripts/sync_world_cup.py
```

The sync inspects local events, markets, and candle boundaries, discovers the
current Kalshi state, fetches only missing market/candle data, normalizes through
the existing processing code, safely merges Parquet outputs, and refreshes only
affected market metrics.

Incremental candle requests use the latest local candle timestamp minus one
one-minute period. The intentional one-period overlap protects against endpoint
inclusivity differences; exact overlapping rows are deduplicated, while
conflicting rows fail safely with merge-conflict details. New markets use
`open_time` as the preferred candle start boundary.

Kalshi current vs historical candle routing follows Kalshi's public historical
cutoff model. The sync reads `/historical/cutoff` when available and routes
archived/final markets through the historical candlestick endpoint. It does not
retry arbitrary HTTP failures against historical; only archived/not-found
signals trigger the narrow fallback.

Processed Parquet writes are prepared and validated before replacement. Existing
files are backed up inside the sync run directory and restored if a commit fails.
A local sync lock at `data/cache/mentionbook_sync.lock` prevents concurrent
writers; stale lock handling is deterministic and documented in the lock file
metadata.

Each successful sync writes raw incremental audit artifacts under
`data/raw/sync/<sync_run_id>/` and updates `data/processed/sync_state.json`.
Streamlit cached loaders include that sync state as a dataset-version cache key,
so a rerun can reload updated Parquet data without disabling caching globally.

Use `--dry-run` to inspect changes without mutating processed Parquet files. Use
`--event KXWCMENTION-26JUL09FRAMAR` to restrict market and candle work to one
event while still exercising the real sync logic.

## Run

```powershell
streamlit run app.py
```

## Test

```powershell
pytest -q
```

## Screenshots

Screenshots will be added after the MVP visual pass.

## Disclaimer

Live values are read-only market snapshots. MentionBook is an independent analytics and visualization project. It is not affiliated with FIFA or Kalshi and does not place trades or provide betting recommendations.
