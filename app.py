"""요청 분석·시각화 Streamlit 앱.

## 애플리케이션 구조

- **app.py** (본 파일): 페이지 구성, 업로드/샘플 로드, 사이드바 필터, KPI·통계·차트·상세 표.
- **constants.py**: 한글 표준 컬럼명, 필수 스키마, 컬럼 별칭, Plotly 한글 폰트 패밀리.
- **data_loader.py**: CSV 인코딩 폴백, Excel(openpyxl/xlrd), 별칭 정규화, 필수 컬럼 검증.
- **preprocessing.py**: 요청일 `datetime` 변환, 처리공수 숫자 클리닝(NumPy 합계).
- **analytics.py**: 필터 적용 데이터 요약 통계(NumPy: 합계·평균·표준편차).
- **charts.py**: Plotly 차트(시스템 막대·선·스택·파이), 부서 건수 표용 집계, 테마별 폰트.
- **urgency.py**: 상세 표용 긴급도(처리공수·요청일 경과, 5단계).
- **.streamlit/config.toml**: 기본 Streamlit 테마.
- **requirements.txt**: 의존성.

실행: ``streamlit run app.py`` (프로젝트 루트 ``c:\\Download``).
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from pathlib import Path

import pandas as pd
import streamlit as st

try:
    from streamlit_plotly_events import plotly_events
except ImportError:
    plotly_events = None  # type: ignore[misc, assignment]

from analytics import category_channel_counts, summary_table
from charts import (
    department_request_counts_table,
    fig_bar_system_requests,
    fig_line_trend,
    fig_pie_category,
    fig_pie_channel,
    fig_stacked_assignee_effort,
    pie_category_slice_ids,
    pie_channel_slice_ids,
    sort_counts_place_bucket_last,
)
from constants import (
    COL_ASSIGNEE,
    COL_CATEGORY,
    COL_CHANNEL,
    COL_DATE,
    COL_DEPARTMENT,
    COL_EFFORT,
    COL_SYSTEM,
    COL_URGENCY,
)
from data_loader import load_local_csv, load_uploaded_file
from preprocessing import preprocess_dataframe
from theme import inject_global_css, is_dark, theme_selector_sidebar
from urgency import URGENCY_ORDER, add_urgency_column, reorder_detail_columns, urgency_rank_for_sort

SAMPLE_PATH = Path(__file__).resolve().parent / "sample_data.csv"

PIE_SLICE_PULL_CATEGORY = "pie_slice_pull_category_v1"
PIE_SLICE_PULL_CHANNEL = "pie_slice_pull_channel_v1"


def _pie_pills_widget_key(prefix: str, labs: list[str]) -> str:
    """필터로 조각 목록이 바뀌면 pills 위젯을 분리해 이전 선택이 남지 않게 합니다."""
    if not labs:
        return f"{prefix}__empty"
    digest = hashlib.md5("\n".join(labs).encode("utf-8")).hexdigest()[:16]
    return f"{prefix}__{digest}"


def _pie_click_event_key(prefix: str, pulled: str | None) -> str:
    """강조 상태가 바뀔 때마다 plotly_events 위젯을 새로 붙여, 이전 클릭 값이 재처리되지 않게 합니다."""
    raw = "\x00" if pulled is None else pulled
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:20]
    return f"{prefix}__{digest}"


def _pie_id_from_plotly_click_point(pt: dict, labs: list[str]) -> str | None:
    pn = pt.get("pointNumber")
    if pn is None:
        pn = pt.get("pointIndex")
    if pn is None or not labs:
        return None
    try:
        i = int(pn)
    except (TypeError, ValueError):
        return None
    if not (0 <= i < len(labs)):
        return None
    return str(labs[i])


def _render_pie_with_slice_clicks(
    build_fig: Callable[..., object],
    labs: list[str],
    pull_key: str,
    event_prefix: str,
    *,
    pie_height: int = 700,
) -> None:
    """Plotly `plotly_click`으로 조각 클릭을 받습니다(`st.plotly_chart`의 선택 API와 무관)."""
    pulled = st.session_state.get(pull_key)
    if pulled is not None and labs and pulled not in labs:
        st.session_state[pull_key] = None
        pulled = None

    if plotly_events is None:
        st.warning(
            "파이 조각 클릭을 쓰려면 `pip install streamlit-plotly-events` 후 앱을 다시 실행하세요. "
            "아래 pills로 강조할 수 있습니다."
        )
        sel = (
            st.pills(
                "강조",
                labs,
                selection_mode="single",
                required=False,
                key=_pie_pills_widget_key(event_prefix, labs),
                width="stretch",
                label_visibility="collapsed",
            )
            if labs
            else None
        )
        st.plotly_chart(build_fig(pulled_id=sel), use_container_width=True)
        return

    fig = build_fig(pulled_id=pulled)
    ev_key = _pie_click_event_key(event_prefix, pulled)
    clicked = plotly_events(
        fig,
        key=ev_key,
        click_event=True,
        select_event=False,
        hover_event=False,
        override_height=pie_height,
        override_width="100%",
    )
    if clicked:
        cid = _pie_id_from_plotly_click_point(clicked[0], labs)
        if cid is not None:
            cur = st.session_state.get(pull_key)
            st.session_state[pull_key] = None if cur == cid else cid
            st.rerun()

st.set_page_config(
    page_title="요청 분석 대시보드",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

if "use_sample_data" not in st.session_state:
    st.session_state["use_sample_data"] = False

theme = theme_selector_sidebar()
inject_global_css(theme)
dark = is_dark(theme)

st.title("요청 분석 대시보드")
st.caption("CSV 또는 Excel 업로드 후 필터로 탐색합니다. 샘플 파일이 있으면 버튼으로 즉시 불러올 수 있습니다.")

st.sidebar.markdown("### 데이터")
if SAMPLE_PATH.is_file():
    if st.sidebar.button("샘플 데이터 불러오기 (sample_data.csv)", use_container_width=True):
        st.session_state["use_sample_data"] = True
else:
    st.sidebar.caption("`sample_data.csv`가 같은 폴더에 없습니다.")

uploaded = st.file_uploader(
    "데이터 파일 업로드 (.csv, .xlsx, .xls)",
    type=["csv", "xlsx", "xls"],
    help="필수 컬럼: 요청일, 시스템, 요청구분, 요청채널, 요청내용, 요청부서, 요청자, 처리공수, 처리자 (영문 별칭 자동 매핑)",
)

df_raw: pd.DataFrame | None = None

if uploaded is not None:
    st.session_state["use_sample_data"] = False
    try:
        df_raw = load_uploaded_file(uploaded)
    except ValueError as e:
        st.error(str(e))
        st.stop()
    except Exception as e:  # noqa: BLE001
        st.error(f"파일을 읽는 중 오류가 발생했습니다: {e}")
        st.stop()
elif st.session_state.get("use_sample_data") and SAMPLE_PATH.is_file():
    try:
        df_raw = load_local_csv(SAMPLE_PATH)
    except (OSError, ValueError, FileNotFoundError) as e:
        st.session_state["use_sample_data"] = False
        st.error(f"샘플을 불러오지 못했습니다: {e}")
        st.stop()

if df_raw is None:
    st.info(
        "파일을 업로드하거나, 사이드바에서 **샘플 데이터 불러오기**를 눌러 주세요. "
        f"샘플 경로: `{SAMPLE_PATH}`"
    )
    st.stop()

df, meta = preprocess_dataframe(df_raw)

if meta.get("invalid_date_ratio", 0) and meta["invalid_date_ratio"] > 0:
    st.warning(
        f"요청일 파싱에 실패한 행: {meta['invalid_date_count']}건 "
        f"({meta['invalid_date_ratio']:.1%}). 해당 행은 기간 필터·추이 차트에서 제외될 수 있습니다."
    )

d_valid = df[df[COL_DATE].notna()].copy()
min_d = d_valid[COL_DATE].min().date() if not d_valid.empty else None
max_d = d_valid[COL_DATE].max().date() if not d_valid.empty else None

st.sidebar.markdown("### 필터")
systems = sorted(df[COL_SYSTEM].dropna().astype(str).unique().tolist())
depts = sorted(df[COL_DEPARTMENT].fillna("(미입력)").astype(str).unique().tolist())

sel_systems = st.sidebar.multiselect("시스템", systems, default=systems)
sel_depts = st.sidebar.multiselect("요청부서", depts, default=depts)

if min_d and max_d:
    date_range = st.sidebar.date_input(
        "요청일 기간",
        value=(min_d, max_d),
        min_value=min_d,
        max_value=max_d,
    )
else:
    date_range = None
    st.sidebar.info("유효한 요청일이 없어 기간 필터를 사용할 수 없습니다.")

trend_freq = st.sidebar.selectbox("추이 집계 단위", ("일(D)", "주(W)"), index=0)
freq = "W" if trend_freq.startswith("주") else "D"
top_n = st.sidebar.slider("처리자 차트 상위 인원", min_value=5, max_value=40, value=15)

filtered = df.copy()
if sel_systems:
    filtered = filtered[filtered[COL_SYSTEM].astype(str).isin(sel_systems)]
if sel_depts:
    filtered = filtered[
        filtered[COL_DEPARTMENT].fillna("(미입력)").astype(str).isin(sel_depts)
    ]
if date_range and min_d and max_d:
    if isinstance(date_range, tuple) and len(date_range) == 2:
        start, end = date_range
    else:
        start = end = date_range
    ts_start = pd.Timestamp(start)
    ts_end = pd.Timestamp(end) + pd.Timedelta(days=1) - pd.Timedelta(microseconds=1)
    mask = (filtered[COL_DATE] >= ts_start) & (filtered[COL_DATE] <= ts_end)
    filtered = filtered[mask]

# KPI
c1, c2, c3, c4 = st.columns(4)
with c1:
    st.metric("총 요청 건수", f"{len(filtered):,}")
with c2:
    st.metric("총 처리공수", f"{filtered[COL_EFFORT].sum():,.2f}")
with c3:
    st.metric("시스템 수", f"{filtered[COL_SYSTEM].nunique():,}")
with c4:
    st.metric("처리자 수", f"{filtered[COL_ASSIGNEE].dropna().nunique():,}")

fd = filtered[COL_DATE].dropna()
if len(fd):
    st.caption(f"필터 적용 데이터의 요청일 범위: **{fd.min().date()}** ~ **{fd.max().date()}**")
else:
    st.caption("유효한 요청일이 없어 기간 범위를 표시할 수 없습니다.")

with st.expander("요약 통계 (NumPy·Pandas)", expanded=False):
    st.dataframe(summary_table(filtered), use_container_width=True, hide_index=True)
    cat_s, ch_s = category_channel_counts(filtered)
    cat_df = cat_s.rename_axis(COL_CATEGORY).reset_index(name="건수")
    ch_df = ch_s.rename_axis(COL_CHANNEL).reset_index(name="건수")
    cat_df = sort_counts_place_bucket_last(cat_df, COL_CATEGORY)
    ch_df = sort_counts_place_bucket_last(ch_df, COL_CHANNEL)
    c_left, c_right = st.columns(2)
    with c_left:
        st.markdown("**요청구분** 건수 상위")
        st.dataframe(cat_df.head(20), use_container_width=True, hide_index=True)
    with c_right:
        st.markdown("**요청채널** 건수 상위")
        st.dataframe(ch_df.head(20), use_container_width=True, hide_index=True)

st.markdown("### 시각화")

tab1, tab2, tab3, tab4 = st.tabs(
    ("시스템·부서 건수", "기간별 추이", "처리자 공수", "구분·채널 비중")
)

with tab1:
    chart_col, table_wrap = st.columns([1.05, 1.0], gap="large")
    with chart_col:
        st.markdown("##### 시스템별 요청 건수")
        st.plotly_chart(
            fig_bar_system_requests(filtered, dark),
            use_container_width=True,
        )
    with table_wrap:
        st.markdown("##### 부서별 요청 건수")
        dept_tbl = department_request_counts_table(filtered)
        # 건수는 좁게, 요청부서(긴 문자열)는 넓게
        col_cnt, col_dept = st.columns([0.2, 0.8], gap="small")
        with col_cnt:
            st.caption("건수")
            st.dataframe(
                dept_tbl[["건수"]],
                use_container_width=True,
                hide_index=True,
                height=min(520, 48 + len(dept_tbl) * 36),
            )
        with col_dept:
            st.caption("요청부서")
            st.dataframe(
                dept_tbl[[COL_DEPARTMENT]],
                use_container_width=True,
                hide_index=True,
                height=min(520, 48 + len(dept_tbl) * 36),
            )

with tab2:
    st.plotly_chart(
        fig_line_trend(filtered, dark, freq=freq),
        use_container_width=True,
    )

with tab3:
    st.plotly_chart(
        fig_stacked_assignee_effort(filtered, dark, top_n=top_n),
        use_container_width=True,
    )

with tab4:
    st.caption(
        "파이 **조각을 클릭**하면 해당 비중만 당겨지고, **같은 조각을 다시 클릭**하면 붙습니다. "
        "호버로 보이는 건수·비율과 같이, 클릭은 Plotly의 클릭 이벤트로 처리합니다."
    )
    labs_cat = pie_category_slice_ids(filtered)
    labs_chan = pie_channel_slice_ids(filtered)
    pc1, pc2 = st.columns(2, gap="large")
    with pc1:
        _render_pie_with_slice_clicks(
            lambda pulled_id=None: fig_pie_category(
                filtered, dark, pulled_id=pulled_id
            ),
            labs_cat,
            PIE_SLICE_PULL_CATEGORY,
            "pie_cat_evt",
        )
    with pc2:
        _render_pie_with_slice_clicks(
            lambda pulled_id=None: fig_pie_channel(
                filtered, dark, pulled_id=pulled_id
            ),
            labs_chan,
            PIE_SLICE_PULL_CHANNEL,
            "pie_chan_evt",
        )

st.markdown("### 상세 데이터")
detail_df = reorder_detail_columns(add_urgency_column(filtered.copy()))
detail_df["_urank"] = urgency_rank_for_sort(detail_df[COL_URGENCY])
detail_df = detail_df.sort_values(
    ["_urank", COL_EFFORT, COL_DATE],
    ascending=[True, False, True],
    na_position="last",
).drop(columns=["_urank"])
st.caption(
    "긴급도: 동일 화면(필터) 기준 처리공수·요청일 경과(최신 요청 대비)가 클수록 긴급. "
    "값 앞의 ①–⑤는 단계 번호이며, 열 헤더로 정렬하면 **오름차순 = ①→⑤(가장 긴급→덜 긴급)**, "
    "**내림차순 = ⑤→①** 순서가 됩니다."
)
st.dataframe(
    detail_df,
    use_container_width=True,
    height=420,
    column_config={
        COL_URGENCY: st.column_config.TextColumn(
            COL_URGENCY,
            help="① Most Urgent … ⑤ Trivial. 헤더 정렬 시 숫자 순서가 단계 순서와 같습니다.",
        ),
    },
)
