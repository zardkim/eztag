"""
메타데이터 검색 API.
GET  /api/metadata/search      - 통합 검색 (활성화된 provider 병렬 조회)
GET  /api/metadata/track/{id}  - 특정 트랙의 자동 검색 (제목+아티스트 쿼리)
POST /api/metadata/apply/{id}  - 검색 결과를 트랙에 적용 (파일+DB)
GET  /api/metadata/album-tracks - Spotify 앨범 트랙 목록
"""
import json
import logging
import time
import requests as _requests
from pathlib import Path
from typing import Optional, Literal, List
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Track
from app.core.auth import get_current_user
from app.core.config_store import get_config
from app.core.tag_writer import write_tags
from app.core.tag_writer import write_cover as _write_cover_fn
import app.core.cache as _cache
from app.core.metadata import spotify as sp_mod
from app.core.metadata import apple_music as am_mod
from app.core.metadata import apple_music_classical as amc_mod
from app.core.metadata import melon as ml_mod
from app.core.metadata import bugs as bg_mod
from app.core.metadata import discogs as dc_mod
from app.core.metadata import musicbrainz as mbz_mod
from app.core.metadata.normalize import normalize_result, normalize_results
from app.core.filename_parser import parse_filename_by_pattern
from app.core.metadata.matcher import find_best_match, normalize_search_query
from app.core.tag_reader import read_tags as _read_tags

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/metadata", tags=["metadata"])


# ── 헬퍼 ──────────────────────────────────────────────────────────────────

# 커버 이미지는 반드시 User-Agent 를 붙여 받는다.
# Discogs 이미지 CDN(i.discogs.com)은 UA 가 없으면 403 을 돌려준다 —
# requests 기본 UA 로는 커버가 조용히 안 붙었다.
_IMG_UA = "eztag/1.0 (+https://github.com/zardkim/eztag)"


def _fetch_image(url: str, timeout: int = 15):
    """커버 이미지를 받아 (bytes, content_type) 로 돌려준다."""
    import requests as _r
    resp = _r.get(url, headers={"User-Agent": _IMG_UA}, timeout=timeout, allow_redirects=True)
    resp.raise_for_status()
    ctype = (resp.headers.get("content-type") or "image/jpeg").split(";")[0].strip()
    if not ctype.startswith("image/"):
        raise ValueError(f"이미지가 아닌 응답: {ctype}")
    return resp.content, ctype


def _get_spotify_creds(db: Session) -> tuple[str, str]:
    return (
        get_config(db, "spotify_client_id") or "",
        get_config(db, "spotify_client_secret") or "",
    )


def _spotify_enabled(db: Session) -> bool:
    if get_config(db, "spotify_enabled") != "true":
        return False
    cid, secret = _get_spotify_creds(db)
    return bool(cid and secret)


# ── 엔드포인트 ────────────────────────────────────────────────────────────

@router.get("/search")
def search_metadata(
    q: str = Query(..., min_length=1),
    type: Literal["track", "album"] = Query("track"),
    provider: Optional[str] = Query(None, description="특정 provider만 (spotify/melon/bugs/apple_music). 없으면 전체"),
    limit: int = Query(5, ge=1, le=20),
    db: Session = Depends(get_db),
):
    """
    활성화된 메타데이터 provider로 검색.
    provider 파라미터 없으면 활성화된 전체를 병렬 조회 후 합산.
    """
    results = []

    # Spotify
    if (provider is None or provider == "spotify") and _spotify_enabled(db):
        cid, secret = _get_spotify_creds(db)
        try:
            if type == "track":
                items = sp_mod.search_tracks(q, cid, secret, limit)
            else:
                items = sp_mod.search_albums(q, cid, secret, limit)
            results.extend(normalize_results(items))
        except Exception as e:
            logger.warning(f"Spotify search error: {e}")

    # Apple Music
    if (provider is None or provider == "apple_music") and get_config(db, "apple_music_enabled") == "true":
        storefront = get_config(db, "apple_music_storefront") or "kr"
        if type == "track":
            results.extend(normalize_results(am_mod.search_tracks(q, storefront=storefront, limit=limit)))
        else:
            results.extend(normalize_results(am_mod.search_albums(q, storefront=storefront, limit=limit)))

    # Apple Music Classical
    if (provider is None or provider == "apple_music_classical") and get_config(db, "apple_music_classical_enabled") == "true":
        storefront = get_config(db, "apple_music_classical_storefront") or "us"
        if type == "track":
            results.extend(normalize_results(amc_mod.search_tracks(q, storefront=storefront, limit=limit)))
        else:
            results.extend(normalize_results(amc_mod.search_albums(q, storefront=storefront, limit=limit)))

    # Melon
    if (provider is None or provider == "melon") and get_config(db, "melon_enabled") == "true":
        if type == "track":
            results.extend(normalize_results(ml_mod.search_tracks(q)))
        else:
            results.extend(normalize_results(ml_mod.search_albums(q)))

    # Bugs (stub)
    if (provider is None or provider == "bugs") and get_config(db, "bugs_enabled") == "true":
        if type == "track":
            results.extend(normalize_results(bg_mod.search_tracks(q)))
        else:
            results.extend(normalize_results(bg_mod.search_albums(q)))

    # Discogs — 외국 앨범/재발매/기념반 카탈로그가 촘촘하다
    if (provider is None or provider == "discogs") and get_config(db, "discogs_enabled") == "true":
        token = get_config(db, "discogs_token") or ""
        try:
            if type == "track":
                results.extend(normalize_results(dc_mod.search_tracks(q, limit=limit, token=token)))
            else:
                results.extend(normalize_results(dc_mod.search_albums(q, limit=limit, token=token)))
        except Exception as e:
            logger.warning(f"Discogs search error: {e}")

    # MusicBrainz — 디스크 구성이 정확해 박스셋/합본에 강하다 (1초당 1회 제한)
    if (provider is None or provider == "musicbrainz") and get_config(db, "musicbrainz_enabled") == "true":
        try:
            if type == "track":
                results.extend(normalize_results(mbz_mod.search_tracks(q, limit=limit)))
            else:
                results.extend(normalize_results(mbz_mod.search_albums(q, limit=limit)))
        except Exception as e:
            logger.warning(f"MusicBrainz search error: {e}")

    return {"query": q, "type": type, "total": len(results), "results": results}


@router.get("/track/{track_id}")
def search_for_track(track_id: int, db: Session = Depends(get_db)):
    """
    DB에 있는 트랙 정보(제목+아티스트)로 자동 검색.
    프론트엔드에서 '메타데이터 검색' 버튼 클릭 시 호출.
    """
    track = db.query(Track).filter(Track.id == track_id).first()
    if not track:
        raise HTTPException(status_code=404, detail="Track not found")

    query = f"{track.title} {track.artist or ''}".strip()

    results = []

    if _spotify_enabled(db):
        cid, secret = _get_spotify_creds(db)
        try:
            results = sp_mod.search_tracks(query, cid, secret, limit=5)
        except Exception as e:
            logger.warning(f"Spotify search error: {e}")

    return {
        "track_id": track_id,
        "query": query,
        "results": results,
    }


@router.get("/album-tracks")
def get_album_tracks(
    spotify_album_id: Optional[str] = Query(None, description="Spotify 앨범 ID (하위 호환)"),
    provider_id: Optional[str] = Query(None, description="Provider 고유 앨범 ID"),
    provider: str = Query("spotify", description="메타데이터 소스 (spotify/bugs)"),
    db: Session = Depends(get_db),
):
    """앨범 ID로 트랙 목록 조회 (앨범 일괄 적용용)."""
    album_id = provider_id or spotify_album_id
    if not album_id:
        raise HTTPException(status_code=400, detail="provider_id 또는 spotify_album_id가 필요합니다")

    if provider == "bugs":
        if get_config(db, "bugs_enabled") != "true":
            raise HTTPException(status_code=503, detail="Bugs가 비활성화 상태입니다")
        result = bg_mod.get_album_tracks(album_id)
        return {
            "provider":    "bugs",
            "provider_id": album_id,
            "album":       normalize_result(result.get("album", {})),
            "tracks":      normalize_results(result.get("tracks", [])),
        }

    if provider == "discogs":
        if get_config(db, "discogs_enabled") != "true":
            raise HTTPException(status_code=503, detail="Discogs가 비활성화 상태입니다")
        result = dc_mod.get_album_tracks(album_id, token=get_config(db, "discogs_token") or "")
        return {
            "provider":    "discogs",
            "provider_id": album_id,
            "album":       normalize_result(result.get("album", {})),
            "tracks":      normalize_results(result.get("tracks", [])),
        }

    if provider == "musicbrainz":
        if get_config(db, "musicbrainz_enabled") != "true":
            raise HTTPException(status_code=503, detail="MusicBrainz가 비활성화 상태입니다")
        result = mbz_mod.get_album_tracks(album_id)
        return {
            "provider":    "musicbrainz",
            "provider_id": album_id,
            "album":       normalize_result(result.get("album", {})),
            "tracks":      normalize_results(result.get("tracks", [])),
        }

    if provider == "melon":
        if get_config(db, "melon_enabled") != "true":
            raise HTTPException(status_code=503, detail="Melon이 비활성화 상태입니다")
        result = ml_mod.get_album_tracks(album_id)
        return {
            "provider":    "melon",
            "provider_id": album_id,
            "album":       normalize_result(result.get("album", {})),
            "tracks":      normalize_results(result.get("tracks", [])),
        }

    if provider == "apple_music":
        if get_config(db, "apple_music_enabled") != "true":
            raise HTTPException(status_code=503, detail="Apple Music이 비활성화 상태입니다")
        storefront = get_config(db, "apple_music_storefront") or "kr"
        result = am_mod.get_album_tracks(album_id, storefront=storefront)
        return {
            "provider":    "apple_music",
            "provider_id": album_id,
            "album":       normalize_result(result.get("album", {})),
            "tracks":      normalize_results(result.get("tracks", [])),
        }

    if provider == "apple_music_classical":
        if get_config(db, "apple_music_classical_enabled") != "true":
            raise HTTPException(status_code=503, detail="Apple Music Classical이 비활성화 상태입니다")
        storefront = get_config(db, "apple_music_classical_storefront") or "us"
        result = amc_mod.get_album_tracks(album_id, storefront=storefront)
        return {
            "provider":    "apple_music_classical",
            "provider_id": album_id,
            "album":       normalize_result(result.get("album", {})),
            "tracks":      normalize_results(result.get("tracks", [])),
        }

    # 기본: Spotify
    if not _spotify_enabled(db):
        raise HTTPException(status_code=503, detail="Spotify가 비활성화 상태입니다")
    cid, secret = _get_spotify_creds(db)
    tracks = sp_mod.get_album_tracks(album_id, cid, secret)
    return {"provider": "spotify", "spotify_album_id": album_id, "tracks": tracks}


class ApplyMetaBody(BaseModel):
    title: Optional[str] = None
    artist: Optional[str] = None
    album_artist: Optional[str] = None
    album_title: Optional[str] = None
    track_no: Optional[int] = None
    disc_no: Optional[int] = None
    total_tracks: Optional[int] = None
    year: Optional[int] = None
    release_date: Optional[str] = None
    genre: Optional[str] = None
    label: Optional[str] = None
    cover_url: Optional[str] = None  # 커버 URL → 파일 임베드 + 앨범 covers 폴더 저장
    spotify_id: Optional[str] = None


@router.post("/apply/{track_id}")
def apply_metadata(track_id: int, body: ApplyMetaBody, db: Session = Depends(get_db)):
    """
    검색 결과를 트랙에 적용.
    1. 파일 태그 업데이트 (total_tracks, release_date, label 포함)
    2. DB 업데이트
    3. cover_url이 있으면 커버 다운로드 → 파일에 임베드 + 앨범 covers 폴더 저장
    """
    from app.core.tag_writer import write_cover as _write_cover
    track = db.query(Track).filter(Track.id == track_id).first()
    if not track:
        raise HTTPException(status_code=404, detail="Track not found")

    updates = body.model_dump(exclude_none=True, exclude={"cover_url", "spotify_id"})

    if updates:
        ok = write_tags(track.file_path, updates)
        if not ok:
            raise HTTPException(status_code=500, detail="파일 태그 저장 실패")
        for k, v in updates.items():
            if hasattr(track, k):
                setattr(track, k, v)

    # 단일 트랙 apply 시 커버도 함께 처리 (applyToMatchingTrack 단건용)
    if body.cover_url:
        try:
            import requests as _req
            from pathlib import Path as _Path
            img_data, content_type = _fetch_image(body.cover_url)
            # Front Cover(type 3)만 교체 (write_cover 내부에서 처리)
            ok = _write_cover(track.file_path, img_data, content_type, 3)
            if ok:
                track.has_cover = True
            else:
                logger.error(f"write_cover returned False for {track.file_path}")
                track.has_cover = False
            # 오디오 파일 폴더에 cover.jpg/cover.png 저장 (기존 파일 삭제 후)
            ext = "png" if "png" in content_type else "jpg"
            dir_path = _Path(track.file_path).parent
            for old_name in ("cover.jpg", "cover.png", "folder.jpg", "folder.png",
                             "front.jpg", "front.png", "back.jpg", "back.png"):
                try:
                    old_f = dir_path / old_name
                    if old_f.exists():
                        old_f.unlink()
                except Exception:
                    pass
            try:
                (dir_path / f"cover.{ext}").write_bytes(img_data)
            except Exception as e:
                logger.warning(f"Cover file save failed: {e}")
        except Exception as e:
            logger.error(f"Cover download/embed failed: {e}")

    db.commit()
    db.refresh(track)
    _cache.invalidate_for_file(track.file_path)
    return {"ok": True, "track_id": track_id, "has_cover": track.has_cover}


class ApplyByPathBody(BaseModel):
    path: str
    title: Optional[str] = None
    artist: Optional[str] = None
    album_artist: Optional[str] = None
    album_title: Optional[str] = None
    track_no: Optional[int] = None
    disc_no: Optional[int] = None
    total_tracks: Optional[int] = None
    year: Optional[int] = None
    release_date: Optional[str] = None
    genre: Optional[str] = None
    label: Optional[str] = None
    cover_url: Optional[str] = None


@router.post("/apply-by-path")
def apply_metadata_by_path(
    body: ApplyByPathBody,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    """파일 경로 기반으로 메타데이터 적용 (스캔 여부 무관)."""
    updates = body.model_dump(exclude_none=True, exclude={"path", "cover_url"})

    if updates:
        ok = write_tags(body.path, updates)
        if not ok:
            raise HTTPException(status_code=500, detail="파일 태그 저장 실패")

    track = db.query(Track).filter(Track.file_path == body.path).first()
    if track:
        for k, v in updates.items():
            if hasattr(track, k):
                setattr(track, k, v)
        db.commit()

    if body.cover_url:
        try:
            import requests as _req
            from pathlib import Path as _Path
            from app.core.tag_writer import write_cover as _write_cover
            img_data, content_type = _fetch_image(body.cover_url)
            ok = _write_cover(body.path, img_data, content_type, 3)
            if ok and track:
                track.has_cover = True
            ext = "png" if "png" in content_type else "jpg"
            dir_path = _Path(body.path).parent
            for old_name in ("cover.jpg", "cover.png", "folder.jpg", "folder.png",
                             "front.jpg", "front.png", "back.jpg", "back.png"):
                try:
                    old_f = dir_path / old_name
                    if old_f.exists():
                        old_f.unlink()
                except Exception:
                    pass
            try:
                (dir_path / f"cover.{ext}").write_bytes(img_data)
            except Exception as e:
                logger.warning(f"Cover file save failed: {e}")
        except Exception as e:
            logger.warning(f"Cover download/embed failed: {e}")

    if track:
        db.commit()
    _cache.invalidate_for_file(body.path)
    return {"ok": True, "path": body.path}


class ApplyAlbumCoverBody(BaseModel):
    album_id: int
    cover_url: str


@router.post("/apply-album-cover")
def apply_album_cover(
    body: ApplyAlbumCoverBody,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    """
    앨범 커버 URL을 한 번 다운로드해서:
    1. [최우선] covers 폴더에 저장 + album.cover_path 업데이트 (DB 커밋)
    2. 오디오 파일이 있는 폴더에 cover.jpg 저장
    3. 앨범 내 모든 트랙 오디오 파일에 커버 임베드
    """
    from app.core.tag_writer import write_cover as _write_cover
    from app.models import Album
    from pathlib import Path
    import requests as _req

    album = db.query(Album).filter(Album.id == body.album_id).first()
    if not album:
        raise HTTPException(status_code=404, detail="Album not found")

    # 커버 이미지 1회 다운로드
    try:
        img_data, content_type = _fetch_image(body.cover_url)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"커버 다운로드 실패: {e}")

    ext = "png" if "png" in content_type else "jpg"

    # 오디오 파일 폴더에 cover.jpg 저장 + 파일 임베드
    tracks = db.query(Track).filter(Track.album_id == body.album_id).all()
    embedded = 0
    saved_dirs: set = set()

    for track in tracks:
        # 오디오 폴더에 cover.jpg 저장 (폴더당 1회)
        track_dir = str(Path(track.file_path).parent)
        if track_dir not in saved_dirs:
            dir_path = Path(track_dir)
            for old_name in ("cover.jpg", "cover.png", "folder.jpg", "folder.png",
                             "front.jpg", "front.png", "back.jpg", "back.png"):
                try:
                    old_file = dir_path / old_name
                    if old_file.exists():
                        old_file.unlink()
                except Exception:
                    pass
            try:
                (dir_path / f"cover.{ext}").write_bytes(img_data)
                saved_dirs.add(track_dir)
            except Exception as e:
                logger.warning(f"cover.{ext} save failed at {track_dir}: {e}")

        # 오디오 파일에 커버 임베드 (Front Cover만 교체)
        try:
            ok = _write_cover(track.file_path, img_data, content_type, 3)
            if ok:
                track.has_cover = True
                embedded += 1
            else:
                logger.error(f"write_cover returned False for {track.file_path}")
            _cache.invalidate_for_file(track.file_path)
        except Exception as e:
            logger.error(f"Cover embed failed for {track.file_path}: {e}")

    db.commit()
    return {
        "ok": True,
        "album_id": body.album_id,
        "embedded": embedded,
        "total": len(tracks),
    }


# ── 파일명 자동태그 ────────────────────────────────────────────────────────

def _search_tracks_by_providers(q: str, providers: list, db: Session) -> list:
    """활성화된 provider에서 트랙 검색 후 결과 합산."""
    results = []
    if "spotify" in providers and _spotify_enabled(db):
        cid, secret = _get_spotify_creds(db)
        try:
            results.extend(normalize_results(sp_mod.search_tracks(q, cid, secret, limit=5)))
        except Exception as e:
            logger.warning(f"Spotify search error for '{q}': {e}")
    if "apple_music" in providers and get_config(db, "apple_music_enabled") == "true":
        try:
            sf = get_config(db, "apple_music_storefront") or "kr"
            results.extend(normalize_results(am_mod.search_tracks(q, storefront=sf, limit=5)))
        except Exception as e:
            logger.warning(f"Apple Music search error for '{q}': {e}")
    if "apple_music_classical" in providers and get_config(db, "apple_music_classical_enabled") == "true":
        try:
            sf = get_config(db, "apple_music_classical_storefront") or "us"
            results.extend(normalize_results(amc_mod.search_tracks(q, storefront=sf, limit=5)))
        except Exception as e:
            logger.warning(f"Apple Music Classical search error for '{q}': {e}")
    if "melon" in providers and get_config(db, "melon_enabled") == "true":
        try:
            results.extend(normalize_results(ml_mod.search_tracks(q)))
        except Exception as e:
            logger.warning(f"Melon search error for '{q}': {e}")
    if "bugs" in providers and get_config(db, "bugs_enabled") == "true":
        try:
            results.extend(normalize_results(bg_mod.search_tracks(q)))
        except Exception as e:
            logger.warning(f"Bugs search error for '{q}': {e}")
    if "discogs" in providers and get_config(db, "discogs_enabled") == "true":
        try:
            results.extend(normalize_results(dc_mod.search_tracks(q, limit=5, token=get_config(db, "discogs_token") or "")))
        except Exception as e:
            logger.warning(f"Discogs search error for '{q}': {e}")
    if "musicbrainz" in providers and get_config(db, "musicbrainz_enabled") == "true":
        try:
            results.extend(normalize_results(mbz_mod.search_tracks(q, limit=5)))
        except Exception as e:
            logger.warning(f"MusicBrainz search error for '{q}': {e}")
    return results


def _parsed_from_tags(tags: dict) -> dict:
    """파일에 이미 들어있는 태그로 검색용 parsed 딕셔너리를 만든다.

    멜론/벅스 등에서 받은 파일은 대개 title/artist 태그가 정확하다.
    파일명 패턴이 안 맞아 파싱이 실패해도 이걸로 검색할 수 있다.
    """
    out = {}
    if tags.get("title"):
        out["title"] = str(tags["title"]).strip()
    if tags.get("artist"):
        out["artist"] = str(tags["artist"]).strip()
    for k in ("track_no", "disc_no"):
        if tags.get(k):
            out[k] = tags[k]
    return out


_AUTO_TAG_WRITE_FIELDS = {
    "title", "artist", "album_artist", "album_title",
    "track_no", "disc_no", "total_tracks", "year", "release_date",
    "genre", "label",
}


class AutoTagByFilenameRequest(BaseModel):
    paths: List[str]
    pattern: str
    providers: List[str]
    match_threshold: float = 70.0

    # 커버 정책. 파일 단위 태깅은 트랙마다 앨범이 다를 수 있으므로(차트·컴필레이션)
    # 폴더 커버를 건드리지 않는 "embed"가 기본값이다.
    #   embed        : 파일에 임베드만
    #   embed+folder : 임베드 + 폴더 커버(cover.jpg)도 갱신 — 진짜 앨범 폴더용
    #   none         : 커버를 건드리지 않음
    covers: Literal["embed", "embed+folder", "none"] = "embed"

    # 검색어를 무엇에서 뽑을지.
    #   filename      : 파일명 파싱 결과만 (구버전 동작)
    #   tags          : 파일에 이미 있는 태그만
    #   tags_fallback : 파일명 우선, 파싱 실패 시 기존 태그로 폴백 (기본값)
    search_source: Literal["filename", "tags", "tags_fallback"] = "tags_fallback"

    # provider 요청 간 간격(ms). 100곡짜리 차트 폴더는 캐시가 거의 안 먹어
    # 검색이 곡 수만큼 발생한다. 차단을 피하려 기본으로 간격을 둔다.
    request_delay_ms: int = 400


class FileAutoTagResult(BaseModel):
    path: str
    filename: str
    parsed: dict
    status: str          # applied | no_match | parse_error | error
    matched_title: Optional[str] = None
    matched_artist: Optional[str] = None
    matched_album: Optional[str] = None
    matched_year: Optional[int] = None
    matched_genre: Optional[str] = None
    matched_provider: Optional[str] = None
    source: Optional[str] = None      # 검색어를 뽑은 곳 (filename | tags)
    original: Optional[dict] = None   # 되돌리기용 원본 태그
    error: Optional[str] = None


class RevertAutoTagRequest(BaseModel):
    items: List[dict]   # [{ path, original }]


@router.post("/auto-tag-by-filename")
def auto_tag_by_filename(
    body: AutoTagByFilenameRequest,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    """파일명 파싱 → provider 검색 → 매칭 → 태그 + 커버 자동 적용 (SSE 스트리밍)."""

    write_folder_cover = body.covers == "embed+folder"

    def _apply_cover(path_str: str, cover_url: str, track):
        """트랙에 커버를 임베드한다. 폴더 커버(cover.jpg)는 옵션일 때만 갱신.

        폴더 커버 갱신을 파일마다 하면, 트랙별 앨범이 다른 컴필레이션 폴더에서
        100개 트랙이 각자 폴더 커버를 지우고 다시 써 마지막 트랙 것만 남는다.
        그래서 기본값은 임베드만 한다.
        """
        try:
            img_data, content_type = _fetch_image(cover_url)
            _write_cover_fn(path_str, img_data, content_type, 3)
            if write_folder_cover:
                ext = "png" if "png" in content_type else "jpg"
                dir_path = Path(path_str).parent
                for old_name in ("cover.jpg", "cover.png", "folder.jpg", "folder.png"):
                    try:
                        old_f = dir_path / old_name
                        if old_f.exists():
                            old_f.unlink()
                    except Exception:
                        pass
                try:
                    (dir_path / f"cover.{ext}").write_bytes(img_data)
                except Exception as e:
                    logger.warning(f"Cover file save failed: {e}")
            if track:
                track.has_cover = True
        except Exception as e:
            logger.warning(f"Cover apply failed for {path_str}: {e}")

    def generate():
        total = len(body.paths)
        search_cache: dict = {}
        searched_any = False
        summary = {"applied": 0, "kept_existing": 0, "applied_parsed": 0, "parse_error": 0, "error": 0}

        for idx, path_str in enumerate(body.paths):
            p = Path(path_str)
            filename = p.stem
            result: FileAutoTagResult

            try:
                # 1. 검색어 소스 결정 (파일명 파싱 / 기존 태그 / 파싱 실패 시 태그 폴백)
                existing_tags = None

                def _tags():
                    """파일 태그를 1회만 읽어 재사용."""
                    nonlocal existing_tags
                    if existing_tags is None:
                        try:
                            existing_tags = _read_tags(path_str)
                        except Exception:
                            existing_tags = {}
                    return existing_tags

                parsed = None
                source = None

                from_name = None
                if body.search_source in ("filename", "tags_fallback"):
                    cand = parse_filename_by_pattern(filename, body.pattern)
                    if cand and cand.get("title"):
                        from_name = cand

                if body.search_source == "filename":
                    if from_name:
                        parsed, source = from_name, "filename"
                else:
                    from_tags = _parsed_from_tags(_tags())

                    if body.search_source == "tags":
                        if from_tags.get("title"):
                            parsed, source = from_tags, "tags"
                    else:
                        # tags_fallback — "제목이 있는가"만 보면 안 된다.
                        # 차트 폴더 파일명은 보통 "1-001 제목" 처럼 아티스트가 없는데,
                        # 파싱이 성공했다는 이유로 그걸 쓰면 아티스트 없는 약한 검색어가 된다.
                        # score_match 에서 아티스트는 30점이라 매칭 품질 차이가 크다.
                        # 그래서 아티스트까지 주는 쪽을 먼저 고른다.
                        if from_name and from_name.get("artist"):
                            parsed, source = from_name, "filename"
                        elif from_tags.get("title") and from_tags.get("artist"):
                            parsed, source = from_tags, "tags"
                        elif from_name:
                            parsed, source = from_name, "filename"
                        elif from_tags.get("title"):
                            parsed, source = from_tags, "tags"

                # 파일명에서 얻은 트랙/디스크 번호는 어느 소스를 쓰든 보존한다
                if parsed is not None and from_name:
                    for k in ("track_no", "disc_no"):
                        if from_name.get(k) and not parsed.get(k):
                            parsed[k] = from_name[k]

                if parsed is None:
                    # 파일명도 태그도 제목을 못 얻음 — 검색할 근거가 없다
                    result = FileAutoTagResult(
                        path=path_str, filename=filename, parsed={},
                        status="parse_error",
                        error="파일명 패턴 불일치 · 기존 태그에도 제목 없음",
                    )
                    summary["parse_error"] = summary.get("parse_error", 0) + 1
                    yield f"data: {json.dumps({'type': 'progress', 'current': idx + 1, 'total': total, 'filename': filename, 'item': result.model_dump()})}\n\n"
                    continue

                # 2. 검색 쿼리 구성 (특수문자 정규화 후 검색)
                q_parts = []
                if parsed.get("artist"):
                    q_parts.append(normalize_search_query(parsed["artist"]))
                q_parts.append(normalize_search_query(parsed["title"]))
                query = " ".join(q_parts)

                # 3. 검색 (캐시 활용)
                cache_key = query.lower()
                if cache_key not in search_cache:
                    # 실제 외부 요청이 나갈 때만 간격을 둔다 (캐시 히트는 대기 없음).
                    # 차트 폴더는 곡이 전부 달라 캐시 효과가 거의 없으므로 이 간격이 실제로 적용된다.
                    if searched_any and body.request_delay_ms > 0:
                        time.sleep(body.request_delay_ms / 1000.0)
                    search_cache[cache_key] = _search_tracks_by_providers(query, body.providers, db)
                    searched_any = True
                candidates = search_cache[cache_key]

                # 4. 로컬 파일 재생시간 + Track 레코드
                track = db.query(Track).filter(Track.file_path == path_str).first()
                local_duration = track.duration if track else None

                # 5. 최적 매칭 선택
                best = None
                if candidates:
                    best, _ = find_best_match(parsed, candidates, local_duration, body.match_threshold)

                if best is None:
                    # ── 미매칭: 기존 태그 유지 또는 파싱값 적용 ──
                    existing = _tags()

                    if existing.get("title"):
                        # 기존 태그가 있으면 그대로 유지 (파일 미수정)
                        if track:
                            track.auto_tag_status = "no_match"
                            db.commit()
                        _cache.invalidate_for_file(path_str)
                        result = FileAutoTagResult(
                            path=path_str, filename=filename, parsed=parsed,
                            status="kept_existing", source=source,
                            matched_title=existing.get("title"),
                            matched_artist=existing.get("artist"),
                            matched_album=existing.get("album_title"),
                            matched_year=existing.get("year"),
                            matched_genre=existing.get("genre"),
                        )
                        summary["kept_existing"] = summary.get("kept_existing", 0) + 1
                    else:
                        # 기존 태그 없음 → 파싱값으로 태그 쓰기
                        parse_updates = {}
                        field_map = {
                            "title": "title", "artist": "artist",
                            "track_no": "track_no", "disc_no": "disc_no",
                            "year": "year",
                        }
                        for src, dst in field_map.items():
                            if parsed.get(src):
                                parse_updates[dst] = parsed[src]
                        if parse_updates:
                            write_tags(path_str, parse_updates)
                        if track:
                            for k, v in parse_updates.items():
                                if hasattr(track, k):
                                    setattr(track, k, v)
                            track.auto_tag_status = "no_match"
                            db.commit()
                        _cache.invalidate_for_file(path_str)
                        result = FileAutoTagResult(
                            path=path_str, filename=filename, parsed=parsed,
                            status="applied_parsed", source=source,
                            matched_title=parsed.get("title"),
                            matched_artist=parsed.get("artist"),
                        )
                        summary["applied_parsed"] = summary.get("applied_parsed", 0) + 1

                    yield f"data: {json.dumps({'type': 'progress', 'current': idx + 1, 'total': total, 'filename': filename, 'item': result.model_dump()})}\n\n"
                    continue

                # 6. 원본 태그 백업 (되돌리기용)
                original_tags = _tags()
                original = {k: original_tags.get(k) for k in _AUTO_TAG_WRITE_FIELDS}

                # 7. 적용할 태그 구성
                updates = {k: v for k, v in best.items() if k in _AUTO_TAG_WRITE_FIELDS and v is not None}
                if parsed.get("track_no"):
                    updates["track_no"] = parsed["track_no"]
                if parsed.get("disc_no"):
                    updates["disc_no"] = parsed["disc_no"]

                if updates:
                    ok = write_tags(path_str, updates)
                    if not ok:
                        result = FileAutoTagResult(
                            path=path_str, filename=filename, parsed=parsed,
                            status="error", error="태그 쓰기 실패",
                        )
                        summary["error"] = summary.get("error", 0) + 1
                        yield f"data: {json.dumps({'type': 'progress', 'current': idx + 1, 'total': total, 'filename': filename, 'item': result.model_dump()})}\n\n"
                        continue

                if track:
                    for k, v in updates.items():
                        if hasattr(track, k):
                            setattr(track, k, v)
                    track.auto_tag_status = "ok"
                    db.commit()

                # 8. 커버 적용 (covers 정책에 따름)
                if body.covers != "none" and best.get("cover_url"):
                    _apply_cover(path_str, best["cover_url"], track)
                    if track:
                        db.commit()

                _cache.invalidate_for_file(path_str)
                result = FileAutoTagResult(
                    path=path_str, filename=filename, parsed=parsed,
                    status="applied", source=source,
                    matched_title=best.get("title"),
                    matched_artist=best.get("artist"),
                    matched_album=best.get("album_title"),
                    matched_year=best.get("year"),
                    matched_genre=best.get("genre"),
                    matched_provider=best.get("provider"),
                    original=original,
                )
                summary["applied"] = summary.get("applied", 0) + 1

            except Exception as e:
                logger.error(f"auto_tag_by_filename error for {path_str}: {e}")
                result = FileAutoTagResult(
                    path=path_str, filename=filename, parsed={},
                    status="error", error=str(e),
                )
                summary["error"] = summary.get("error", 0) + 1

            yield f"data: {json.dumps({'type': 'progress', 'current': idx + 1, 'total': total, 'filename': filename, 'item': result.model_dump()})}\n\n"

        yield f"data: {json.dumps({'type': 'done', 'summary': summary})}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")


@router.post("/revert-auto-tag")
def revert_auto_tag(
    body: RevertAutoTagRequest,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    """파일명 자동태그 되돌리기 — original 태그 값으로 복원."""
    reverted = 0
    failed = 0
    for item in body.items:
        path_str = item.get("path")
        original = item.get("original") or {}
        if not path_str or not original:
            continue
        try:
            # None 값 제외 후 복원
            restore = {k: v for k, v in original.items() if v is not None}
            if restore:
                write_tags(path_str, restore)
            # DB 복원
            track = db.query(Track).filter(Track.file_path == path_str).first()
            if track:
                for k, v in original.items():
                    if hasattr(track, k):
                        setattr(track, k, v)
                db.commit()
            _cache.invalidate_for_file(path_str)
            reverted += 1
        except Exception as e:
            logger.error(f"revert_auto_tag error for {path_str}: {e}")
            failed += 1
    return {"ok": True, "reverted": reverted, "failed": failed}
