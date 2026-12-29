"""
Extract and save cover art from audio files.
"""
import os
import hashlib
from pathlib import Path
from typing import Optional

from app.core.tag_reader import extract_cover as _read_embedded_cover

# 폴더 커버 파일 이름 우선순위 (낮은 인덱스 = 높은 우선순위).
#
# 🔴 **뒷면은 넣지 않는다.** 예전에는 `back`·`back cover` 도 후보였고, 심지어
# `back` 이 `front cover` 보다 **앞**이었다 — `back.jpg` 와 `front cover.jpg` 가
# 같이 있는 폴더에서 뒷면이 앨범 아트가 됐다. 여기서 고르는 그림은 앨범 커버
# 자리에 쓰이고 스캔할 때 파일에 앞면(타입 3)으로 박히므로, 뒷면이 섞이면 안 된다.
#
# `scanner.py` 도 이 목록을 쓴다 — 목록이 둘이면 스캔과 화면이 서로 다른 그림을
# 고른다(실제로 그랬다: 스캔 쪽은 네 개, 이쪽은 여섯 개였다).
_LOCAL_COVER_NAMES = ["cover", "folder", "front", "front cover"]

# 확장자도 우선순위다. 집합이면 `iterdir()` 순서에 따라 `cover.jpg` 와
# `cover.png` 중 아무거나 골라서, 같은 폴더가 실행마다 다른 커버를 냈다.
_LOCAL_COVER_EXTS = (".jpg", ".jpeg", ".png", ".webp")
_COVER_MIME = {".jpg": "image/jpeg", ".jpeg": "image/jpeg",
               ".png": "image/png", ".webp": "image/webp"}


def folder_cover_ext(image_bytes: bytes, fallback: str = "jpg") -> str:
    """폴더에 `cover.<ext>` 로 쓸 때의 확장자 — **바이트가 정한다.**

    예전에는 HTTP 의 `content-type` 만 보고 `"png" in ctype` 이면 png, 아니면 jpg
    였다. webp 를 받으면 webp 바이트가 `cover.jpg` 로 저장됐다.
    """
    import onetag
    mime = onetag.guess_mime(bytes(image_bytes[:16]), fallback=f"image/{fallback}")
    ext = mime.rsplit("/", 1)[-1]
    return {"jpeg": "jpg"}.get(ext, ext)


def _cover_file_map(dir_files) -> dict:
    """{소문자 이름 → Path}. 같은 이름이면 `_LOCAL_COVER_EXTS` 앞쪽 확장자가 이긴다."""
    best: dict[str, tuple[int, object]] = {}
    for f in dir_files:
        ext = f.suffix.lower()
        try:
            rank = _LOCAL_COVER_EXTS.index(ext)
        except ValueError:
            continue
        stem = f.stem.lower()
        if stem not in best or rank < best[stem][0]:
            best[stem] = (rank, f)
    return {k: v[1] for k, v in best.items()}


def find_local_cover(audio_file_path: str, covers_dir: str) -> Optional[str]:
    """
    오디오 파일과 같은 폴더에서 커버 이미지 파일을 탐색.
    cover > folder > front > front cover 순 우선순위. 뒷면은 고르지 않는다.
    Returns relative path like "ab/abcdef1234.jpg" or None.
    """
    folder = Path(audio_file_path).parent

    try:
        dir_files = list(folder.iterdir())
    except Exception:
        return None

    file_map = _cover_file_map(dir_files)

    for name in _LOCAL_COVER_NAMES:
        candidate = file_map.get(name)
        if candidate is None:
            continue
        try:
            data = candidate.read_bytes()
        except Exception:
            continue
        if not data:
            continue

        img_ext = candidate.suffix.lower().lstrip(".")
        if img_ext == "jpeg":
            img_ext = "jpg"

        digest = hashlib.md5(data).hexdigest()
        subdir = digest[:2]
        filename = f"{digest}.{img_ext}"
        save_dir = Path(covers_dir) / subdir
        save_dir.mkdir(parents=True, exist_ok=True)
        save_path = save_dir / filename
        if not save_path.exists():
            save_path.write_bytes(data)
        return f"{subdir}/{filename}"

    return None


def extract_cover(file_path: str, covers_dir: str) -> Optional[str]:
    """
    Extract cover art from audio file and save to covers_dir.
    Returns relative path like "ab/abcdef1234.jpg" or None.
    """
    path = Path(file_path)
    ext = path.suffix.lower().lstrip(".")

    try:
        data, mime = _get_cover_data(file_path, ext)
    except Exception:
        return None

    if not data:
        return None

    img_ext = "jpg" if "jpeg" in mime or "jpg" in mime else "png"
    digest = hashlib.md5(data).hexdigest()
    subdir = digest[:2]
    filename = f"{digest}.{img_ext}"

    save_dir = Path(covers_dir) / subdir
    save_dir.mkdir(parents=True, exist_ok=True)

    save_path = save_dir / filename
    if not save_path.exists():
        save_path.write_bytes(data)

    return f"{subdir}/{filename}"


def _get_cover_data(file_path: str, ext: str):
    """내장 커버 한 장 — (bytes, mime). **태그 계층(onetag)에 위임한다.**

    예전에는 여기에 mp3·flac·m4a 전용 추출기가 따로 있었고 `.ogg` 는 아예
    `None` 을 돌려줬다. 같은 일을 하는 코드가 `tag_reader` 에도 있었는데 그쪽만
    ogg·opus·wav·aiff 까지 다뤄서, **스캔할 때와 화면에서 볼 때 커버 유무가
    달랐다.** 이제 한 곳만 보고, 앞면 커버(타입 3)를 고른다.
    """
    cover = _read_embedded_cover(file_path)
    if cover is None:
        return None, None
    return cover
