"""라이트/다크 UI용 CSS 주입 및 Plotly 템플릿 키."""

from __future__ import annotations

import streamlit as st

THEME_LIGHT = "light"
THEME_DARK = "dark"


def apply_page_theme() -> str:
    """session_state에서 테마 읽기, 기본 dark."""
    if "ui_theme" not in st.session_state:
        st.session_state["ui_theme"] = THEME_DARK
    return st.session_state["ui_theme"]


def theme_selector_sidebar() -> str:
    apply_page_theme()
    choice = st.sidebar.radio(
        "화면 테마",
        (THEME_DARK, THEME_LIGHT),
        index=0 if st.session_state.get("ui_theme") == THEME_DARK else 1,
        format_func=lambda x: "다크 모드" if x == THEME_DARK else "라이트 모드",
        key="ui_theme_radio",
    )
    st.session_state["ui_theme"] = choice
    return choice


def inject_global_css(theme: str) -> None:
    if theme == THEME_DARK:
        css = """
        <style>
        :root {
          --app-bg: #0e1117;
          --card-bg: #161b22;
          --card-border: #30363d;
          --text: #f0f6fc;
          --muted: #8b949e;
        }
        section[data-testid="stSidebar"] > div {
          background: linear-gradient(180deg, #161b22 0%, #0d1117 100%);
        }
        .stApp {
          background-color: var(--app-bg);
        }
        [data-testid="stHeader"] {
          background-color: transparent;
        }
        div[data-testid="stMetric"] {
          background-color: var(--card-bg);
          border: 1px solid var(--card-border);
          border-radius: 12px;
          padding: 12px 16px;
        }
        h1, h2, h3 { color: var(--text) !important; letter-spacing: -0.02em; }
        div[data-testid="stCaption"] { color: var(--muted) !important; }
        [data-baseweb="tab"] { font-weight: 500; }
        .block-container { padding-top: 1.5rem; }
        </style>
        """
    else:
        css = """
        <style>
        :root {
          --app-bg: #ffffff;
          --card-bg: #f6f8fa;
          --card-border: #d0d7de;
          --text: #1f2328;
          --muted: #656d76;
        }
        section[data-testid="stSidebar"] > div {
          background: linear-gradient(180deg, #f6f8fa 0%, #ffffff 100%);
        }
        .stApp {
          background-color: var(--app-bg);
        }
        [data-testid="stHeader"] {
          background-color: transparent;
        }
        div[data-testid="stMetric"] {
          background-color: var(--card-bg);
          border: 1px solid var(--card-border);
          border-radius: 12px;
          padding: 12px 16px;
        }
        h1, h2, h3 { color: var(--text) !important; letter-spacing: -0.02em; }
        div[data-testid="stCaption"] { color: var(--muted) !important; }
        [data-baseweb="tab"] { font-weight: 500; }
        .block-container { padding-top: 1.5rem; }
        </style>
        """
    st.markdown(css, unsafe_allow_html=True)


def is_dark(theme: str) -> bool:
    return theme == THEME_DARK


def plotly_template_name(theme: str) -> str:
    """Plotly `template` 문자열 (차트 모듈과 동기화용)."""
    return "plotly_dark" if theme == THEME_DARK else "plotly_white"
