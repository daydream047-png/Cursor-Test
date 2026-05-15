"""상세 데이터 긴급도: 처리공수(↑)·요청일 경과(↑) 기준 5단계.

`st.dataframe`은 문자열을 사전순으로만 정렬하므로, ``긴급도`` 표시값 앞에
유니코드 ``①``–``⑤``(U+2460–)를 붙여 오름·내림차순 모두 지정 순서와 맞춘다.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from constants import COL_DATE, COL_EFFORT, COL_URGENCY

# 정렬·등급 순서: 인덱스 0 = 가장 긴급
URGENCY_ORDER = [
    "Most Urgent",
    "Urgent",
    "Normal",
    "Less Urgent",
    "Trivial",
]

# ① CIRCLED DIGIT ONE (U+2460) … ⑤
_CIRCLED = tuple(chr(0x2460 + i) for i in range(len(URGENCY_ORDER)))


def _label_to_display(label: str) -> str:
    i = URGENCY_ORDER.index(str(label))
    return f"{_CIRCLED[i]}\u00a0{label}"


def add_urgency_column(df: pd.DataFrame) -> pd.DataFrame:
    """동일 필터 내 상대 평가로 긴급도 부여.

    - 처리공수: 높을수록 긴급(백분위).
    - 요청일: 필터 내 최신 요청일 기준 경과일(오래될수록 긴급, 백분위).
    - 두 백분위 0.5:0.5 합산 후 5구간.
    - ``긴급도`` 셀: ``① Most Urgent`` 형태로 저장(표 헤더 정렬 호환).
    """
    out = df.copy()
    if out.empty:
        out[COL_URGENCY] = pd.Series(dtype=object)
        return out

    effort = pd.to_numeric(out[COL_EFFORT], errors="coerce").fillna(0.0)
    eff_pct = effort.rank(method="average", pct=True)

    dates = pd.to_datetime(out[COL_DATE], errors="coerce")
    ref = dates.max()
    if pd.isna(ref):
        ref = pd.Timestamp.now().normalize()
    age_days = (ref - dates).dt.days.fillna(0).astype(float).clip(lower=0)
    age_pct = age_days.rank(method="average", pct=True)

    combined = 0.5 * eff_pct + 0.5 * age_pct
    n = len(out)

    try:
        if n >= 5 and combined.nunique() >= 2:
            raw = pd.qcut(
                combined,
                q=5,
                labels=URGENCY_ORDER[::-1],
                duplicates="drop",
            )
            labs = raw.astype(str)
            if labs.isna().any():
                labs = labs.fillna("Normal")
        else:
            raise ValueError("fallback")
    except (ValueError, TypeError):
        rk = combined.rank(method="first", ascending=False)
        bucket = np.minimum(((rk - 1) * 5 // max(n, 1)).astype(np.int64), 4)
        labs = pd.Series([URGENCY_ORDER[int(b)] for b in bucket], index=out.index)

    out[COL_URGENCY] = labs.map(_label_to_display)
    return out


def urgency_rank_for_sort(series: pd.Series) -> pd.Series:
    """정렬용 0..4 정수 (0=Most Urgent). 표시 문자열에서 ①–⑤ 복원."""
    if series.empty:
        return pd.Series(dtype=int)

    def first_char_rank(cell: object) -> int:
        if cell is None or (isinstance(cell, float) and np.isnan(cell)):
            return 99
        s = str(cell)
        if not s:
            return 99
        c0 = s[0]
        o = ord(c0)
        if 0x2460 <= o <= 0x2464:
            return o - 0x2460
        # 구버전/비정상 값: 영문 라벨만 있는 경우
        for i, lab in enumerate(URGENCY_ORDER):
            if lab in s:
                return i
        return 99

    return series.map(first_char_rank)


def reorder_detail_columns(df: pd.DataFrame) -> pd.DataFrame:
    """긴급도를 맨 앞에 두고 나머지는 원래 순서."""
    if COL_URGENCY not in df.columns:
        return df
    rest = [c for c in df.columns if c != COL_URGENCY]
    return df[[COL_URGENCY] + rest]
