/**
 * 로컬 파일 ↔ 제공자 트랙 매칭.
 *
 * 자동 태그의 매칭 확인 화면이 두 군데(AutoTagDialog, SpotifySearchDialog)라
 * 같은 코드가 둘로 갈라져 있었다. 디스크 번호를 빠뜨린 결함도 똑같이 둘 다에
 * 있었으므로, 여기 하나로 모은다.
 */

/** 제공자마다 번호를 문자열로 주기도 한다. 0 은 "번호 없음" 이다. */
export const discNo = (t) => Number(t?.disc_no) || 0
export const trackNo = (t) => Number(t?.track_no) || 0

/** 디스크 → 트랙 → 파일명 순. 번호 없는 쪽은 뒤로 민다. */
export function byDiscTrack(a, b) {
  const d = (discNo(a) || 1) - (discNo(b) || 1)
  if (d) return d
  const ta = trackNo(a) || Infinity
  const tb = trackNo(b) || Infinity
  if (ta !== tb) return ta - tb
  return (a?.filename || a?.title || '').localeCompare(b?.filename || b?.title || '')
}

/** 화면에 보일 `1-03`. 트랙 번호가 없으면 빈 칸이다. */
export function discTrackLabel(t) {
  if (!t || !trackNo(t)) return ''
  return `${discNo(t) || 1}-${String(trackNo(t)).padStart(2, '0')}`
}

/**
 * 트랙 한 장의 디스크·트랙 번호를 **칸 두 개로 나눠** 돌려준다.
 * 번호가 없으면 `null`.
 */
export function splitNums(t) {
  if (!trackNo(t)) return null
  return { disc: String(discNo(t) || 1), track: String(trackNo(t)).padStart(2, '0') }
}

/**
 * 목록의 디스크·트랙 칸에 찍을 값 — `{ disc, track }`.
 *
 * 디스크가 빠지면 1번 디스크 1번 트랙과 2번 디스크 1번 트랙이 똑같이 `01` 로
 * 보여 구분이 안 된다. 기준은 로컬 파일(이 행이 손댈 대상)이고, 짝이 없는
 * 제공자 트랙만 있는 행은 그쪽 번호를 쓴다. 양쪽 다 번호가 없으면 순번이다.
 */
export function rowNums(m, index) {
  return splitNums(m?.local) || splitNums(m?.remote) || { disc: '', track: `${index + 1}` }
}

/** 디스크·트랙 번호가 실제로 바뀌는 행인가 (적용하면 파일에 쓰인다) */
export function discTrackChanged(m) {
  if (!m?.local || !m?.remote || !trackNo(m.remote)) return false
  return discTrackLabel(m.local) !== discTrackLabel(m.remote)
}

/**
 * 로컬 파일 목록과 제공자 트랙 목록을 짝지어 `{ local, remote }` 배열로 돌려준다.
 * 결과는 디스크 → 트랙 순으로 정렬돼 있다.
 */
export function matchTracks(localFiles, remoteTracks) {
  const locals = [...(localFiles || [])].sort(byDiscTrack)
  const remote = [...(remoteTracks || [])].sort(byDiscTrack)
  const matches = []
  // 같은 제목의 트랙이 디스크마다 있을 수 있다(Intro, Interlude …). 제목을 키로
  // 쓰면 뒤엣것이 "이미 쓴 트랙" 으로 보여 목록에서 통째로 사라진다 — 객체 자체로 센다.
  const usedRemote = new Set()

  // 디스크 번호는 **양쪽 다 갖고 있을 때만** 매칭 조건에 넣는다. 한쪽만 있으면
  // 2번 디스크가 통째로 어긋나느니 트랙 번호만 보는 편이 낫다.
  const useDisc = locals.some(discNo) && remote.some(discNo)
  const sameSlot = (a, b) =>
    trackNo(a) === trackNo(b) && (!useDisc || (discNo(a) || 1) === (discNo(b) || 1))

  for (const local of locals) {
    let rm = null
    if (trackNo(local)) rm = remote.find(r => !usedRemote.has(r) && sameSlot(r, local))
    if (rm) usedRemote.add(rm)
    matches.push({ local, remote: rm || null })
  }

  // 남은 트랙으로 빈자리를 메운다. 다만 디스크를 보고 있는 중이라면, 번호가 있는
  // 로컬 파일에는 **같은 디스크의** 트랙만 넣는다 — 1번 디스크 트랙을 2번 디스크
  // 파일에 써 넣는 일이 없어야 한다.
  const unmatched = remote.filter(r => !usedRemote.has(r))
  for (const m of matches) {
    if (m.remote) continue
    const numbered = useDisc && trackNo(m.local)
    const i = numbered
      ? unmatched.findIndex(r => (discNo(r) || 1) === (discNo(m.local) || 1))
      : (unmatched.length ? 0 : -1)
    if (i >= 0) m.remote = unmatched.splice(i, 1)[0]
  }
  for (const r of unmatched) matches.push({ local: null, remote: r })

  // 빈자리 메우기로 붙은 행까지 포함해 다시 디스크-트랙 순으로 세운다
  return matches.sort((x, y) => byDiscTrack(x.remote || x.local, y.remote || y.local))
}
