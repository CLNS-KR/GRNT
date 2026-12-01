"""한국시간(KST) 기준 '오늘' — 마감·모집상태 계산의 단일 기준.

왜 필요한가
-----------
서비스 대상은 한국 사용자이고 신청기한은 한국 날짜로 끝납니다. 그런데 서버·CI 의
`date.today()` 는 실행 환경의 시간대를 따릅니다(GitHub Actions 는 UTC). 그래서 매일
19:00 UTC(= 04:00 KST) 에 도는 `refresh-catalog` 는 **전날**을 기준으로 마감을 판정했고,
같은 이유로 CI 테스트는 KST 로는 이미 다음 날인 시각에 `2026-11-30` 을 '오늘'로 보았습니다
(2026-12-01 04:59 KST 실행에서 `index_built_on` 이 2026-12-01 로 기록돼 테스트가 어긋난 사례).

날짜 경계가 하루 어긋나면
- 마감된 공고가 하루 더 '열림'으로 남아 순위·판정이 흔들리고,
- 04:00 KST 갱신이 전날 날짜의 스냅샷으로 남습니다.

그래서 날짜를 쓰는 곳은 모두 이 모듈의 `today_kst()` 를 씁니다.
"""
from __future__ import annotations

from datetime import date, datetime

from .cache import KST


def now_kst() -> datetime:
    """지금 시각(한국시간, tz-aware)."""
    return datetime.now(KST)


def today_kst() -> date:
    """한국시간 기준 오늘 날짜."""
    return now_kst().date()


def today_kst_iso() -> str:
    """한국시간 기준 오늘(YYYY-MM-DD)."""
    return today_kst().isoformat()
