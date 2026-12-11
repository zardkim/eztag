"""provider 응답을 공통 계약으로 맞추는 경계 함수.

provider 모듈마다 조금씩 다른 표기를 호출부가 각자 흡수하고 있었다.
여기 한 곳에서 맞춰 두면 /search·/album-tracks·배치 검색이 provider 를
구분하지 않고 같은 모양의 결과를 다룬다.

맞추는 것
  source      → provider      Spotify 만 'source' 를 쓴다
  spotify_id  → provider_id   Spotify 는 provider_id 가 없다
  genres(list)→ genre(str)    Spotify 앨범만 리스트로 준다
  "" / []     → None          빈 값 표기를 통일 (MusicBrainz 의 genre 등)

바꾸지 않는 것: provider 고유 필드(apple_url, barcode, work_name …)는 그대로 둔다.
"""
from typing import Any

# 빈 문자열을 None 으로 바꿀 문자열 필드
_STR_FIELDS = (
    "title", "artist", "album_artist", "album_title", "album_type",
    "genre", "label", "isrc", "release_date", "cover_url", "country",
    "barcode", "format", "work_name", "movement_name",
)


def normalize_result(item: dict) -> dict:
    """provider 응답 한 건을 공통 계약으로 맞춘다. 원본은 건드리지 않는다."""
    if not isinstance(item, dict):
        return item
    r = dict(item)

    # provider 식별자
    if not r.get("provider") and r.get("source"):
        r["provider"] = r["source"]
    if not r.get("provider_id") and r.get("spotify_id"):
        r["provider_id"] = str(r["spotify_id"])
    if r.get("provider_id") is not None:
        r["provider_id"] = str(r["provider_id"])

    # genres(list) → genre(str). 이미 genre 가 있으면 그대로 둔다.
    # 변환 후 genres 는 지운다 — 같은 뜻의 키가 둘이면 호출부가 어느 쪽을 볼지 갈린다.
    if "genres" in r:
        g = r.pop("genres")
        if not r.get("genre") and isinstance(g, (list, tuple)) and g:
            r["genre"] = ", ".join(str(x) for x in g if x)

    # 빈 값 표기 통일
    for k in _STR_FIELDS:
        v = r.get(k)
        if isinstance(v, str) and not v.strip():
            r[k] = None

    return r


def normalize_results(items: Any) -> list:
    """리스트 통째로 정규화."""
    if not items:
        return []
    return [normalize_result(x) for x in items]
