"""음원 태그 쓰기 — **onetag 어댑터.**

태그를 만드는 일은 `onetag` 이 한다. 여기 남는 것은 **eztag 의 사정**뿐이다:

- 호출부가 쓰는 시그니처 유지 — `True`/`False` 를 돌려주고 예외를 삼킨다
- 커버 1200px 리사이즈 (크기 정책은 쓰는 쪽의 몫이다)
- **빈 문자열의 뜻** — eztag 는 예전부터 `""` 를 "지우라"로 써 왔다 (아래)
- 다중값 되돌리기 방어 (`_skip_untouched_multi`)
- 호출부가 섞어 보내는 모르는 키 거르기 — `onetag.write()` 는 그걸
  `ValueError` 로 거부하는데, 그건 `OneTagError` 가 **아니다**
"""
import logging
from pathlib import Path

import onetag
from onetag import ALL_FIELDS, FRONT_COVER, MP4, OneTagError, UnsupportedFormat

logger = logging.getLogger(__name__)

#: 빈 문자열(`""`)을 **지우라**로 읽는 필드.
#:
#: eztag 는 예전부터 `""` 를 빈 프레임으로 써서 값을 지웠다. `onetag.write()` 는
#: 빈 값을 **건너뛰므로**(= 값을 지킨다) 뜻을 유지하려면 여기서 `clear` 로 옮긴다.
#: 숫자·날짜는 예전에도 `""` 가 아무 일도 안 했으므로 옮기지 않는다 — 옮기면
#: 없던 삭제가 생긴다.
_EMPTY_MEANS_CLEAR = frozenset({
    "title", "artist", "album_artist", "album_title",
    "genre", "label", "isrc", "comment", "lyrics",
})


def _resize_cover(image_bytes: bytes, mime_type: str, max_size: int = 1200) -> tuple:
    """최대 max_size×max_size 로 줄인다. **(bytes, mime) 는 항상 서로 맞는다.**

    예전에는 두 가지가 어긋났다.
    1. 줄일 필요가 없어도 **늘 다시 인코딩**해서, 멀쩡한 JPEG 의 화질이
       커버를 넣을 때마다 한 번씩 깎였다.
    2. webp·gif·`application/octet-stream` 을 받으면 **PNG 바이트를 만들면서
       mime 은 받은 값 그대로** 돌려줬다 — 파일에는 `image/webp` 라고 적힌
       PNG 가 박혔다.
    """
    try:
        import io

        from PIL import Image
        img = Image.open(io.BytesIO(image_bytes))

        mime = (mime_type or "").lower()
        if "png" in mime:
            fmt, out_mime = "PNG", "image/png"
        elif "jpeg" in mime or "jpg" in mime:
            fmt, out_mime = "JPEG", "image/jpeg"
        else:
            # 플레이어가 못 읽는 포맷은 받은 그대로 두지 않는다. 알파가 있으면
            # PNG, 없으면 JPEG — 어느 쪽이든 mime 을 바이트에 맞춰 돌려준다.
            fmt, out_mime = (("PNG", "image/png") if img.mode in ("RGBA", "LA", "P")
                             else ("JPEG", "image/jpeg"))

        small_enough = img.width <= max_size and img.height <= max_size
        if small_enough and (img.format or "").upper() == fmt:
            return image_bytes, out_mime        # 다시 인코딩할 이유가 없다

        if not small_enough:
            img.thumbnail((max_size, max_size), Image.LANCZOS)
        if fmt == "JPEG" and img.mode not in ("RGB", "L"):
            img = img.convert("RGB")

        output = io.BytesIO()
        img.save(output, format=fmt, quality=92)
        return output.getvalue(), out_mime
    except Exception as e:
        logger.warning(f"[tag_writer] could not resize cover: {e}")
        return image_bytes, mime_type


def write_cover(file_path: str, image_bytes: bytes, mime_type: str, cover_type: int = 3) -> bool:
    """오디오 파일에 커버아트를 임베드. **같은 타입만 교체**하고 다른 타입은 남긴다."""
    try:
        image_bytes, mime_type = _resize_cover(image_bytes, mime_type)
        # desc 는 주지 않는다 — 라이브러리가 타입마다 다른 이름을 붙인다.
        # ID3 는 `APIC:<desc>` 가 키라서, 전부 "Cover" 로 주면 뒷면이 앞면을 덮는다.
        onetag.write_cover(file_path, image_bytes, mime_type, cover_type)
        return True
    except Exception as e:
        logger.error(f"[tag_writer] Error writing cover {file_path}: {e}")
        return False


def supports_cover_type(file_path: str, cover_type: int) -> bool:
    """이 파일에 이 커버 타입을 넣을 수 있나. **쓰기 전에** 물어본다.

    MP4 의 `covr` 에는 타입 칸이 없다 — 뒷면을 넣으면 앨범 커버 자리를 차지하고
    되읽으면 다시 앞면으로 보인다. 라이브러리가 거부하므로, 호출부는 이걸 미리
    물어서 "실패"가 아니라 **왜 안 되는지**를 사용자에게 말할 수 있다.
    """
    if cover_type == FRONT_COVER:
        return True
    return onetag.container_for_extension(file_path) != MP4


def remove_cover(file_path: str) -> bool:
    """오디오 파일에서 모든 커버아트를 제거."""
    try:
        onetag.remove_cover(file_path)
        return True
    except Exception as e:
        logger.error(f"[tag_writer] Error removing cover {file_path}: {e}")
        return False


def write_tags(file_path: str, updates: dict, clear_fields: list = None) -> bool:
    """
    Write tags to an audio file.
    updates: dict with keys matching TrackUpdate fields.
    clear_fields: list of field names to explicitly clear/delete.
    Returns True on success.

    주지 않은 필드는 손대지 않는다. 번호/총수나 연도/발매일처럼 한 태그에 둘이
    같이 적히는 값은 파일에서 읽어와 합쳐 쓴다 (`onetag` 이 한다).
    """
    clear = {f for f in (clear_fields or []) if f in ALL_FIELDS}

    try:
        # 다중값을 가진 필드를 건드리지 않았으면 다시 쓰지 않는다 (아래 설명 참고)
        given = _skip_untouched_multi(file_path, updates or {})

        changes = {}
        for key, val in given.items():
            if key not in ALL_FIELDS or val is None:
                continue                    # 모르는 키·None 은 예전에도 무시했다
            if isinstance(val, str) and not val.strip():
                if key in _EMPTY_MEANS_CLEAR:
                    clear.add(key)
                continue                    # 숫자·날짜의 "" 는 아무 일도 안 한다
            changes[key] = val

        onetag.write(file_path, changes, clear=clear)
        return True

    except UnsupportedFormat:
        # ape·wv·dsf·wma 등 — AUDIO_EXTS 에는 있지만 태그 컨테이너가 없는 포맷.
        ext = Path(file_path).suffix.lower().lstrip(".")
        logger.warning("[tag_writer] 태그 쓰기를 지원하지 않는 포맷: .%s", ext)
        return False
    except Exception as e:
        logger.error(f"[tag_writer] Error writing {file_path}: {e}")
        return False


def _skip_untouched_multi(file_path: str, updates: dict) -> dict:
    """값이 여럿인 필드를 **건드리지 않았으면** 다시 쓰지 않는다.

    리더는 artist=['IU','G-DRAGON','수지'] 를 "IU, G-DRAGON, 수지" 로 이어서 준다.
    화면은 저장할 때 그 문자열을 그대로 되돌려 보내는데, 라이터는 값 하나로 쓰므로
    **연도만 고쳐도 아티스트가 값 하나로 납작해진다.**

    들어온 값이 파일의 현재 값을 이은 것과 똑같으면 사용자가 그 필드를 건드리지
    않았다는 뜻이므로 updates 에서 빼서 파일의 다중값 구조를 그대로 둔다.
    다르면 사용자가 고친 것이므로 평소대로 값 하나로 쓴다.

    ", " 로 다시 쪼개지는 않는다 — "Earth, Wind & Fire" 같은 이름을 세 개로
    찢게 되고, 그건 지금 고치려는 버그보다 나쁘다.
    """
    from app.core.tag_reader import _MULTI_FIELDS, _MULTI_SEP

    candidates = [k for k in _MULTI_FIELDS
                  if isinstance(updates.get(k), str) and _MULTI_SEP in updates[k]]
    if not candidates:
        return updates          # 흔한 경우 — 파일을 한 번 더 열지 않는다

    try:
        from app.core.tag_reader import read_tags
        current = read_tags(file_path)
    except Exception:
        return updates

    out = dict(updates)
    for k in candidates:
        if current.get(k) == out[k]:
            del out[k]
    return out
