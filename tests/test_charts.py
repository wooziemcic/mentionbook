from __future__ import annotations

import pandas as pd

from src.ui.charts import yes_probability_timeline
from src.ui.match_windows import parse_match_window_record


def test_match_timeline_markers_render_without_timestamp_arithmetic_error() -> None:
    candles = pd.DataFrame(
        {
            "timestamp": [
                pd.Timestamp("2026-07-04T17:00:00Z"),
                pd.Timestamp("2026-07-04T18:00:00Z"),
                pd.Timestamp("2026-07-04T19:03:49.161Z"),
            ],
            "yes_price": [0.25, 0.4, 0.7],
            "price_source": ["bid_ask_midpoint", "trade_close", "trade_close"],
            "yes_bid_close": [0.24, 0.39, 0.69],
            "yes_ask_close": [0.26, 0.41, 0.71],
            "volume": [1.0, 2.0, 3.0],
            "open_interest": [10.0, 11.0, 12.0],
        }
    )
    window = parse_match_window_record(
        {
            "match_id": "r16_01",
            "kickoff_time": "2026-07-04T17:00:00Z",
            "match_end_time": "2026-07-04T19:03:49.161Z",
            "window_status": "complete",
        }
    )

    figure = yes_probability_timeline(candles, match_window=window)

    assert len(figure.layout.shapes) == 2
    assert [annotation.text for annotation in figure.layout.annotations] == [
        "MATCH KICKOFF",
        "MATCH END",
    ]
