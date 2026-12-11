"""provider 레지스트리 — 어떤 provider 가 있고 어떻게 부르는지를 한 곳에 모은다.

예전에는 같은 7개 분기가 /search · /album-tracks · 배치 검색 세 곳에 각각
if-체인으로 적혀 있었다(합 220줄 남짓). provider 를 추가하면 세 곳을 같이
고쳐야 했고, 한 곳을 빠뜨리면 그 경로에서만 조용히 빠졌다.

여기 표에 한 줄 추가하면 세 경로가 함께 따라온다.

provider 별로 다른 것은 네 가지뿐이라 그것만 선언한다.
  config_key   활성화 설정 키
  needs        이 설정값이 모두 채워져야 활성 (Spotify 의 Client ID/Secret)
  search_args  검색 함수에 넘길 인자 (모듈마다 시그니처가 다르다)
  detail_args  get_album_tracks 에 넘길 인자
"""
import logging
from dataclasses import dataclass
from typing import Any, Callable, Optional

from sqlalchemy.orm import Session

from app.core.config_store import get_config
from app.core.metadata import apple_music as _am
from app.core.metadata import apple_music_classical as _amc
from app.core.metadata import bugs as _bugs
from app.core.metadata import discogs as _discogs
from app.core.metadata import melon as _melon
from app.core.metadata import musicbrainz as _mbz
from app.core.metadata import spotify as _spotify
from app.core.metadata.normalize import normalize_result, normalize_results

logger = logging.getLogger(__name__)

ArgsFn = Callable[[Session, int], tuple]


def _no_args(db: Session, limit: int) -> tuple:
    return (), {}


@dataclass(frozen=True)
class ProviderSpec:
    key: str
    label: str
    module: Any
    config_key: str
    needs: tuple = ()
    search_args: ArgsFn = _no_args
    detail_args: Callable[[Session], tuple] = lambda db: ((), {})


def _spotify_creds(db: Session) -> tuple[str, str]:
    return (get_config(db, "spotify_client_id") or "",
            get_config(db, "spotify_client_secret") or "")


def _storefront(db: Session, key: str, default: str) -> str:
    return get_config(db, key) or default


PROVIDERS: tuple[ProviderSpec, ...] = (
    ProviderSpec(
        key="spotify", label="Spotify", module=_spotify,
        config_key="spotify_enabled",
        needs=("spotify_client_id", "spotify_client_secret"),
        search_args=lambda db, limit: ((*_spotify_creds(db), limit), {}),
        detail_args=lambda db: (_spotify_creds(db), {}),
    ),
    ProviderSpec(
        key="apple_music", label="Apple Music", module=_am,
        config_key="apple_music_enabled",
        search_args=lambda db, limit: ((), {
            "storefront": _storefront(db, "apple_music_storefront", "kr"), "limit": limit}),
        detail_args=lambda db: ((), {
            "storefront": _storefront(db, "apple_music_storefront", "kr")}),
    ),
    ProviderSpec(
        key="apple_music_classical", label="Apple Music Classical", module=_amc,
        config_key="apple_music_classical_enabled",
        search_args=lambda db, limit: ((), {
            "storefront": _storefront(db, "apple_music_classical_storefront", "us"), "limit": limit}),
        detail_args=lambda db: ((), {
            "storefront": _storefront(db, "apple_music_classical_storefront", "us")}),
    ),
    # Melon·Bugs 의 검색 함수는 limit 을 받지 않는다 (사이트가 주는 만큼 가져온다)
    ProviderSpec(key="melon", label="Melon", module=_melon,
                 config_key="melon_enabled"),
    ProviderSpec(key="bugs", label="Bugs", module=_bugs,
                 config_key="bugs_enabled"),
    ProviderSpec(
        key="discogs", label="Discogs", module=_discogs,
        config_key="discogs_enabled",
        search_args=lambda db, limit: ((), {
            "limit": limit, "token": get_config(db, "discogs_token") or ""}),
        detail_args=lambda db: ((), {"token": get_config(db, "discogs_token") or ""}),
    ),
    ProviderSpec(
        key="musicbrainz", label="MusicBrainz", module=_mbz,
        config_key="musicbrainz_enabled",
        search_args=lambda db, limit: ((), {"limit": limit}),
    ),
)

BY_KEY = {p.key: p for p in PROVIDERS}


def is_enabled(spec: ProviderSpec, db: Session) -> bool:
    """활성화 설정 + 필수 설정값이 모두 있어야 쓸 수 있다.

    get_config 는 값이 없으면 config_store.DEFAULTS 로 폴백한다.
    provider 키는 모두 DEFAULTS 에 있으므로 여기서 기본값을 또 정하지 않는다.
    """
    if get_config(db, spec.config_key) != "true":
        return False
    return all(get_config(db, k) for k in spec.needs)


def active(db: Session, only: Optional[str] = None,
           allowed: Optional[list] = None) -> list:
    """쓸 수 있는 provider 목록. only 는 단일 지정, allowed 는 화이트리스트."""
    out = []
    for spec in PROVIDERS:
        if only is not None and spec.key != only:
            continue
        if allowed is not None and spec.key not in allowed:
            continue
        if is_enabled(spec, db):
            out.append(spec)
    return out


def search(spec: ProviderSpec, db: Session, q: str, kind: str, limit: int) -> list:
    """한 provider 로 검색. 실패해도 예외를 밖으로 내지 않는다.

    예전에는 HTML 파싱 provider 4곳에 try/except 가 없어, 사이트 한 곳이
    바뀌면 **검색 전체가 500** 으로 떨어졌다. 여기서 일괄로 감싼다.
    """
    fn = spec.module.search_tracks if kind == "track" else spec.module.search_albums
    args, kwargs = spec.search_args(db, limit)
    try:
        return normalize_results(fn(q, *args, **kwargs))
    except Exception as e:
        logger.warning("[%s] search 실패 (q=%r): %s", spec.key, q, e)
        return []


def album_tracks(spec: ProviderSpec, db: Session, album_id: str) -> dict:
    """앨범 상세. 반환 모양을 provider 와 무관하게 맞춘다."""
    args, kwargs = spec.detail_args(db)
    result = spec.module.get_album_tracks(album_id, *args, **kwargs)
    # Spotify 만 트랙 리스트를 바로 돌려준다 — 나머지와 모양을 맞춘다
    if isinstance(result, list):
        result = {"album": {}, "tracks": result}
    return {
        "provider":    spec.key,
        "provider_id": album_id,
        "album":       normalize_result(result.get("album", {}) or {}),
        "tracks":      normalize_results(result.get("tracks", []) or []),
    }

def describe(db: Session) -> list:
    """프런트에 줄 provider 목록.

    예전에는 프런트가 이 목록과 활성 판정을 각자 들고 있었다(3곳). 백엔드
    규칙과 어긋나면 "목록에는 뜨는데 고르면 결과가 빈" 상태가 됐다.
    판정은 여기 한 곳에서만 한다. 프런트는 로고·색만 갖는다.

    needs_keys  이 provider 가 요구하는 설정 키 (없으면 쓸 수 없다)
    has_keys    그 키가 실제로 채워져 있는가
    """
    out = []
    for spec in PROVIDERS:
        out.append({
            "key":        spec.key,
            "label":      spec.label,
            "enabled":    is_enabled(spec, db),
            "configured": get_config(db, spec.config_key) == "true",
            "needs_keys": list(spec.needs),
            "has_keys":   all(bool(get_config(db, k)) for k in spec.needs),
        })
    return out
