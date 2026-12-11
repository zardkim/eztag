# 메타데이터 · 가사 provider 정리

eztag가 붙어 있는 외부 소스 10곳이 **무엇을 줄 수 있고**, **지금 무엇을 가져오고 있으며**,
**어떤 형식으로 들어오는지** 정리한 문서다. 코드 기준: `backend/app/core/metadata/`.

마지막 확인: 2026-12-10 (v0.19.0)

---

## 1. provider 한눈에

| provider | 종류 | 접근 방식 | 인증 | 설정 키 | 기본값 | 제한 |
|---|---|---|---|---|---|---|
| Spotify | 메타데이터 | 공식 API (spotipy) | Client ID/Secret **필수** | `spotify_enabled`, `spotify_client_id`, `spotify_client_secret` | ON | API 쿼터 |

> **Spotify 현황(2026-12)**: 자격증명이 없어 동작 검증이 불가능하다. 키가 비어 있으면
> 백엔드가 건너뛰고(`_spotify_enabled`) 프런트 소스 목록에서도 빠진다. 키를 넣으면 다시 나타난다.
| Apple Music | 메타데이터 | **HTML 파싱** | 없음 | `apple_music_enabled`, `apple_music_storefront` | OFF (kr) | — |
| Apple Music Classical | 메타데이터 | **HTML 파싱** | 없음 | `apple_music_classical_enabled`, `..._storefront` | OFF (us) | — |
| Melon | 메타데이터 | **HTML 파싱** | 없음 | `melon_enabled` | ON | — |
| Bugs | 메타데이터 | **HTML 파싱** | 없음 | `bugs_enabled` | ON | — |
| Discogs | 메타데이터 | 공식 API | 토큰 **선택** | `discogs_enabled`, `discogs_token` | OFF | 25/분 (토큰 시 60) |
| MusicBrainz | 메타데이터 | 공식 API | 없음 (UA 필수) | `musicbrainz_enabled` | OFF | **1초당 1회** |
| 알송(Alsong) | 가사 | **비공식 SOAP API** | 없음 | `lrc_primary_source` / `lrc_fallback_source` | primary | — |
| Bugs 가사 | 가사 | HTML + 내부 API | 내장 api_key | 〃 | fallback | — |
| LRCLIB | 가사 | 공식 API | 없음 | 〃 | 선택 | — |

> **HTML 파싱 4곳(Apple Music ×2, Melon, Bugs)은 사이트 개편에 깨진다.** 값이 갑자기
> 비면 선택자부터 의심할 것. 알송은 비공식 SOAP이라 fallback 용도로만 쓰도록 주석에 명시돼 있다.

---

## 2. 공통 응답 필드 사전

provider 모듈은 아래 이름으로 값을 맞춰 돌려준다. 이름·형식이 다르면 매칭(`matcher.py`)과
적용(`/metadata/apply*`)이 어긋나므로 **새 provider를 붙일 때 이 표를 따른다.**

| 필드 | 타입 | 형식 · 규칙 | 예시 |
|---|---|---|---|
| `provider` | str | provider 식별자 (소문자 스네이크) | `"bugs"`, `"musicbrainz"` |
| `type` | str | `"album"` \| `"track"` (검색 결과에만) | `"album"` |
| `provider_id` | str | 그 provider의 앨범/트랙 고유 ID. **`/metadata/album-tracks` 에 그대로 되돌려 보냄** | `"8286615"` |
| `title` | str | 곡명 (트랙) 또는 앨범명 (앨범 검색) | `"Palette"` |
| `artist` | str | 아티스트. 복수는 **`", "` 로 연결** | `"IU, G-DRAGON"` |
| `album_artist` | str | 앨범 아티스트 | `"IU"` |
| `album_title` | str | 앨범명 | `"Palette"` |
| `album_type` | str | `album` \| `single` \| `compilation` (소문자) | `"single"` |
| `track_no` | int | 1부터 | `3` |
| `disc_no` | int | 1부터. 없으면 `1` | `2` |
| `total_tracks` | int | 앨범 전체 곡 수 | `10` |
| `year` | int | 4자리. 범위 밖이면 `None` | `2017` |
| `release_date` | str | **`YYYY-MM-DD`** 우선, 없으면 `YYYY` | `"2017-04-21"` |
| `genre` | str | 문자열. 복수는 `", "` 연결 | `"Pop, Stage & Screen"` |
| `label` | str | 레이블/유통사 | `"RCA Victor, Legacy"` |
| `isrc` | str | 국제표준녹음코드 | `"KRA381700113"` |
| `duration` | float | **초(seconds)**, 소수 2자리 | `215.07` |
| `cover_url` | str | 원본 이미지 **절대 URL** | `https://…/1000.jpg` |

### provider 고유 필드

| 필드 | 있는 곳 | 비고 |
|---|---|---|
| `source` | **Spotify만** | 다른 provider의 `provider`에 해당 — ⚠ 아래 6-1 참고 |
| `spotify_id`, `spotify_url` | Spotify | |
| `apple_url` | Apple Music ×2 | |
| `melon_url` | Melon | |
| `genres` (복수형, **list**) | Spotify 앨범 | 트랙은 `genre` (문자열) — ⚠ 6-2 |
| `explicit`, `popularity`, `preview_url` | Spotify, Apple Music | |
| `work_name`, `movement_name` | Apple Music Classical | 클래식 작품/악장 |
| `country`, `barcode`, `disc_count` | MusicBrainz | |
| `country`, `format` | Discogs | |
| `is_title_track` | Bugs | 타이틀곡 표시 |

---

## 3. provider별로 **실제 가져오는** 항목

`○` = 가져옴 · `△` = 상세 조회(`get_album_tracks`)에서만 · `–` = 안 가져옴

| 필드 | Spotify | Apple Music | AM Classical | Melon | Bugs | Discogs | MusicBrainz |
|---|:--:|:--:|:--:|:--:|:--:|:--:|:--:|
| title | ○ | ○ | ○ | ○ | ○ | ○ | ○ |
| artist | ○ | ○ | ○ | ○ | ○ | ○ | ○ |
| album_artist | ○ | ○ | ○ | △ | △ | ○ | ○ |
| album_title | ○ | △ | △ | △ | △ | ○ | ○ |
| album_type | ○ | – | – | ○ | ○ | ○ | ○ |
| track_no | ○ | ○ | ○ | △ | △ | ○ | ○ |
| disc_no | ○ | ○ | ○ | △ | △ | ○ | ○ |
| total_tracks | ○ | ○ | ○ | △ | △ | △ | ○ |
| year | ○ | △ | △ | ○ | ○ | ○ | ○ |
| release_date | ○ | △ | △ | ○ | ○ | ○ | ○ |
| genre | ○ | △ | △ | △ | △ | ○ | – |
| label | △ | △ | △ | △ | △ | ○ | ○ |
| isrc | ○ | – | – | – | – | – | ○ |
| duration | ○ | – | – | – | – | ○ | ○ |
| cover_url | ○ | ○ | ○ | ○ | ○ | △ | ○ |

> `total_tracks` 는 Melon·Bugs의 경우 응답에 있는 값이 아니라 **받아온 트랙 수를 세어**
> 채운다(`len(tracks)`). 앨범 상세를 받아야 값이 생긴다.

### 커버 이미지 해상도 규칙

| provider | 규칙 |
|---|---|
| Spotify | `images[0]` (대개 640px) |
| Apple Music ×2 | artwork 템플릿의 `{w}x{h}` → **`600x600bb.jpg`** 로 치환 |
| Melon | URL의 `resize/\d+` → **`resize/500`** 로 치환 |
| Bugs | 경로의 `album/images/\d+` → **`album/images/1000`** 로 치환 (검색 결과 130px → 1000px) |
| Discogs | 상세 조회의 `images[]` 중 `type=="primary"`. **검색 결과에는 비어 있음 — 토큰 필요** |
| MusicBrainz | Cover Art Archive `…/release/{mbid}/front-500`. **커버가 없는 릴리스는 404** |

---

## 4. 가사(LRC) provider

셋 다 인터페이스가 같다: `fetch_lrc_for_file(file_path, artist, title) -> dict`

**반환:** `{"status": ..., "lrc_path": ..., "message": ...}`

| status | 뜻 |
|---|---|
| `ok` | 싱크 가사를 받아 `.lrc` 저장 |
| `no_sync` | 가사는 찾았으나 **타임스탬프가 없어** 저장하지 않음 |
| `not_found` | 검색 결과 없음 |
| `error` | 네트워크/파싱 실패 |

**저장 위치:** 오디오 파일과 **같은 폴더**에 `{파일명}.lrc` (`p.with_suffix(".lrc")`)
**형식:** 표준 LRC — `[mm:ss.xx] 가사`

| provider | 출처 | 특징 |
|---|---|---|
| 알송 | `lyrics.alsong.co.kr` SOAP | 한국 가요 싱크 품질 최상. **비공식 API**, 2019년 이후 `encData` 토큰 필요 |
| Bugs | 검색 HTML → `api.bugs.co.kr/3/tracks/{id}/lyrics` | JSON 검색 API가 403이라 HTML 파싱으로 우회 |
| LRCLIB | `lrclib.net/api/search` | 공개 API, 응답이 **camelCase**(`syncedLyrics`, `artistName`). 외국곡에 강함 |

순서는 `lrc_primary_source`(기본 `alsong`) → `lrc_fallback_source`(기본 `bugs`)로 설정한다.

---

## 5. 파일에 **실제로 기록되는** 항목

검색 결과에 값이 있어도, 적용 API가 받는 필드만 파일에 쓰인다.

**`/metadata/apply/{id}`, `/metadata/apply-by-path` 가 받는 12개**
`title` `artist` `album_artist` `album_title` `track_no` `disc_no` `total_tracks`
`year` `release_date` `genre` `label` `cover_url`

**`/browse/write-tags` 는 여기에 2개 추가** → `lyrics` `comment`

### 포맷별 태그 매핑 (`tag_writer.py`)

> 더 자세한 포맷별 대응표(Mp3tag 호환 표기 포함)는 [`태그 필드 매핑.md`](./태그%20필드%20매핑.md) 참조.

| 필드 | MP3 (ID3v2) | FLAC/OGG (Vorbis) | M4A/MP4 (atom) |
|---|---|---|---|
| title | `TIT2` | `title` | `©nam` |
| artist | `TPE1` | `artist` | `©ART` |
| album_artist | `TPE2` | `albumartist` | `aART` |
| album_title | `TALB` | `album` | `©alb` |
| genre | `TCON` | `genre` | `©gen` |
| label | `TPUB` | `organization` | `©pub` |
| track_no/total | `TRCK` (`n/total`) | `tracknumber` | `trkn` (튜플) |
| disc_no | `TPOS` | `discnumber` | `disk` (튜플) |
| year/release_date | `TDRC` | `date` | `©day` |
| lyrics | `USLT` | `lyrics` | `©lyr` |
| comment | `COMM` | `comment` | `©cmt` |
| 커버 | `APIC` (Front Cover, type 3) | picture | `covr` |

> ⚠ **검색 결과에는 있지만 파일에 쓰이지 않는 값**: `isrc`, `duration`, `explicit`,
> `popularity`, `preview_url`, `barcode`, `country`, `format`, `work_name`,
> `movement_name`, `is_title_track`.
> `isrc`·`duration`은 **DB(`tracks` 테이블)에는 컬럼이 있고** 파일 스캔으로 채워지지만,
> provider 값으로 덮어쓰지는 않는다.

---

## 6. 알려진 불일치 · 주의점

### 6-1. Spotify만 `source`, 나머지는 `provider`
`spotify.py`는 `{"source": "spotify"}`를, 다른 6곳은 `{"provider": "..."}`를 쓴다.
provider 이름으로 분기하는 코드는 **두 키를 모두 봐야 한다.**

### 6-2. `genre`(문자열) vs `genres`(리스트)
Spotify 앨범 결과만 `genres`를 **리스트**로 준다. 나머지는 전부 `genre` 문자열이다.
태그에 쓸 때는 문자열이어야 하므로 리스트는 `", "`로 합쳐야 한다.

### 6-3. 트랙 단위 검색이 없는 provider
Discogs에는 트랙 검색 API가 없어, `search_tracks()`가 **앨범을 먼저 찾고 그 트랙 목록에서
제목으로 추려낸다.** 그만큼 느리고(요청 여러 번) 정확도도 앨범 검색에 의존한다.

### 6-4. MusicBrainz 검색은 쿼리를 두 번 던진다
제목만으로는 동명 앨범이, 원문만으로는 에디션 수식어 때문에 엉뚱한 앨범이 올라온다.
`release:"핵심제목" AND <에디션 토큰>` 과 원문을 합쳐 쓰며, **1초당 1회 제한을 모듈 안에서
직접 지킨다**(초과 시 503 → 빈 결과라 "결과 없음"과 구분이 안 되기 때문).

### 6-5. Discogs 검색 결과에는 커버가 없다
토큰 없이 검색하면 `cover_image`·`thumb`이 **빈 문자열**로 온다(이미지가 17장 있는
릴리스도 동일). 썸네일을 보려면 토큰이 필요하다. 앨범을 선택해 적용할 때는 토큰 없이도
상세 조회에서 커버를 받아 정상 삽입된다.

### 6-6. 커버 다운로드에는 User-Agent가 필수
Discogs 이미지 CDN(`i.discogs.com`)은 UA 없는 요청에 **403**을 준다.
백엔드는 `_fetch_image()` 한 곳으로 모아 UA를 붙여 받는다.

---

## 7. 새 provider를 붙일 때 체크리스트

등록 지점이 흩어져 있어 **한 곳만 빠뜨려도 조용히 안 보인다.**

**백엔드 (4곳)**
1. `app/core/metadata/<name>.py` — `search_albums` / `search_tracks` / `get_album_tracks`
2. `app/core/config_store.py` — `<name>_enabled` (+ 키/토큰)
3. `app/api/metadata.py` — `/search` 분기
4. `app/api/metadata.py` — `/album-tracks` 분기 + `_search_tracks_by_providers` 분기

**프런트 (6곳)**
5. `components/AutoTagDialog.vue` — `PROVIDER_META`, 뱃지색, 설정 매핑,
   **`albProviders`의 하드코딩 허용목록** ← 빠뜨리면 provider가 조용히 안 보인다
6. `components/SpotifySearchDialog.vue` — `PROVIDER_META`, 라벨, 뱃지색, 설정 매핑, 기본값
7. `views/Browser.vue` — `PROVIDER` 맵, 설정 매핑
8. `components/WizardDialog.vue` — provider 목록
9. `views/Settings.vue` — provider 목록 + ON/OFF 토글
10. `frontend/public/logo/<name>.svg` — 없으면 깨진 이미지가 뜬다

가장 최근에 추가된 `discogs` / `musicbrainz`를 grep하면 그 결과가 곧 체크리스트다.

---

## 가져오지만 파일에 기록하지 않는 항목 (2026-12-11 결정)

provider 가 주는 값 중 태그로 기록되지 않는 것들이다. 정리계획 5단계에서
하나씩 보고 아래와 같이 정했다.

### 기록하기로 한 것

| 항목 | 주는 provider | 쓰는 곳 |
|---|---|---|
| `isrc` | Spotify · MusicBrainz | MP3 `TSRC` · FLAC/OGG `ISRC` · M4A `----:com.apple.iTunes:ISRC` |

표준 프레임이 있고, **리더는 예전부터 네 포맷 모두에서 읽고 있었다.** 쓰기만 없어서
provider 가 준 값이 버려지고 있었다. 자동 태그에도 포함된다.

> M4A 의 자유형식 atom 은 mutagen 이 `MP4FreeForm`(bytes 서브클래스)으로 돌려준다.
> 리더가 이를 `str()` 하고 있어 `b'USRC...'` 가 그대로 나왔다 — 같이 고쳤다.
> `label` 도 같은 경로를 탄다.

### 참고용으로 두는 것 (기록하지 않음)

| 항목 | 이유 |
|---|---|
| `provider_id` | 앨범 상세 조회용 식별자다. 태그가 아니다. |
| `duration` | 파일 자체에서 읽는 값이다. provider 값을 덮어쓸 이유가 없다. |
| `album_type` · `country` · `barcode` · `format` · `disc_count` | 발매 정보. 널리 쓰이는 표준 프레임이 없다. |
| `explicit` | iTunes `rtng` 가 있으나 의미가 달라 오해를 부른다. |
| `apple_url` · `melon_url` · `spotify_url` | 출처 링크. 태그 프레임이 아니다. |
| `popularity` · `preview_url` | Spotify 전용 수치/링크. 시간이 지나면 틀린 값이 된다. |
| `work_name` · `movement_name` | Apple Classical 전용. 지원 플레이어가 적다. |

이 항목들은 **검색 결과 화면에서 곡을 고르는 데 쓰인다** — 버리지 않고 그대로 준다.
다만 파일에는 쓰지 않는다.

### 없어진 것

`genres`(리스트)는 경계에서 `genre`(문자열)로 바꾼 뒤 키를 지운다. 같은 뜻의 키가
둘이면 호출부가 어느 쪽을 보는지 갈린다.
