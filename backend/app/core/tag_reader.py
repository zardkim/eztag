"""
Read audio metadata using mutagen.
Supports: MP3, FLAC, M4A (AAC), OGG Vorbis
"""
import os
from pathlib import Path
from typing import Optional, Tuple
from mutagen import File as MutagenFile
from mutagen.mp3 import MP3
from mutagen.flac import FLAC
from mutagen.mp4 import MP4
from mutagen.oggvorbis import OggVorbis
from mutagen.id3 import ID3NoHeaderError

from app.core.audio_formats import ID3_EXTS, FLAC_EXTS, VORBIS_EXTS, MP4_EXTS


def extract_cover_at(file_path: str, index: int = 0) -> Optional[Tuple[bytes, str]]:
    """파일에서 index번째 커버아트를 추출."""
    try:
        ext = Path(file_path).suffix.lower().lstrip(".")
        audio = MutagenFile(file_path, easy=False)
        if audio is None:
            return None

        if ext in ID3_EXTS:
            tags = audio.tags
            if not tags:
                return None
            apic_keys = sorted(k for k in tags.keys() if k.startswith("APIC"))
            if index < len(apic_keys):
                apic = tags[apic_keys[index]]
                return (apic.data, apic.mime or "image/jpeg")

        elif ext in FLAC_EXTS:
            if index < len(audio.pictures):
                pic = audio.pictures[index]
                return (pic.data, pic.mime or "image/jpeg")

        elif ext in MP4_EXTS:
            tags = audio.tags
            if tags and "covr" in tags and index < len(tags["covr"]):
                from mutagen.mp4 import MP4Cover
                data = bytes(tags["covr"][index])
                mime = "image/png" if tags["covr"][index].imageformat == MP4Cover.FORMAT_PNG else "image/jpeg"
                return (data, mime)

        elif ext in VORBIS_EXTS:
            import base64, struct
            pic_tags = audio.get("metadata_block_picture")
            if pic_tags and index < len(pic_tags):
                raw = base64.b64decode(pic_tags[index])
                offset = 4
                mime_len = struct.unpack(">I", raw[offset:offset+4])[0]; offset += 4
                mime = raw[offset:offset+mime_len].decode(); offset += mime_len
                desc_len = struct.unpack(">I", raw[offset:offset+4])[0]; offset += 4 + desc_len
                offset += 16
                data_len = struct.unpack(">I", raw[offset:offset+4])[0]; offset += 4
                return (raw[offset:offset+data_len], mime)

    except Exception:
        pass
    return None


def _get_image_info(data: bytes) -> dict:
    """이미지 bytes에서 width, height, size_bytes 추출."""
    try:
        from PIL import Image
        import io
        img = Image.open(io.BytesIO(data))
        return {"width": img.width, "height": img.height, "size_bytes": len(data)}
    except Exception:
        return {"width": 0, "height": 0, "size_bytes": len(data)}


def list_covers(file_path: str) -> list:
    """파일에 내장된 모든 커버 정보 목록 반환. (width, height, size_bytes 포함)"""
    APIC_TYPES = {
        0: "기타", 1: "파일 아이콘", 2: "아이콘", 3: "앞면 커버",
        4: "뒷면 커버", 5: "리플렛", 6: "미디어", 7: "리드 아티스트",
        8: "아티스트", 9: "지휘자", 10: "밴드", 11: "작곡가",
        12: "작사가", 13: "녹음 장소", 14: "공연 중",
        15: "화면 캡처", 16: "컬러 피쉬", 17: "삽화",
        18: "밴드 로고타입", 19: "스튜디오 로고타입",
    }
    covers = []
    try:
        ext = Path(file_path).suffix.lower().lstrip(".")
        audio = MutagenFile(file_path, easy=False)
        if audio is None:
            return covers

        if ext in ID3_EXTS:
            tags = audio.tags
            if tags:
                for i, key in enumerate(sorted(k for k in tags.keys() if k.startswith("APIC"))):
                    apic = tags[key]
                    covers.append({
                        "index": i,
                        "type_id": apic.type,
                        "type_name": APIC_TYPES.get(apic.type, f"타입 {apic.type}"),
                        "mime": apic.mime or "image/jpeg",
                        **_get_image_info(apic.data),
                    })
        elif ext in FLAC_EXTS:
            for i, pic in enumerate(audio.pictures):
                covers.append({
                    "index": i,
                    "type_id": pic.type,
                    "type_name": APIC_TYPES.get(pic.type, f"타입 {pic.type}"),
                    "mime": pic.mime or "image/jpeg",
                    **_get_image_info(pic.data),
                })
        elif ext in MP4_EXTS:
            tags = audio.tags
            if tags and "covr" in tags:
                from mutagen.mp4 import MP4Cover
                for i, covr_item in enumerate(tags["covr"]):
                    data = bytes(covr_item)
                    # 예전에는 무조건 "image/jpeg" 라고 했다. PNG 커버도 jpeg 로
                    # 보고돼서, 같은 파일을 extract_cover 로 꺼내면 image/png 가
                    # 나오는 모순이 있었다.
                    covers.append({
                        "index": i,
                        "type_id": 3,
                        "type_name": "앞면 커버",
                        "mime": ("image/png"
                                 if getattr(covr_item, "imageformat", None) == MP4Cover.FORMAT_PNG
                                 else "image/jpeg"),
                        **_get_image_info(data),
                    })
        elif ext in VORBIS_EXTS:
            import base64, struct
            pic_tags = audio.get("metadata_block_picture")
            if pic_tags:
                for i, pic_tag in enumerate(pic_tags):
                    try:
                        raw = base64.b64decode(pic_tag)
                        offset = 0
                        pic_type = struct.unpack(">I", raw[offset:offset+4])[0]; offset += 4
                        mime_len = struct.unpack(">I", raw[offset:offset+4])[0]; offset += 4
                        mime = raw[offset:offset+mime_len].decode(); offset += mime_len
                        desc_len = struct.unpack(">I", raw[offset:offset+4])[0]; offset += 4 + desc_len
                        offset += 16
                        data_len = struct.unpack(">I", raw[offset:offset+4])[0]; offset += 4
                        data = raw[offset:offset+data_len]
                        covers.append({
                            "index": i,
                            "type_id": pic_type,
                            "type_name": APIC_TYPES.get(pic_type, f"타입 {pic_type}"),
                            "mime": mime or "image/jpeg",
                            **_get_image_info(data),
                        })
                    except Exception:
                        covers.append({"index": i, "type_id": 3, "type_name": "앞면 커버", "mime": "image/jpeg", "width": 0, "height": 0, "size_bytes": 0})
    except Exception:
        pass
    return covers


def extract_cover(file_path: str) -> Optional[Tuple[bytes, str]]:
    """파일에서 커버아트를 추출. (bytes, mime_type) 또는 None 반환."""
    try:
        ext = Path(file_path).suffix.lower().lstrip(".")
        audio = MutagenFile(file_path, easy=False)
        if audio is None:
            return None

        if ext in ID3_EXTS:
            tags = audio.tags
            if not tags:
                return None
            for key in tags.keys():
                if key.startswith("APIC"):
                    apic = tags[key]
                    return (apic.data, apic.mime or "image/jpeg")

        elif ext in FLAC_EXTS:
            if audio.pictures:
                pic = audio.pictures[0]
                return (pic.data, pic.mime or "image/jpeg")

        elif ext in MP4_EXTS:
            tags = audio.tags
            if tags and "covr" in tags:
                covr = tags["covr"]
                if covr:
                    data = bytes(covr[0])
                    # MP4Cover format 값으로 mime 판별
                    from mutagen.mp4 import MP4Cover
                    mime = "image/png" if covr[0].imageformat == MP4Cover.FORMAT_PNG else "image/jpeg"
                    return (data, mime)

        elif ext in VORBIS_EXTS:
            # OGG: METADATA_BLOCK_PICTURE (base64)
            import base64
            import struct
            tags = audio
            pic_tag = tags.get("metadata_block_picture")
            if pic_tag:
                raw = base64.b64decode(pic_tag[0])
                # FLAC picture block 파싱
                offset = 4  # picture type
                mime_len = struct.unpack(">I", raw[offset:offset+4])[0]; offset += 4
                mime = raw[offset:offset+mime_len].decode(); offset += mime_len
                desc_len = struct.unpack(">I", raw[offset:offset+4])[0]; offset += 4 + desc_len
                offset += 16  # width, height, depth, colors
                data_len = struct.unpack(">I", raw[offset:offset+4])[0]; offset += 4
                return (raw[offset:offset+data_len], mime)

    except Exception:
        pass
    return None


def _decode_tag_value(val):
    """태그 한 값을 문자열로.

    M4A 의 자유형식 atom(`----:com.apple.iTunes:*`)은 mutagen 이 MP4FreeForm 으로
    돌려주는데, 이건 bytes 의 서브클래스다. 그대로 str() 하면 "b'USRC...'" 라는
    따옴표 붙은 문자열이 나와 UI 와 DB 에 그대로 들어간다. ISRC·LABEL 이 이 경로다.
    """
    if isinstance(val, (bytes, bytearray)):
        return bytes(val).decode("utf-8", "replace").strip()
    return str(val).strip()


# 한 필드에 값이 여럿일 때 잇는 구분자.
# provider 계약(docs/metadata-providers.md §2)이 "복수는 ', ' 로 연결" 이므로 맞춘다.
_MULTI_SEP = ", "

# 값이 여러 개일 수 있고, 이어붙이는 것이 자연스러운 필드.
# 숫자·날짜·ISRC 는 여럿이면 파일이 잘못된 것이므로 첫 값만 쓴다.
# 가사·코멘트는 긴 본문이라 이어붙이면 안 된다.
_MULTI_FIELDS = ("title", "artist", "album_artist", "album_title", "genre", "label")


def _join_values(vals) -> Optional[str]:
    """여러 값을 _MULTI_SEP 으로 잇는다. 빈 값은 건너뛴다.

    중복은 지우지 않는다 — 같은 아티스트가 두 번 적힌 파일도 있지만,
    그걸 지울지는 태그를 쓴 사람의 뜻을 추측하는 일이라 여기서 하지 않는다.
    """
    out = []
    for v in vals:
        if v is None:
            continue
        t = _decode_tag_value(v)
        if t:
            out.append(t)
    return _MULTI_SEP.join(out) if out else None


#: **사용자가 쓴 것이 아닌** 서술자. 프로그램이 자기 데이터를 코멘트·가사 프레임에
#: 넣어둔 것이다 — `COMM:iTunSMPB` 는 아이튠즈의 무간격 재생 데이터이고, 코멘트로
#: 읽으면 화면에 " 00000000 00000840 ..." 이 뜬다. 그 상태로 저장을 누르면 그
#: 문자열이 진짜 코멘트로 파일에 박힌다.
#: 읽기·쓰기·삭제가 **같은 기준**을 쓴다 — `tag_writer` 가 아래 `is_user_frame` 을 쓴다.
_MACHINE_DESC_PREFIXES = ("itun", "replaygain_", "songs-db_", "musicmatch_", "cddb")


def is_user_frame(frame) -> bool:
    """사람이 쓴 프레임인가. `tag_writer` 도 이 함수를 쓴다 — 기준이 둘이면 어긋난다."""
    desc = (getattr(frame, "desc", "") or "").strip().lower()
    return not desc.startswith(_MACHINE_DESC_PREFIXES)


def _user_frames(tags, name: str) -> list:
    """`name` 프레임 중 **사람이 쓴 것**만. 서술자가 빈 것(우리가 쓰는 자리)을 앞에 둔다."""
    try:
        frames = tags.getall(name)
    except Exception:
        return []
    ours = [f for f in frames if is_user_frame(f)]
    return sorted(ours, key=lambda f: (bool(getattr(f, "desc", "")), getattr(f, "desc", "")))


def _get_tag(tags, *keys, default=None, multi=False):
    """Try multiple tag keys and return the first found value.

    multi=True 면 값이 여럿일 때 전부 이어붙인다. 예전에는 val[0] 만 돌려줘서
    artist=['IU','G-DRAGON','수지'] 가 'IU' 로 잘렸다.
    """
    for key in keys:
        val = tags.get(key)
        if val:
            if isinstance(val, list):
                if multi:
                    joined = _join_values(val)
                    if joined:
                        return joined
                    continue
                return _decode_tag_value(val[0]) if val[0] else default
            return _decode_tag_value(val) if val else default
    return default


def _to_int(value) -> Optional[int]:
    try:
        if value is None:
            return None
        s = str(value).split("/")[0].strip()
        return int(s) if s else None
    except (ValueError, TypeError):
        return None


def read_tags(file_path: str) -> dict:
    """
    Read tags from an audio file.
    Returns a dict with normalized tag fields.
    """
    path = Path(file_path)
    ext = path.suffix.lower().lstrip(".")

    result = {
        "title": None,
        "artist": None,
        "album_artist": None,
        "album_title": None,
        "track_no": None,
        "total_tracks": None,
        "disc_no": None,
        "year": None,
        "release_date": None,
        "genre": None,
        "label": None,
        "isrc": None,
        "duration": None,
        "bitrate": None,
        "sample_rate": None,
        "tag_version": None,
        "comment": None,
        "file_format": ext,
        "file_size": path.stat().st_size if path.exists() else None,
        "modified_time": path.stat().st_mtime if path.exists() else None,
        "has_cover": False,
        "has_lyrics": False,
        "lyrics": None,
    }

    try:
        audio = MutagenFile(file_path, easy=False)
        if audio is None:
            return result

        # Duration, bitrate, sample_rate
        if hasattr(audio, "info"):
            info = audio.info
            result["duration"] = getattr(info, "length", None)
            result["sample_rate"] = getattr(info, "sample_rate", None)
            raw_bitrate = getattr(info, "bitrate", None)
            # mutagen은 포맷마다 bps 또는 kbps로 반환 → 1000 이상이면 bps로 판단해 kbps로 변환
            if raw_bitrate and raw_bitrate >= 1000:
                result["bitrate"] = round(raw_bitrate / 1000)
            else:
                result["bitrate"] = raw_bitrate

        if ext in ID3_EXTS:
            _read_mp3(audio, result)
        elif ext in FLAC_EXTS:
            _read_flac(audio, result)
        elif ext in MP4_EXTS:
            _read_m4a(audio, result)
        elif ext in VORBIS_EXTS:
            _read_ogg(audio, result)

    except Exception:
        pass

    return result


def _read_mp3(audio, result: dict):
    tags = audio.tags
    if not tags:
        return

    def first(tag, multi=False):
        """ID3 프레임 값을 읽는다.

        같은 종류의 프레임이 둘 이상 있을 수 있어(TPE1 두 개 등) getall 로 전부
        모은다. tags.get 은 그중 하나만 돌려준다.
        """
        frames = tags.getall(tag) if hasattr(tags, "getall") else []
        if not frames:
            v = tags.get(tag)
            if v is None:
                return None
            frames = [v]
        vals = []
        for fr in frames:
            t = getattr(fr, "text", None)
            if t:
                vals.extend(t)
            elif fr is not None:
                vals.append(fr)
        if not vals:
            return None
        if multi:
            return _join_values(vals)
        return _decode_tag_value(vals[0]) or None

    result["title"] = first("TIT2", multi=True)
    result["artist"] = first("TPE1", multi=True)
    result["album_artist"] = first("TPE2", multi=True)
    result["album_title"] = first("TALB", multi=True)
    result["genre"] = first("TCON", multi=True)

    # Track number / total tracks (TRCK: "3" or "3/10")
    trck = first("TRCK")
    if trck:
        parts = str(trck).split("/")
        result["track_no"] = _to_int(parts[0])
        if len(parts) > 1:
            result["total_tracks"] = _to_int(parts[1])

    # Disc number
    tpos = first("TPOS")
    result["disc_no"] = _to_int(tpos)

    # Year / release date
    tdrc = first("TDRC") or first("TYER")
    if tdrc:
        s = str(tdrc).strip()
        result["year"] = _to_int(s[:4])
        if len(s) >= 10:          # YYYY-MM-DD 형식이면 발매일도 저장
            result["release_date"] = s[:10]

    # Label (publisher)
    result["label"] = first("TPUB", multi=True)

    # ISRC
    result["isrc"] = first("TSRC")

    # Lyrics (USLT) — 기계가 넣어둔 프레임은 건너뛴다
    for uslt in _user_frames(tags, "USLT"):
        # USLT.text는 str, USLT.text가 없으면 str() 변환
        lyr = uslt.text if hasattr(uslt, "text") else str(uslt)
        if lyr:
            result["lyrics"] = lyr
            result["has_lyrics"] = True
        break

    # Cover art (APIC)
    for key in tags.keys():
        if key.startswith("APIC"):
            result["has_cover"] = True
            break

    # Comment (COMM) — `COMM:iTunSMPB` 같은 기계용 프레임은 코멘트가 아니다
    for comm in _user_frames(tags, "COMM"):
        text = comm.text[0] if hasattr(comm, "text") and comm.text else str(comm)
        if text:
            result["comment"] = str(text).strip()
        break

    # Tag version (ID3 version)
    try:
        v = tags.version  # tuple e.g. (2, 4, 0)
        result["tag_version"] = f"ID3v{v[0]}.{v[1]}"
    except Exception:
        pass


def _read_flac(audio, result: dict):
    tags = audio.tags
    if not tags:
        return

    result["title"] = _get_tag(tags, "title", multi=True)
    result["artist"] = _get_tag(tags, "artist", multi=True)
    result["album_artist"] = _get_tag(tags, "albumartist", "album artist", multi=True)
    result["album_title"] = _get_tag(tags, "album", multi=True)
    result["genre"] = _get_tag(tags, "genre", multi=True)
    result["label"] = _get_tag(tags, "organization", "label", "publisher", multi=True)
    result["isrc"] = _get_tag(tags, "isrc")

    # Track / total tracks
    trck = _get_tag(tags, "tracknumber")
    if trck:
        parts = str(trck).split("/")
        result["track_no"] = _to_int(parts[0])
        if len(parts) > 1:
            result["total_tracks"] = _to_int(parts[1])
    result["total_tracks"] = result["total_tracks"] or _to_int(_get_tag(tags, "tracktotal", "totaltracks"))

    result["disc_no"] = _to_int(_get_tag(tags, "discnumber"))

    date = _get_tag(tags, "date", "year")
    if date:
        result["year"] = _to_int(str(date)[:4])
        if len(str(date)) >= 10:
            result["release_date"] = str(date)[:10]

    lyrics = _get_tag(tags, "lyrics", "unsyncedlyrics")
    if lyrics:
        result["lyrics"] = lyrics
        result["has_lyrics"] = True

    result["has_cover"] = len(audio.pictures) > 0
    result["tag_version"] = "Vorbis"
    result["comment"] = _get_tag(tags, "comment")


def _read_m4a(audio, result: dict):
    tags = audio.tags
    if not tags:
        return

    result["title"] = _get_tag(tags, "\xa9nam", multi=True)
    result["artist"] = _get_tag(tags, "\xa9ART", multi=True)
    result["album_artist"] = _get_tag(tags, "aART", multi=True)
    result["album_title"] = _get_tag(tags, "\xa9alb", multi=True)
    result["genre"] = _get_tag(tags, "\xa9gen", multi=True)
    result["label"] = _get_tag(tags, "\xa9pub", "----:com.apple.iTunes:LABEL", multi=True)
    result["isrc"] = _get_tag(tags, "----:com.apple.iTunes:ISRC")

    trkn = tags.get("trkn")
    if trkn and trkn[0]:
        pair = trkn[0]
        if isinstance(pair, (list, tuple)):
            result["track_no"] = pair[0] if pair[0] else None
            result["total_tracks"] = pair[1] if len(pair) > 1 and pair[1] else None
        else:
            result["track_no"] = _to_int(pair)

    disk = tags.get("disk")
    if disk and disk[0]:
        # `disk=(0, 2)` 는 "번호는 없고 총수만 2" 라는 뜻이다. 두 줄 위 `trkn` 과
        # 같게 0 을 None 으로 본다 — 예전에는 여기만 0 을 그대로 돌려줬다.
        pair = disk[0]
        if isinstance(pair, (list, tuple)):
            result["disc_no"] = pair[0] if pair[0] else None
        else:
            result["disc_no"] = _to_int(pair)

    year_tag = _get_tag(tags, "\xa9day")
    if year_tag:
        s = str(year_tag).strip()
        result["year"] = _to_int(s[:4])
        if len(s) >= 10:
            result["release_date"] = s[:10]

    lyrics = _get_tag(tags, "\xa9lyr")
    if lyrics:
        result["lyrics"] = lyrics
        result["has_lyrics"] = True

    result["has_cover"] = "covr" in tags
    result["tag_version"] = "iTunes"
    result["comment"] = _get_tag(tags, "\xa9cmt")


def _read_ogg(audio, result: dict):
    tags = audio
    result["title"] = _get_tag(tags, "title", multi=True)
    result["artist"] = _get_tag(tags, "artist", multi=True)
    result["album_artist"] = _get_tag(tags, "albumartist", "album artist", multi=True)
    result["album_title"] = _get_tag(tags, "album", multi=True)
    result["genre"] = _get_tag(tags, "genre", multi=True)
    result["label"] = _get_tag(tags, "organization", "label", "publisher", multi=True)
    result["isrc"] = _get_tag(tags, "isrc")

    trck = _get_tag(tags, "tracknumber")
    if trck:
        parts = str(trck).split("/")
        result["track_no"] = _to_int(parts[0])
        if len(parts) > 1:
            result["total_tracks"] = _to_int(parts[1])
    result["total_tracks"] = result["total_tracks"] or _to_int(_get_tag(tags, "tracktotal", "totaltracks"))

    result["disc_no"] = _to_int(_get_tag(tags, "discnumber"))

    date = _get_tag(tags, "date", "year")
    if date:
        result["year"] = _to_int(str(date)[:4])
        if len(str(date)) >= 10:
            result["release_date"] = str(date)[:10]

    lyrics = _get_tag(tags, "lyrics", "unsyncedlyrics")
    if lyrics:
        result["lyrics"] = lyrics
        result["has_lyrics"] = True

    result["has_cover"] = bool(tags.get("metadata_block_picture"))
    result["tag_version"] = "Vorbis"
    result["comment"] = _get_tag(tags, "comment")
