"""필터된 데이터에 대한 간단한 통계 요약 (Pandas + NumPy)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from constants import (
    COL_ASSIGNEE,
    COL_CATEGORY,
    COL_CHANNEL,
    COL_DATE,
    COL_DEPARTMENT,
    COL_EFFORT,
    COL_SYSTEM,
)


def summary_table(df: pd.DataFrame) -> pd.DataFrame:
    """요약 지표를 한 행 DataFrame으로 반환."""
    if df.empty:
        return pd.DataFrame(
            {
                "행 수": [0],
                "처리공수 합계": [0.0],
                "처리공수 평균": [np.nan],
                "처리공수 표준편차": [np.nan],
                "시스템 수": [0],
                "부서 수": [0],
                "처리자 수": [0],
            }
        )

    effort = df[COL_EFFORT].to_numpy(dtype=float, copy=False)
    return pd.DataFrame(
        {
            "행 수": [len(df)],
            "처리공수 합계": [float(np.sum(effort))],
            "처리공수 평균": [float(np.mean(effort))],
            "처리공수 표준편차": [float(np.std(effort, ddof=0))],
            "시스템 수": [int(df[COL_SYSTEM].nunique())],
            "부서 수": [int(df[COL_DEPARTMENT].fillna("(미입력)").nunique())],
            "처리자 수": [int(df[COL_ASSIGNEE].dropna().nunique())],
        }
    )


def category_channel_counts(df: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """요청구분·채널 건수 시리즈."""
    cat = df[COL_CATEGORY].fillna("(미입력)").value_counts()
    ch = df[COL_CHANNEL].fillna("(미입력)").value_counts()
    return cat, ch


def date_coverage(df: pd.DataFrame) -> tuple[object | None, object | None]:
    """유효 요청일 최소·최대 (date 또는 None)."""
    s = df[COL_DATE].dropna()
    if s.empty:
        return None, None
    return s.min().date(), s.max().date()
