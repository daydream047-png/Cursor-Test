"""CSV/Excel 로드, 인코딩 폴백, 컬럼 별칭 정규화."""

from __future__ import annotations

import io
from pathlib import Path

import pandas as pd

from constants import COLUMN_ALIASES, REQUIRED_COLUMNS


def _normalize_header(name: str) -> str:
    return str(name).strip().lower().replace(" ", "")


def _build_alias_lookup() -> dict[str, str]:
    """별칭(정규화) -> 표준 컬럼명."""
    lookup: dict[str, str] = {}
    for standard, aliases in COLUMN_ALIASES.items():
        lookup[_normalize_header(standard)] = standard
        for alias in aliases:
            lookup[_normalize_header(alias)] = standard
    return lookup


ALIAS_LOOKUP = _build_alias_lookup()


def rename_columns_to_standard(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    new_names: dict[str, str] = {}
    for col in out.columns:
        key = _normalize_header(col)
        if key in ALIAS_LOOKUP:
            new_names[col] = ALIAS_LOOKUP[key]
    out = out.rename(columns=new_names)
    return out


def validate_columns(df: pd.DataFrame) -> tuple[bool, list[str]]:
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    return len(missing) == 0, missing


def finalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """별칭 정규화 후 필수 컬럼만 유지."""
    df = rename_columns_to_standard(df)
    ok, missing = validate_columns(df)
    if not ok:
        raise ValueError(
            "필수 컬럼이 부족합니다: "
            + ", ".join(missing)
            + "\n파일 헤더: "
            + ", ".join(str(c) for c in df.columns)
        )
    return df[REQUIRED_COLUMNS].copy()


def read_csv_bytes(data: bytes) -> pd.DataFrame:
    last_err: Exception | None = None
    for encoding in ("utf-8-sig", "utf-8", "cp949", "euc-kr"):
        try:
            return pd.read_csv(io.BytesIO(data), encoding=encoding)
        except Exception as e:  # noqa: BLE001 — 사용자 파일 다양
            last_err = e
            continue
    raise ValueError(f"CSV 인코딩을 인식하지 못했습니다. ({last_err})") from last_err


def read_excel_bytes(data: bytes, sheet_name: int | str = 0, filename: str = "") -> pd.DataFrame:
    fn = (filename or "").lower()
    try:
        if fn.endswith(".xls") and not fn.endswith(".xlsx"):
            return pd.read_excel(
                io.BytesIO(data), sheet_name=sheet_name, engine="xlrd"
            )
        return pd.read_excel(
            io.BytesIO(data), sheet_name=sheet_name, engine="openpyxl"
        )
    except Exception as e:  # noqa: BLE001
        raise ValueError(
            f"Excel 파일을 읽을 수 없습니다. (.xlsx는 openpyxl, 구형 .xls는 xlrd) ({e})"
        ) from e


def load_local_csv(path: str | Path) -> pd.DataFrame:
    """워크스페이스 샘플 등 로컬 CSV 경로에서 로드."""
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"파일을 찾을 수 없습니다: {p}")
    raw = p.read_bytes()
    if not raw:
        raise ValueError("파일이 비어 있습니다.")
    df = read_csv_bytes(raw)
    return finalize_columns(df)


def load_uploaded_file(uploaded: object) -> pd.DataFrame:
    name = (getattr(uploaded, "name", None) or "").lower()
    raw = uploaded.getvalue()
    if not raw:
        raise ValueError("파일이 비어 있습니다.")

    if name.endswith(".csv"):
        df = read_csv_bytes(raw)
    elif name.endswith(".xlsx") or name.endswith(".xls"):
        df = read_excel_bytes(raw, sheet_name=0, filename=name)
    else:
        raise ValueError("지원 형식: .csv, .xlsx, .xls 만 가능합니다.")

    return finalize_columns(df)
