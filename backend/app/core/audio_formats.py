"""지원 오디오 확장자 — 단일 출처.

예전에는 세 곳이 제각각이었다:
  browse.AUDIO_EXTS      7개 (mp3 flac m4a aac ogg wav wma)
  scanner.SUPPORTED_EXTS 5개 (wav/wma 없음)
  config supported_formats 5개 (실제로는 아무 데서도 쓰지 않음)
목록에는 뜨는데 스캔은 안 되거나, 디스크에 있는데 목록에서 조용히 빠지는
원인이었다. 한 곳에서만 고치도록 모은다.

태그 파싱은 tag_reader 가 mp3 / flac / m4a·aac·mp4 / ogg·opus / aiff·wav
갈래로 처리하고, 그 밖의 포맷도 mutagen 이 열 수 있으면 재생시간·비트레이트는
읽는다. 태그를 못 읽는 포맷이라도 **목록에서 빼지는 않는다** — 파일이 분명히
있는데 화면에 없으면 원인을 찾기 어렵기 때문이다.
"""

AUDIO_EXTS: set[str] = {
    # 손실 압축
    ".mp3", ".aac", ".m4a", ".m4b", ".mp4", ".ogg", ".oga", ".opus",
    ".wma", ".spx", ".mpc",
    # 무손실 / 무압축
    ".flac", ".wav", ".wave", ".aiff", ".aif", ".aifc",
    ".alac", ".ape", ".wv", ".tta", ".tak",
    # DSD
    ".dsf", ".dff",
}

# ── 태그 컨테이너별 확장자 — 단일 출처 ───────────────────────────────────────
#
# mutagen 이 돌려주는 태그 클래스로 묶은 것이다(실측):
#   mp3 → ID3 · wav → _WaveID3 · aiff → _IFFID3            → 모두 ID3
#   flac → VCFLACDict · ogg → OggVCommentDict · opus → OggOpusVComment
#                                                          → 모두 Vorbis comment
#   m4a → MP4Tags · m4b → MP4Tags                          → 모두 MP4 atom
#
# 즉 **실제 경계는 확장자가 아니라 컨테이너**다. 예전에는 리더가 16개 확장자를
# 읽는데 라이터는 8개만 써서, opus·wav·aiff·m4b 는 "읽히는데 저장은 안 되는"
# 상태였다. 두 쪽이 이 표를 함께 보도록 한다.
#
# ⚠ AUDIO_EXTS 와 달리 **점(.) 없이** 적는다 — tag_reader/tag_writer 가
#    suffix.lstrip(".") 로 비교하기 때문이다.
ID3_EXTS: set[str] = {"mp3", "wav", "wave", "aiff", "aif", "aifc"}
FLAC_EXTS: set[str] = {"flac"}
VORBIS_EXTS: set[str] = {"ogg", "oga", "opus", "spx"}
MP4_EXTS: set[str] = {"m4a", "aac", "mp4", "m4b", "alac"}

# 태그를 읽고 쓸 수 있는 확장자 전체 (AUDIO_EXTS 는 이보다 넓다 —
# ape·wv·dsf 등은 목록에는 뜨지만 태그 분기가 없다)
TAGGABLE_EXTS: set[str] = ID3_EXTS | FLAC_EXTS | VORBIS_EXTS | MP4_EXTS



def is_taggable(filename) -> bool:
    """태그를 읽고 쓸 수 있는 파일인가.

    확장자 표기 차이(".mp3" / "mp3")를 흡수한다. 게이트마다 집합 사본을 두면
    또 어긋나므로 이 함수를 쓴다.
    """
    from pathlib import Path
    return Path(str(filename)).suffix.lower().lstrip(".") in TAGGABLE_EXTS

# 오디오는 아니지만 음악 폴더에 흔해서 "빠진 파일" 경고에서 제외한다.
NON_AUDIO_IGNORED: set[str] = {
    ".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tiff", ".tif",
    ".html", ".htm", ".lrc", ".cue", ".txt", ".nfo", ".log", ".md",
    ".m3u", ".m3u8", ".pls", ".db", ".ini", ".sfv", ".accurip", ".pdf",
    ".zip", ".rar", ".7z", ".json", ".xml", ".jpg_large", ".ds_store",
}


# 이 개수를 넘는 폴더는 바로 읽지 않고 사용자 확인을 받는다.
# 파일 수가 많으면 NAS 의 stat 비용과 브라우저의 표 렌더링이 함께 늘어
# "눌렀는데 한참 멈춘 것처럼" 보인다. 확인 후 불러오면 기다릴 각오가 된다.
# 700곡 정도는 그냥 떠야 하므로 선을 1000 에 둔다.
LARGE_FOLDER_THRESHOLD = 1000
