"""표준 한글 컬럼명 및 별칭 매핑."""

COL_DATE = "요청일"
COL_SYSTEM = "시스템"
COL_CATEGORY = "요청구분"
COL_CHANNEL = "요청채널"
COL_CONTENT = "요청내용"
COL_DEPARTMENT = "요청부서"
COL_REQUESTER = "요청자"
COL_EFFORT = "처리공수"
COL_ASSIGNEE = "처리자"
COL_URGENCY = "긴급도"

REQUIRED_COLUMNS = [
    COL_DATE,
    COL_SYSTEM,
    COL_CATEGORY,
    COL_CHANNEL,
    COL_CONTENT,
    COL_DEPARTMENT,
    COL_REQUESTER,
    COL_EFFORT,
    COL_ASSIGNEE,
]

# 표준 컬럼 -> 가능한 별칭(소문자 키로 정규화 후 매칭)
COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    COL_DATE: ("요청일", "요청 일", "request_date", "date", "일자"),
    COL_SYSTEM: ("시스템", "system"),
    COL_CATEGORY: ("요청구분", "구분", "category", "유형"),
    COL_CHANNEL: ("요청채널", "채널", "channel"),
    COL_CONTENT: ("요청내용", "내용", "content", "description"),
    COL_DEPARTMENT: ("요청부서", "부서", "department", "dept"),
    COL_REQUESTER: ("요청자", "requester"),
    COL_EFFORT: ("처리공수", "공수", "effort", "manhours", "mh"),
    COL_ASSIGNEE: ("처리자", "assignee", "담당자"),
}

KOREAN_FONT_FAMILY = (
    "Malgun Gothic, Apple SD Gothic Neo, NanumGothic, "
    "Noto Sans CJK KR, sans-serif"
)
