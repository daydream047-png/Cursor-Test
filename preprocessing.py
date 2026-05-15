"""요청일·처리공수 전처리."""

from __future__ import annotations

import numpy as np
import pandas as pd

from constants import COL_DATE, COL_EFFORT


def clean_effort_series(s: pd.Series) -> pd.Series:
    if s.dtype == object:
        s = s.astype(str).str.replace(",", "", regex=False).str.strip()
        s = s.replace({"": None, "nan": None, "None": None})
    numeric = pd.to_numeric(s, errors="coerce")
    return numeric.fillna(0.0).astype(float)


def preprocess_dataframe(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, float | int]]:
    """날짜 파싱, 처리공수 숫자화. 메타: invalid_date_ratio 등."""
    out = df.copy()
    meta: dict[str, float | int] = {}

    parsed = pd.to_datetime(out[COL_DATE], errors="coerce")
    invalid = int(parsed.isna().sum())
    n = len(out)
    meta["invalid_date_count"] = invalid
    meta["invalid_date_ratio"] = float(invalid / n) if n else 0.0
    out[COL_DATE] = parsed

    out[COL_EFFORT] = clean_effort_series(out[COL_EFFORT])
    meta["effort_sum"] = float(np.sum(out[COL_EFFORT].to_numpy(dtype=float, copy=False)))

    return out, meta
