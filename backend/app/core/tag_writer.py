"""
Write audio metadata using mutagen.
Supports: MP3, FLAC, M4A (AAC), OGG Vorbis
"""
import logging
from pathlib import Path
from typing import Optional
from mutagen import File as MutagenFile
from mutagen.id3 import TIT2, TPE1, TPE2, TALB, TCON, TRCK, TPOS, TDRC, USLT, TPUB, COMM, TSRC
from mutagen.flac import FLAC
from mutagen.mp4 import MP4, MP4FreeForm, AtomDataType
from mutagen.oggvorbis import OggVorbis

from app.core.audio_formats import ID3_EXTS, FLAC_EXTS, VORBIS_EXTS, MP4_EXTS
# 기계가 넣어둔 COMM·USLT 를 가려내는 기준은 리더에 한 벌만 둔다.
from app.core.tag_reader import is_user_frame

logger = logging.getLogger(__name__)


def _resize_cover(image_bytes: bytes, mime_type: str, max_size: int = 1200) -> tuple:
    """이미지를 최대 max_size×max_size로 리사이즈. (bytes, mime_type) 반환."""
    try:
        from PIL import Image
        import io
        img = Image.open(io.BytesIO(image_bytes))
        if img.width > max_size or img.height > max_size:
            img.thumbnail((max_size, max_size), Image.LANCZOS)
        # RGBA/P → RGB for JPEG
        if img.mode in ("RGBA", "P") and ("jpeg" in mime_type or "jpg" in mime_type):
            img = img.convert("RGB")
        output = io.BytesIO()
        fmt = "JPEG" if "jpeg" in mime_type or "jpg" in mime_type else "PNG"
        img.save(output, format=fmt, quality=92)
        return output.getvalue(), mime_type
    except Exception as e:
        logger.warning(f"[tag_writer] could not resize cover: {e}")
        return image_bytes, mime_type


def write_cover(file_path: str, image_bytes: bytes, mime_type: str, cover_type: int = 3) -> bool:
    """오디오 파일에 커버아트를 임베드. 기존 커버는 교체. cover_type은 APIC 타입 (기본 3=Front Cover)."""
    path = Path(file_path)
    ext = path.suffix.lower().lstrip(".")
    try:
        # 리사이즈 (최대 1200×1200)
        image_bytes, mime_type = _resize_cover(image_bytes, mime_type)

        audio = MutagenFile(file_path, easy=False)
        if audio is None:
            return False

        if ext in ID3_EXTS:
            from mutagen.id3 import APIC
            if audio.tags is None:
                audio.add_tags()
            # 같은 타입의 APIC만 삭제 (다른 타입 유지)
            existing = audio.tags.getall("APIC")
            kept = [f for f in existing if f.type != cover_type]
            audio.tags.delall("APIC")
            for f in kept:
                audio.tags.add(f)
            audio.tags.add(APIC(encoding=3, mime=mime_type, type=cover_type, desc="Cover", data=image_bytes))

        elif ext in FLAC_EXTS:
            from mutagen.flac import Picture
            # 같은 타입의 Picture만 삭제 (다른 타입 유지)
            existing = audio.pictures
            audio.clear_pictures()
            for p in existing:
                if p.type != cover_type:
                    audio.add_picture(p)
            pic = Picture()
            pic.type = cover_type
            pic.mime = mime_type
            pic.desc = "Cover"
            pic.data = image_bytes
            audio.add_picture(pic)

        elif ext in MP4_EXTS:
            from mutagen.mp4 import MP4Cover
            fmt = MP4Cover.FORMAT_PNG if "png" in mime_type else MP4Cover.FORMAT_JPEG
            if audio.tags is None:
                audio.add_tags()
            audio.tags["covr"] = [MP4Cover(image_bytes, imageformat=fmt)]

        elif ext in VORBIS_EXTS:
            import base64
            from mutagen.flac import Picture
            # 같은 타입의 Picture만 삭제 (다른 타입 유지)
            existing_encoded = audio.get("metadata_block_picture", [])
            kept_encoded = []
            for enc in existing_encoded:
                try:
                    p = Picture(base64.b64decode(enc))
                    if p.type != cover_type:
                        kept_encoded.append(enc)
                except Exception:
                    pass
            pic = Picture()
            pic.type = cover_type
            pic.mime = mime_type
            pic.desc = "Cover"
            pic.data = image_bytes
            kept_encoded.append(base64.b64encode(pic.write()).decode("ascii"))
            audio["metadata_block_picture"] = kept_encoded

        else:
            return False

        audio.save()
        return True
    except Exception as e:
        logger.error(f"[tag_writer] Error writing cover {file_path}: {e}")
        return False


def remove_cover(file_path: str) -> bool:
    """오디오 파일에서 모든 커버아트를 제거."""
    path = Path(file_path)
    ext = path.suffix.lower().lstrip(".")
    try:
        audio = MutagenFile(file_path, easy=False)
        if audio is None:
            return False
        if ext in ID3_EXTS:
            if audio.tags:
                audio.tags.delall("APIC")
        elif ext in FLAC_EXTS:
            audio.clear_pictures()
        elif ext in MP4_EXTS:
            if audio.tags and "covr" in audio.tags:
                del audio.tags["covr"]
        elif ext in VORBIS_EXTS:
            if "metadata_block_picture" in audio:
                del audio["metadata_block_picture"]
        else:
            return False
        audio.save()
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

    주지 않은 필드는 **손대지 않는다.** 번호/총수나 연도/발매일처럼 **한 태그에
    둘이 같이 적히는** 값은 파일에서 읽어와 합쳐 쓴다 — `{"track_no": 5}` 가
    `TRCK="3/10"` 의 총수를 지우지 않는다.
    """
    path = Path(file_path)
    ext = path.suffix.lower().lstrip(".")
    clear = set(clear_fields) if clear_fields else set()

    try:
        audio = MutagenFile(file_path, easy=False)
        if audio is None:
            return False

        # 다중값을 가진 필드를 건드리지 않았으면 다시 쓰지 않는다 (아래 설명 참고)
        updates = _skip_untouched_multi(file_path, updates)

        if ext in ID3_EXTS:
            if audio.tags is None:
                audio.add_tags()
            _apply_id3(audio.tags, updates, clear)
        elif ext in FLAC_EXTS:
            if audio.tags is None:
                audio.add_tags()
            _apply_vorbis(audio.tags, updates, clear)
        elif ext in MP4_EXTS:
            if audio.tags is None:
                audio.add_tags()
            _apply_m4a(audio.tags, updates, clear)
        elif ext in VORBIS_EXTS:
            _apply_vorbis(audio, updates, clear)
        else:
            # ape·wv·dsf·wma 등 — AUDIO_EXTS 에는 있지만 태그 분기가 없는 포맷.
            logger.warning("[tag_writer] 태그 쓰기를 지원하지 않는 포맷: .%s", ext)
            return False

        audio.save()
        return True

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


# ── 한 태그에 둘이 같이 적히는 값 ─────────────────────────────────────────────
#
# 번호/총수(`TRCK="3/10"`, `trkn=(3,10)`)와 연도/발매일(`TDRC="2024-05-06"`)은
# 태그 하나에 두 가지가 들어 있다. 예전에는 updates 에 있는 것만으로 태그를 다시
# 지어서, 한쪽만 주면 **나머지 한쪽이 조용히 사라졌다.** 이제 파일에서 읽어와
# 합쳐 쓴다.

_SKIP = object()        #: "이 태그는 건드리지 않는다"


def _as_int(val):
    """숫자로. `"3/10"` 은 3, 해석 불가는 None."""
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, int):
        return val
    if isinstance(val, (list, tuple)):
        return _as_int(val[0]) if val else None
    text = str(val).split("/")[0].strip()
    try:
        return int(text)
    except ValueError:
        return None


def _as_values(val) -> list:
    """태그에 적을 문자열 리스트.

    리스트로 오면 **값 여럿으로** 적는다. `str(["a","b"])` 를 쓰면 파일에
    `"['a', 'b']"` 가 그대로 박히는데, 그건 조용히 틀린 값이라 가장 나쁘다.
    지금 호출부는 전부 문자열을 준다(스키마가 `Optional[str]` 이고 provider 응답도
    `", ".join` 된 문자열이다) — 한 군데만 바뀌어도 그렇게 되므로 여기서 막는다.

    빈 문자열 하나는 `[""]` — **값을 비우라**는 뜻으로 예전부터 그렇게 썼다.
    빈 리스트는 "줄 값이 없다"라서 호출부에서 건너뛴다.
    """
    if isinstance(val, (list, tuple)):
        return [str(v) for v in val if v is not None and str(v) != ""]
    return [str(val)]


def _split_pair(raw):
    """`"3/10"` → (3, 10). 총수가 없으면 (3, None)."""
    if isinstance(raw, (list, tuple)) and raw:
        raw = raw[0]
    if raw is None:
        return None, None
    parts = str(raw).split("/")
    return _as_int(parts[0]), (_as_int(parts[1]) if len(parts) > 1 else None)


def _resolve_pair(updates, clear, no_name, total_name, cur_no, cur_total):
    """(번호, 총수)를 정한다. 둘 다 안 건드렸으면 `_SKIP`.

    `{"track_no": 5}` 만 와도 총수는 파일 값을 그대로 쓴다.
    `clear={"total_tracks"}` 는 총수만 지우고 번호는 남긴다.
    """
    if not ({no_name, total_name} & (set(updates) | clear)):
        return _SKIP

    def pick(name, current):
        if name in clear:
            return None
        if name in updates:
            given = _as_int(updates[name])
            if given is not None:
                return given
        return current

    return pick(no_name, cur_no), pick(total_name, cur_total)


def _split_date(text):
    """`"2024-05-06"` → (2024, "2024-05-06"), `"2024"` → (2024, None).

    발매일은 날짜가 온전할 때만 친다 — 연도만 적힌 파일에 `"2024-01-01"` 을
    지어내면 다음 저장 때 그 지어낸 날짜가 파일에 박힌다.
    """
    if isinstance(text, (list, tuple)):         # Vorbis 는 값이 리스트로 온다
        text = text[0] if text else None
    if text is None:
        return None, None
    s = str(text).strip()
    if not s:
        return None, None
    return _as_int(s[:4]), (s[:10] if len(s) >= 10 else None)


def _resolve_date(updates, clear, current):
    """태그에 적을 날짜 문자열. 안 건드렸으면 `_SKIP`, 지우라면 `None`.

    - `release_date` 를 주면 그쪽이 이긴다.
    - `year` 만 주고 파일의 발매일이 **그 연도면** 발매일을 그대로 둔다
      (월·일을 버리지 않는다). 화면 폼이 저장할 때마다 year 를 되돌려 보내므로,
      이게 없으면 아무것도 안 고쳐도 `2024-05-06` 이 `2024` 로 깎인다.
    - `year` 만 주고 연도가 **다르면** 연도만 적는다. 다른 해의 월·일을 그대로
      두는 건 없는 사실을 지어내는 것이다.
    - `clear={"year"}` 는 날짜 전체를, `clear={"release_date"}` 는 월·일만 지운다.
    """
    if not ({"year", "release_date"} & (set(updates) | clear)):
        return _SKIP
    if "year" in clear:
        return None

    cur_year, cur_date = _split_date(current)
    new_date = None if "release_date" in clear else cur_date
    if updates.get("release_date"):
        new_date = str(updates["release_date"]).strip()

    new_year = cur_year
    if updates.get("year") is not None:
        given = _as_int(updates["year"])
        if given is not None and given != cur_year:
            new_year = given
            if not updates.get("release_date"):
                new_date = None     # 다른 해의 월·일은 더 이상 사실이 아니다

    if new_date:
        return new_date
    return str(new_year) if new_year else None


#: (태그 종류, 번호 필드, 총수 필드). eztag 에는 `total_discs` 필드가 **없다** —
#: 디스크 총수만 따로 주거나 지울 길이 없으므로, 안 주면 파일 값을 그대로 둔다.
_PAIRS = (("track", "track_no", "total_tracks"),
          ("disc",  "disc_no",  "total_discs"))

# 한쪽만 지우면 **나머지 한쪽은 남는다** — `clear=["track_no"]` 는 `TRCK="/10"` 이
# 되고, `clear=["total_tracks"]` 는 `TRCK="3"` 이 된다. 지우라고 하지 않은 값을
# 같이 버리지 않는다(그게 원래 버그였다). 둘 다 지우면 태그가 사라진다.


# ── ID3 (MP3) ────────────────────────────────────────────────────────────────

#: 필드 → ID3 프레임. 별칭이 있는 것은 날짜(TDRC/TYER)뿐이라 아래에서 따로 다룬다.
_ID3_FIELDS = {
    "title":        ("TIT2", TIT2),
    "artist":       ("TPE1", TPE1),
    "album_artist": ("TPE2", TPE2),
    "album_title":  ("TALB", TALB),
    "genre":        ("TCON", TCON),
    "label":        ("TPUB", TPUB),
    # ISRC — 리더는 예전부터 읽고 있었는데 쓰지를 못했다. provider 가 주는 값도 버려졌다.
    "isrc":         ("TSRC", TSRC),
}
_ID3_PAIR_FRAME = {"track": ("TRCK", TRCK), "disc": ("TPOS", TPOS)}
_ID3_DATE_KEYS = ("TDRC", "TYER", "TDAT")       # v2.4 의 TDRC 로 쓰고 v2.3 잔재는 지운다

def _id3_set_desc_frame(tags, key: str, frame):
    """COMM·USLT 는 **남의 프레임을 남기고** 우리 자리만 바꾼다.

    `setall` 로 밀면 `COMM:iTunSMPB` 같은 무간격 재생 데이터까지 날아간다.
    `frame` 이 None 이면 사용자 프레임만 지운다.
    """
    kept = [f for f in tags.getall(key) if not is_user_frame(f)]
    tags.delall(key)
    for other in kept:
        tags.add(other)
    if frame is not None:
        tags.add(frame)


def _id3_first_text(tags, key: str):
    frames = tags.getall(key)
    if not frames:
        return None
    text = getattr(frames[0], "text", None)
    if not text:
        return None
    return str(text[0]) if isinstance(text, (list, tuple)) else str(text)


def _apply_id3(tags, updates: dict, clear: set):
    for field, (key, cls) in _ID3_FIELDS.items():
        if field in clear:
            tags.delall(key)
        elif updates.get(field) is not None:
            values = _as_values(updates[field])
            if values:
                tags.setall(key, [cls(encoding=3, text=values)])

    if "lyrics" in clear:
        _id3_set_desc_frame(tags, "USLT", None)
    elif updates.get("lyrics") is not None:
        _id3_set_desc_frame(tags, "USLT",
                            USLT(encoding=3, lang="eng", desc="", text=updates["lyrics"]))

    if "comment" in clear:
        _id3_set_desc_frame(tags, "COMM", None)
    elif updates.get("comment") is not None:
        _id3_set_desc_frame(tags, "COMM",
                            COMM(encoding=3, lang="eng", desc="", text=updates["comment"]))

    for kind, no_name, total_name in _PAIRS:
        key, cls = _ID3_PAIR_FRAME[kind]
        resolved = _resolve_pair(updates, clear, no_name, total_name,
                                 *_split_pair(_id3_first_text(tags, key)))
        if resolved is _SKIP:
            continue
        no, total = resolved
        if no is None and total is None:
            tags.delall(key)
        elif total is None:
            tags.setall(key, [cls(encoding=3, text=str(no))])
        elif no is None:
            tags.setall(key, [cls(encoding=3, text=f"/{total}")])
        else:
            tags.setall(key, [cls(encoding=3, text=f"{no}/{total}")])

    date = _resolve_date(updates, clear,
                         _id3_first_text(tags, "TDRC") or _id3_first_text(tags, "TYER"))
    if date is not _SKIP:
        for key in _ID3_DATE_KEYS:
            tags.delall(key)
        if date:
            tags.setall("TDRC", [TDRC(encoding=3, text=date)])


# ── Vorbis (FLAC · OGG) ──────────────────────────────────────────────────────
#
# FLAC 은 `audio.tags`, OGG 는 `audio` 자체가 같은 매핑이라 한 함수로 다룬다.
# 표가 둘이던 시절에는 별칭이 한쪽에만 들어가 어긋났다.

#: 필드 → Vorbis 키. **리더가 받아주는 표기 전부**를 적는다.
#: 쓸 때는 첫 키에 쓰고 나머지를 지우고, 지울 때는 전부 지운다 —
#: 첫 키만 건드리면 옛값이 다른 표기에 남아 리더가 그걸 집어 **되살아난다.**
_VORBIS_KEYS = {
    "title":        ("title",),
    "artist":       ("artist",),
    "album_artist": ("albumartist", "album artist"),
    "album_title":  ("album",),
    "genre":        ("genre",),
    "label":        ("organization", "label", "publisher"),
    "lyrics":       ("lyrics", "unsyncedlyrics"),
    "comment":      ("comment",),
    "isrc":         ("isrc",),
}
#: (번호 키, 정본 총수 키, 별칭 총수 키)
_VORBIS_PAIR_KEYS = {
    "track": ("tracknumber", "tracktotal", "totaltracks"),
    "disc":  ("discnumber",  "disctotal",  "totaldiscs"),
}
_VORBIS_DATE_KEYS = ("date", "year")


def _vorbis_del(tags, keys):
    for key in keys:
        if key in tags:
            del tags[key]


def _apply_vorbis(tags, updates: dict, clear: set):
    for field, keys in _VORBIS_KEYS.items():
        if field in clear:
            _vorbis_del(tags, keys)
        elif updates.get(field) is not None:
            values = _as_values(updates[field])
            if values:
                tags[keys[0]] = values
                _vorbis_del(tags, keys[1:])     # 옛값이 별칭에 남지 않게

    for kind, no_name, total_name in _PAIRS:
        no_key, total_key, stale_key = _VORBIS_PAIR_KEYS[kind]
        cur_no, cur_total = _split_pair(tags.get(no_key))   # "3/10" 로 적힌 파일도 있다
        if cur_total is None:
            cur_total = _as_int(tags.get(total_key))
        if cur_total is None:
            cur_total = _as_int(tags.get(stale_key))
        resolved = _resolve_pair(updates, clear, no_name, total_name, cur_no, cur_total)
        if resolved is _SKIP:
            continue
        no, total = resolved
        if no is None:
            _vorbis_del(tags, (no_key,))
        else:
            tags[no_key] = [str(no)]
        if total is None:
            _vorbis_del(tags, (total_key, stale_key))
        else:
            tags[total_key] = [str(total)]
            _vorbis_del(tags, (stale_key,))

    date = _resolve_date(updates, clear, tags.get("date") or tags.get("year"))
    if date is not _SKIP:
        _vorbis_del(tags, _VORBIS_DATE_KEYS)
        if date:
            tags["date"] = [date]


# ── MP4 (M4A) ───────────────────────────────────────────────────────────────

_MP4_KEYS = {
    "title":        ("\xa9nam",),
    "artist":       ("\xa9ART",),
    "album_artist": ("aART",),
    "album_title":  ("\xa9alb",),
    "genre":        ("\xa9gen",),
    "lyrics":       ("\xa9lyr",),
    "label":        ("\xa9pub", "----:com.apple.iTunes:LABEL"),
    "comment":      ("\xa9cmt",),
}
_MP4_ISRC_KEY = "----:com.apple.iTunes:ISRC"
_MP4_PAIR_KEY = {"track": "trkn", "disc": "disk"}


def _apply_m4a(tags, updates: dict, clear: set):
    for field, keys in _MP4_KEYS.items():
        if field in clear:
            for key in keys:
                tags.pop(key, None)
        elif updates.get(field) is not None:
            values = _as_values(updates[field])
            if values:
                tags[keys[0]] = values
                for stale in keys[1:]:
                    tags.pop(stale, None)

    # ISRC 는 표준 atom 이 없어 iTunes 자유형식으로 쓴다 (리더가 읽는 키와 같다).
    # 자유형식은 문자열이 아니라 바이트를 요구한다.
    if "isrc" in clear:
        tags.pop(_MP4_ISRC_KEY, None)
    elif updates.get("isrc") is not None:
        tags[_MP4_ISRC_KEY] = [
            MP4FreeForm(str(updates["isrc"]).encode("utf-8"), dataformat=AtomDataType.UTF8)
        ]

    for kind, no_name, total_name in _PAIRS:
        key = _MP4_PAIR_KEY[kind]
        cur = tags.get(key) or []
        cur_no, cur_total = (cur[0][0] or None, cur[0][1] or None) if cur and cur[0] else (None, None)
        resolved = _resolve_pair(updates, clear, no_name, total_name, cur_no, cur_total)
        if resolved is _SKIP:
            continue
        no, total = resolved
        if no is None and total is None:
            tags.pop(key, None)
        else:
            tags[key] = [(no or 0, total or 0)]

    date = _resolve_date(updates, clear, (tags.get("\xa9day") or [None])[0])
    if date is not _SKIP:
        if date:
            tags["\xa9day"] = [date]
        else:
            tags.pop("\xa9day", None)
