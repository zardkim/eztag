"""음원 태그 읽기 — **onetag 어댑터.**

태그 해석은 `onetag` 이 한다 (https://gitea.nurilab.pe.kr/nuricom/onetag).
여기 남는 것은 **eztag 의 사정**뿐이다:

- 호출부가 쓰는 시그니처 유지 — `read_tags` 는 예외를 던지지 않고 `None` 으로
  채운 dict 를 돌려준다. 17곳이 그 모양에 기대고 있다
- 파일시스템 값 (`file_format` · `file_size` · `modified_time`) — 태그가 아니다
- 다중값을 `", "` 로 이어 **한 필드 한 문자열**로 (DB 와 화면이 그 모양을 쓴다)
- APIC 타입의 한글 라벨 19종 — 화면 문구

컨테이너별 필드 매핑·별칭·짝 태그·기계용 프레임 판정은 전부 라이브러리에 있다.
"""
import logging
from pathlib import Path
from typing import Optional, Tuple

import onetag
from onetag import FRONT_COVER, MULTI_FIELDS, OneTagError

logger = logging.getLogger(__name__)

# 한 필드에 값이 여럿일 때 잇는 구분자.
# provider 계약(docs/metadata-providers.md §2)이 "복수는 ', ' 로 연결" 이므로 맞춘다.
_MULTI_SEP = ", "

# 값이 여러 개일 수 있고, 이어붙이는 것이 자연스러운 필드.
# **onetag 의 분류를 그대로 쓴다** — 두 곳에 적으면 어긋난다.
_MULTI_FIELDS = MULTI_FIELDS

#: APIC / FLAC picture 타입의 한글 라벨. 화면 문구라 eztag 에 남는다.
APIC_TYPES = {
    0: "기타", 1: "파일 아이콘", 2: "아이콘", 3: "앞면 커버",
    4: "뒷면 커버", 5: "리플렛", 6: "미디어", 7: "리드 아티스트",
    8: "아티스트", 9: "지휘자", 10: "밴드", 11: "작곡가",
    12: "작사가", 13: "녹음 장소", 14: "공연 중",
    15: "화면 캡처", 16: "컬러 피쉬", 17: "삽화",
    18: "밴드 로고타입", 19: "스튜디오 로고타입",
}

#: `read_tags` 가 돌려주는 태그 키. onetag 의 `total_discs` 는 eztag 가 쓰지
#: 않으므로 뺀다(DB·스키마에 자리가 없다).
_TAG_KEYS = (
    "title", "artist", "album_artist", "album_title",
    "track_no", "total_tracks", "disc_no", "year", "release_date",
    "genre", "label", "isrc", "comment", "lyrics",
)


def _empty_result(path: Path, ext: str) -> dict:
    """못 읽었을 때도 돌려주는 모양. 예전과 키가 같다."""
    result = {k: None for k in _TAG_KEYS}
    result.update({
        "duration": None,
        "bitrate": None,
        "sample_rate": None,
        "tag_version": None,
        "file_format": ext,
        "file_size": path.stat().st_size if path.exists() else None,
        "modified_time": path.stat().st_mtime if path.exists() else None,
        "has_cover": False,
        "has_lyrics": False,
    })
    return result


def read_tags(file_path: str) -> dict:
    """태그를 읽어 정규화된 dict 로.

    **예외를 던지지 않는다** — 못 읽으면 `None` 으로 채운 dict 가 나온다.
    (그래서 깨진 파일이 "태그 없음"으로 보인다. 4단계에서 고칠 몫이다.)
    """
    path = Path(file_path)
    ext = path.suffix.lower().lstrip(".")
    result = _empty_result(path, ext)

    try:
        res = onetag.read(file_path)
    except OneTagError as e:
        logger.debug("[tag_reader] %s: %s", file_path, e)
        return result
    except Exception as e:                      # 라이브러리가 예상 못 한 것
        logger.warning("[tag_reader] 읽기 실패 %s: %s", file_path, e)
        return result

    flat = res.tags.flat(_MULTI_SEP)
    for key in _TAG_KEYS:
        result[key] = flat.get(key)
    result["duration"] = res.audio.duration
    result["bitrate"] = res.audio.bitrate
    result["sample_rate"] = res.audio.sample_rate
    result["tag_version"] = res.audio.tag_version
    result["has_cover"] = res.has_cover
    result["has_lyrics"] = res.has_lyrics
    return result


def list_covers(file_path: str) -> list:
    """파일에 내장된 모든 커버 정보 목록. (width · height · size_bytes 포함)"""
    try:
        infos = onetag.list_covers(file_path, dimensions=True)
    except OneTagError as e:
        logger.debug("[tag_reader] 커버 목록 %s: %s", file_path, e)
        return []
    except Exception as e:
        logger.warning("[tag_reader] 커버 목록 실패 %s: %s", file_path, e)
        return []
    return [{
        "index": c.index,
        "type_id": c.type,
        "type_name": APIC_TYPES.get(c.type, f"타입 {c.type}"),
        "mime": c.mime or "image/jpeg",
        # Pillow 가 없거나 디코딩에 실패하면 onetag 은 None 을 준다.
        # 화면이 숫자를 기대하므로 0 으로 맞춘다 (예전 동작).
        "width": c.width or 0,
        "height": c.height or 0,
        "size_bytes": c.size_bytes,
    } for c in infos]


def extract_cover_at(file_path: str, index: int = 0) -> Optional[Tuple[bytes, str]]:
    """`index` 번째 커버를 (bytes, mime) 로. 없으면 None."""
    try:
        cover = onetag.read_cover(file_path, index)
    except OneTagError as e:
        logger.debug("[tag_reader] 커버 추출 %s[%d]: %s", file_path, index, e)
        return None
    except Exception as e:
        logger.warning("[tag_reader] 커버 추출 실패 %s[%d]: %s", file_path, index, e)
        return None
    if cover is None:
        return None
    return (cover.data, cover.mime or "image/jpeg")


def extract_cover(file_path: str) -> Optional[Tuple[bytes, str]]:
    """대표 커버 한 장 — **앞면 커버(타입 3)를 먼저 고른다.**

    예전에는 mutagen 이 파일에서 읽은 순서로 첫 장을 집었다. 앞면·뒷면이 함께
    들어 있는 MP3 에서 **뒷면 커버가 나왔다**(`onetag` 의 `covers.mp3` 픽스처로
    확인). 정렬 순서로 바꿔도 키가 `APIC:<desc>` 라 결국 설명 문자열 순이라
    같은 문제가 남는다 — 그래서 **타입으로** 고른다.

    앞면이 없으면 첫 장으로 떨어진다. 크기 계산(Pillow)은 하지 않는다 —
    목록만 필요하다.
    """
    index = 0
    try:
        for info in onetag.list_covers(file_path):
            if info.type == FRONT_COVER:
                index = info.index
                break
    except OneTagError:
        return None
    except Exception as e:
        logger.warning("[tag_reader] 커버 목록 실패 %s: %s", file_path, e)
        return None
    return extract_cover_at(file_path, index)
