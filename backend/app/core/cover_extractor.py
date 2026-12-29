"""
Extract and save cover art from audio files.
"""
import os
import hashlib
from pathlib import Path
from typing import Optional

from app.core.tag_reader import extract_cover as _read_embedded_cover

# 로컬 커버 파일 우선순위 (낮은 인덱스 = 높은 우선순위)
_LOCAL_COVER_NAMES = ["cover", "folder", "front", "back", "front cover", "back cover"]
_LOCAL_COVER_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def find_local_cover(audio_file_path: str, covers_dir: str) -> Optional[str]:
    """
    오디오 파일과 같은 폴더에서 커버 이미지 파일을 탐색.
    cover > folder > front > back > front cover > back cover 순 우선순위.
    Returns relative path like "ab/abcdef1234.jpg" or None.
    """
    folder = Path(audio_file_path).parent

    try:
        dir_files = list(folder.iterdir())
    except Exception:
        return None

    # 폴더 내 파일을 {소문자 stem → Path} 매핑
    file_map: dict[str, Path] = {}
    for f in dir_files:
        if f.suffix.lower() in _LOCAL_COVER_EXTS:
            file_map[f.stem.lower()] = f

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
