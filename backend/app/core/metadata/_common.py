"""provider 모듈이 함께 쓰는 유틸.

같은 코드가 모듈마다 복제돼 있었다. 규칙이 한쪽만 고쳐지면 provider별로
결과가 달라지므로 여기로 모은다.

**여기에 넣지 않는 것**
  - 커버 URL 치환: provider 마다 규칙이 전혀 다르다(Apple 600x600bb /
    Melon resize/500 / Bugs images/1000). 모으면 분기만 옮겨갈 뿐이다.
  - 아티스트 문자열 정리: 이름만 비슷할 뿐 하는 일이 다르다.
    Discogs 는 동명이인 접미사('Artist (2)', 'Artist*')를 떼고,
    Bugs 는 BeautifulSoup 링크에서 자사 UI 텍스트를 걷어낸다.
  - HTML 선택자: 사이트마다 구조가 달라 공통화하면 한 곳의 개편이
    나머지까지 위험하게 만든다.
"""
import threading
import time
from typing import Optional

import requests


def parse_year(value) -> Optional[int]:
    """앞 4자리를 연도로 읽는다. 범위 밖이거나 숫자가 아니면 None."""
    try:
        y = int(str(value or "")[:4])
    except (TypeError, ValueError):
        return None
    return y if 1000 < y < 2200 else None


def seconds(ms: Optional[int]) -> Optional[float]:
    """밀리초 → 초(소수 2자리). 공통 계약의 duration 단위."""
    return round(ms / 1000, 2) if ms else None


class Throttle:
    """최소 간격을 지키는 호출 게이트.

    레이트리밋을 넘기면 429/503 이 오고, 결과가 빈 리스트로 보여
    "결과 없음" 과 구분되지 않는다. 그래서 호출부가 아니라 모듈이 직접 지킨다.
    """

    def __init__(self, min_interval: float):
        self._min = min_interval
        self._lock = threading.Lock()
        self._last = 0.0

    def wait(self) -> None:
        with self._lock:
            gap = time.monotonic() - self._last
            if gap < self._min:
                time.sleep(self._min - gap)
            self._last = time.monotonic()


class WarmedSession:
    """헤더가 설정된 requests 세션. 최초 1회만 홈을 방문해 쿠키를 받는다.

    HTML 파싱 provider 들이 쿠키 없이는 차단되거나 다른 페이지를 돌려주기 때문에
    쓰던 방식인데, 다섯 모듈에 같은 코드가 복제돼 있었다.
    """

    def __init__(self, headers: dict, home_url: str, timeout: int = 8):
        self._headers = headers
        self._home = home_url
        self._timeout = timeout
        self._lock = threading.Lock()
        self._session: Optional[requests.Session] = None
        self._warmed = False

    def get(self) -> requests.Session:
        with self._lock:
            if self._session is None:
                self._session = requests.Session()
                self._session.headers.update(self._headers)
            if not self._warmed:
                try:
                    self._session.get(self._home, timeout=self._timeout)
                    self._warmed = True
                except Exception:
                    pass   # 워밍 실패해도 세션은 쓴다
            return self._session
