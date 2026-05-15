"""Plotly 차트 및 한글 폰트·테마 공통 레이아웃."""

from __future__ import annotations

from collections.abc import Sequence

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from constants import (
    COL_ASSIGNEE,
    COL_CATEGORY,
    COL_CHANNEL,
    COL_DATE,
    COL_DEPARTMENT,
    COL_EFFORT,
    COL_SYSTEM,
    KOREAN_FONT_FAMILY,
)

# 건수가 이 값 미만인 항목은 합산하여 '기타'로 표시
OTHER_BUCKET = "기타"
SMALL_COUNT_THRESHOLD = 5
MISSING_LABELS = frozenset({"(미입력)", "미입력"})

# 파이 조각 내부: 이름은 한 줄(범례·호버·ids는 원문). 일부 이름에 `<br>`를 넣으면
# `layout.uniformtext` + 조각 pull 시 Plotly가 안쪽 텍스트를 통째로 숨기는 경우가 있음.
def _sort_bucket_last(df: pd.DataFrame, label_col: str, value_col: str) -> pd.DataFrame:
    """일반 항목은 건수 내림차순, 맨 끝은 '기타' 그다음 '미입력' 계열."""
    if df.empty:
        return df
    s = df[label_col].astype(str)
    is_miss = s.isin(MISSING_LABELS)
    is_other = s == OTHER_BUCKET
    is_norm = ~(is_miss | is_other)
    normal = df[is_norm].sort_values(value_col, ascending=False)
    other = df[is_other]
    miss = df[is_miss]
    parts: list[pd.DataFrame] = [normal]
    if not other.empty:
        parts.append(other)
    if not miss.empty:
        parts.append(miss)
    return pd.concat(parts, ignore_index=True)


def sort_counts_place_bucket_last(
    df: pd.DataFrame, label_col: str, value_col: str = "건수"
) -> pd.DataFrame:
    """표·차트 공통: 기타·미입력 계열을 항상 마지막 행으로."""
    return _sort_bucket_last(df, label_col, value_col)


def _merge_small_counts(
    counts_df: pd.DataFrame,
    label_col: str,
    value_col: str = "건수",
    threshold: int = SMALL_COUNT_THRESHOLD,
) -> pd.DataFrame:
    """건수 < threshold 인 행을 합쳐 OTHER_BUCKET 한 행으로 만든다."""
    if counts_df.empty:
        return counts_df
    big = counts_df[counts_df[value_col] >= threshold].copy()
    small = counts_df[counts_df[value_col] < threshold]
    if not small.empty:
        rolled = float(small[value_col].sum())
        if rolled > 0:
            extra = pd.DataFrame({label_col: [OTHER_BUCKET], value_col: [rolled]})
            big = extra if big.empty else pd.concat([big, extra], ignore_index=True)
    return _sort_bucket_last(big, label_col, value_col)


def _font_dict(dark: bool) -> dict:
    font_color = "#E5E7EB" if dark else "#111827"
    return {"family": KOREAN_FONT_FAMILY, "color": font_color, "size": 13}


def _base_layout(dark: bool) -> dict:
    template = "plotly_dark" if dark else "plotly_white"
    return {
        "template": template,
        "font": _font_dict(dark),
        "paper_bgcolor": "rgba(0,0,0,0)",
        "plot_bgcolor": "rgba(0,0,0,0)",
        "legend": {"bgcolor": "rgba(0,0,0,0)"},
    }


def department_request_counts_table(df: pd.DataFrame) -> pd.DataFrame:
    """부서별 요청 건수 표.

    - 일반 부서만: 동일 건수끼리 ``요청부서``를 쉼표로 합침.
    - ``기타`` 행은 일반 부서와 합치지 않고, 표 **하단**의 별도 블록에 둠.
    - ``(미입력)``/``미입력`` 도 일반·기타와 합치지 않고 **맨 아래** 블록에 둠.
    - 각 블록 안에서는 ``건수`` 내림차순.
    컬럼 순서: ``건수``, ``요청부서``.
    """
    d = df.dropna(subset=[COL_DATE])
    dept_counts = d[COL_DEPARTMENT].fillna("(미입력)").value_counts().reset_index()
    dept_counts.columns = [COL_DEPARTMENT, "건수"]
    merged = _merge_small_counts(dept_counts, COL_DEPARTMENT)
    merged["건수"] = pd.to_numeric(merged["건수"], errors="coerce").fillna(0.0)
    merged = _sort_bucket_last(
        merged.sort_values("건수", ascending=False).reset_index(drop=True),
        COL_DEPARTMENT,
        "건수",
    )
    if merged.empty:
        return pd.DataFrame(columns=["건수", COL_DEPARTMENT])

    s = merged[COL_DEPARTMENT].astype(str)
    is_miss = s.isin(MISSING_LABELS)
    is_other = s == OTHER_BUCKET
    is_norm = ~(is_miss | is_other)

    def _agg_same_count(part: pd.DataFrame) -> pd.DataFrame:
        """동일 건수 라벨만 쉼표로 합침."""
        if part.empty:
            return pd.DataFrame(columns=["건수", COL_DEPARTMENT])
        rows: list[dict[str, object]] = []
        for c in sorted(part["건수"].unique(), reverse=True):
            g = part.loc[part["건수"] == c]
            names = sorted(g[COL_DEPARTMENT].astype(str).tolist())
            rows.append({"건수": float(c), COL_DEPARTMENT: ", ".join(names)})
        return pd.DataFrame(rows)

    norm_part = merged.loc[is_norm].copy()
    other_part = merged.loc[is_other].copy()
    miss_part = merged.loc[is_miss].copy()

    top_df = _agg_same_count(norm_part)
    mid_df = _agg_same_count(other_part)
    bot_df = _agg_same_count(miss_part)

    pieces = [top_df, mid_df, bot_df]
    frames = [p for p in pieces if not p.empty]
    if not frames:
        return pd.DataFrame(columns=["건수", COL_DEPARTMENT])
    out = pd.concat(frames, ignore_index=True)
    return out[["건수", COL_DEPARTMENT]]


def fig_bar_system_requests(df: pd.DataFrame, dark: bool) -> go.Figure:
    """시스템별 요청 건수 막대 (단일 차트)."""
    d = df.dropna(subset=[COL_DATE])
    sys_counts = d[COL_SYSTEM].value_counts().reset_index()
    sys_counts.columns = [COL_SYSTEM, "건수"]
    sys_counts = _merge_small_counts(sys_counts, COL_SYSTEM)

    fig = go.Figure(
        data=[
            go.Bar(
                x=sys_counts[COL_SYSTEM],
                y=sys_counts["건수"],
                name="시스템",
                showlegend=False,
            )
        ]
    )
    tick = _font_dict(dark)
    tick_bar = {**tick, "size": max(10, tick.get("size", 13) - 1)}
    fig.update_xaxes(
        tickangle=-90,
        tickfont=tick_bar,
        automargin=True,
        title=COL_SYSTEM,
    )
    fig.update_yaxes(tickfont=tick, automargin=True, title="건수")
    fig.update_layout(
        **_base_layout(dark),
        width=1000,
        height=560,
        margin=dict(l=50, r=24, t=56, b=220),
        title_text="시스템별 요청 건수",
        title_x=0.5,
    )
    return fig


def _value_counts_sorted(series: pd.Series, label_col: str) -> pd.Series:
    """value_counts 후 건수 내림차순 + 기타·미입력 맨 끝."""
    vc = series.value_counts()
    dfp = vc.reset_index()
    dfp.columns = [label_col, "건수"]
    dfp = _sort_bucket_last(dfp, label_col, "건수")
    return pd.Series(dfp["건수"].to_numpy(), index=dfp[label_col], name="건수")


def fig_line_trend(df: pd.DataFrame, dark: bool, freq: str = "D") -> go.Figure:
    d = df.dropna(subset=[COL_DATE]).copy()
    if d.empty:
        fig = go.Figure()
        fig.update_layout(
            **_base_layout(dark),
            title="기간별 요청 추이 (데이터 없음)",
            height=360,
        )
        return fig

    d["_period"] = d[COL_DATE].dt.to_period("W-MON" if freq == "W" else "D").dt.to_timestamp()
    trend = d.groupby("_period", as_index=False).size()
    trend.columns = ["기간", "요청건수"]
    fig = px.line(
        trend,
        x="기간",
        y="요청건수",
        markers=True,
        title="기간별 요청 추이",
    )
    fig.update_traces(line=dict(width=2))
    fig.update_layout(
        **_base_layout(dark),
        height=400,
        margin=dict(l=40, r=20, t=60, b=40),
        title_x=0.5,
        xaxis_title="기간",
        yaxis_title="건수",
    )
    tick = _font_dict(dark)
    fig.update_xaxes(tickfont=tick)
    fig.update_yaxes(tickfont=tick)
    return fig


def fig_stacked_assignee_effort(
    df: pd.DataFrame, dark: bool, top_n: int = 15
) -> go.Figure:
    d = df.dropna(subset=[COL_ASSIGNEE]).copy()
    d[COL_ASSIGNEE] = d[COL_ASSIGNEE].astype(str).replace({"nan": "(미입력)"})
    if d.empty:
        fig = go.Figure()
        fig.update_layout(
            **_base_layout(dark),
            title="처리자별 누적 처리 공수 (데이터 없음)",
            height=400,
        )
        return fig

    totals = d.groupby(COL_ASSIGNEE)[COL_EFFORT].sum().sort_values(ascending=False)
    top = totals.head(top_n)
    other_sum = totals.iloc[top_n:].sum() if len(totals) > top_n else 0.0
    keep = list(top.index)
    d2 = d[d[COL_ASSIGNEE].isin(keep)].copy()
    if other_sum > 0:
        other_rows = d[~d[COL_ASSIGNEE].isin(keep)].copy()
        if not other_rows.empty:
            other_rows[COL_ASSIGNEE] = "기타"
            d2 = pd.concat([d2, other_rows], ignore_index=True)

    agg = d2.groupby([COL_ASSIGNEE, COL_SYSTEM], as_index=False)[COL_EFFORT].sum()
    tot_a = d2.groupby(COL_ASSIGNEE, as_index=False)[COL_EFFORT].sum()
    tot_a.columns = [COL_ASSIGNEE, "_t"]
    tot_a = _sort_bucket_last(tot_a, COL_ASSIGNEE, "_t")
    assignee_order = tot_a[COL_ASSIGNEE].tolist()
    sys_tot = agg.groupby(COL_SYSTEM, as_index=False)[COL_EFFORT].sum()
    sys_tot.columns = [COL_SYSTEM, "_t"]
    sys_tot = _sort_bucket_last(sys_tot, COL_SYSTEM, "_t")
    system_order = sys_tot[COL_SYSTEM].tolist()
    fig = px.bar(
        agg,
        x=COL_ASSIGNEE,
        y=COL_EFFORT,
        color=COL_SYSTEM,
        title="처리자별 누적 처리 공수 (시스템 스택)",
        category_orders={COL_ASSIGNEE: assignee_order, COL_SYSTEM: system_order},
    )
    fig.update_layout(
        **_base_layout(dark),
        barmode="stack",
        height=460,
        margin=dict(l=40, r=20, t=60, b=120),
        title_x=0.5,
        xaxis_title="처리자",
        yaxis_title="처리공수",
        xaxis_tickangle=-35,
        legend_title_text=COL_SYSTEM,
    )
    tick = _font_dict(dark)
    fig.update_xaxes(tickfont=tick)
    fig.update_yaxes(tickfont=tick)
    return fig


def _pie_clockwise_order(
    labels: Sequence[object], values: Sequence[object]
) -> tuple[list[str], list[float]]:
    """건수 내림차순, 단 ``기타``는 항상 마지막 조각(시계방향 끝)."""
    df = pd.DataFrame(
        {
            "lab": [str(x) for x in labels],
            "val": pd.to_numeric(pd.Series(values), errors="coerce").fillna(0.0),
        }
    )
    if df.empty:
        return [], []
    other = df[df["lab"] == OTHER_BUCKET]
    main = df[df["lab"] != OTHER_BUCKET].sort_values("val", ascending=False)
    out = pd.concat([main, other], ignore_index=True)
    return out["lab"].tolist(), out["val"].astype(float).tolist()


def pie_category_slice_ids(df: pd.DataFrame) -> list[str]:
    """파이에 그려지는 조각 id 순서(요청구분)."""
    vc = _value_counts_sorted(df[COL_CATEGORY].fillna("(미입력)"), COL_CATEGORY)
    labs, _ = _pie_clockwise_order(vc.index.astype(str), vc.values)
    return labs


def pie_channel_slice_ids(df: pd.DataFrame) -> list[str]:
    """파이에 그려지는 조각 id 순서(요청채널)."""
    vc = _value_counts_sorted(df[COL_CHANNEL].fillna("(미입력)"), COL_CHANNEL)
    labs, _ = _pie_clockwise_order(vc.index.astype(str), vc.values)
    return labs


def _pie_figure(
    labels: Sequence[object],
    values: Sequence[object],
    title: str,
    dark: bool,
    pulled_id: str | None = None,
) -> go.Figure:
    labs, vals = _pie_clockwise_order(labels, values)
    if not labs:
        fig = go.Figure()
        fig.update_layout(
            **_base_layout(dark),
            title_text=title,
            title_x=0.5,
            height=700,
        )
        return fig

    total = float(sum(vals)) or 1.0
    legend_labels = [f"{lab} ({100.0 * v / total:.1f}%)" for lab, v in zip(labs, vals)]

    # 15pt 통일; 작은 조각은 도넛 안 텍스트 생략(공간 부족 완화)
    PIE_FONT_PT = 15
    fc = "#E5E7EB" if dark else "#111827"
    font_pie = {"family": KOREAN_FONT_FAMILY, "color": fc, "size": PIE_FONT_PT}

    min_frac_inside = 0.05
    slice_text: list[str] = []
    pull: list[float] = []
    for lab, v in zip(labs, vals):
        frac = float(v) / total
        is_pulled = pulled_id is not None and str(lab) == str(pulled_id)
        pu = 0.09 if is_pulled else 0.0
        if frac < min_frac_inside:
            slice_text.append("")
        else:
            slice_text.append(f"{str(lab)}<br>{100.0 * frac:.1f}%")
        pull.append(pu)

    fig = go.Figure(
        data=[
            go.Pie(
                labels=legend_labels,
                values=vals,
                ids=labs,
                text=slice_text,
                pull=pull,
                hole=0.22,
                direction="clockwise",
                rotation=0,
                sort=False,
                textinfo="text",
                textposition="inside",
                insidetextorientation="horizontal",
                hovertemplate="<b>%{id}</b><br>%{value:.0f} (%{percent})<extra></extra>",
                textfont=font_pie,
                domain=dict(x=[0.0, 0.885], y=[0.0, 1.0]),
            )
        ]
    )
    base = dict(_base_layout(dark))
    legend = {
        **base.pop("legend", {}),
        "title_text": "",
        "orientation": "v",
        "x": 0.892,
        "y": 0.5,
        "xanchor": "left",
        "yanchor": "middle",
        "font": font_pie,
        "tracegroupgap": 2,
        "itemsizing": "constant",
        "itemwidth": 30,
        "borderwidth": 0,
        "bgcolor": "rgba(0,0,0,0)",
    }
    fig.update_layout(
        **base,
        title_text=title,
        title_x=0.42,
        height=700,
        autosize=True,
        # mode="hide"는 pull·줄바꿈 조합에서 일부 조각 안쪽 글자를 통째로 제거함 → "show"로 축소 표시
        uniformtext=dict(minsize=10, mode="show"),
        margin=dict(l=2, r=118, t=52, b=12),
        showlegend=True,
        legend=legend,
    )
    return fig


def fig_pie_category(df: pd.DataFrame, dark: bool, pulled_id: str | None = None) -> go.Figure:
    vc = _value_counts_sorted(df[COL_CATEGORY].fillna("(미입력)"), COL_CATEGORY)
    return _pie_figure(
        vc.index.astype(str), vc.values, "요청구분 비중", dark, pulled_id=pulled_id
    )


def fig_pie_channel(df: pd.DataFrame, dark: bool, pulled_id: str | None = None) -> go.Figure:
    vc = _value_counts_sorted(df[COL_CHANNEL].fillna("(미입력)"), COL_CHANNEL)
    return _pie_figure(
        vc.index.astype(str), vc.values, "요청채널 비중", dark, pulled_id=pulled_id
    )
