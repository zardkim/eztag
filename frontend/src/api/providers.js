/**
 * 메타데이터 provider 목록 — 백엔드가 정본이다.
 *
 * 예전에는 세 곳(AutoTagDialog, SpotifySearchDialog, Browser)이 provider 목록과
 * 활성 판정을 각자 들고 있었다. 백엔드 규칙과 어긋나면 "목록에는 뜨는데 고르면
 * 결과가 조용히 비는" 상태가 됐고, 폴백도 서로 달랐다(한 곳은 Spotify 포함).
 *
 * 이제 키·라벨·활성 여부는 `GET /api/metadata/providers` 에서 받고,
 * 로고와 색만 여기 둔다 — 그건 표현이라 백엔드가 알 필요가 없다.
 */
import client from './index.js'
import { ref } from 'vue'

// 표현(로고·색). short 는 뱃지처럼 폭이 좁은 자리에 쓴다.
export const PROVIDER_STYLE = {
  spotify: {
    logo: '/logo/spotify.jpg',
    activeBg: 'bg-green-50 dark:bg-green-900/30', activeText: 'text-green-700 dark:text-green-300',
    activeBorder: 'border-green-400 dark:border-green-600',
    badge: 'bg-green-100 dark:bg-green-900/40 text-green-600 dark:text-green-400',
  },
  bugs: {
    logo: '/logo/bugs.jpg',
    activeBg: 'bg-orange-50 dark:bg-orange-900/30', activeText: 'text-orange-700 dark:text-orange-300',
    activeBorder: 'border-orange-400 dark:border-orange-600',
    badge: 'bg-orange-100 dark:bg-orange-900/40 text-orange-600 dark:text-orange-400',
  },
  melon: {
    logo: '/logo/melon.jpg',
    activeBg: 'bg-emerald-50 dark:bg-emerald-900/30', activeText: 'text-emerald-700 dark:text-emerald-300',
    activeBorder: 'border-emerald-400 dark:border-emerald-600',
    badge: 'bg-emerald-100 dark:bg-emerald-900/40 text-emerald-600 dark:text-emerald-400',
  },
  apple_music: {
    logo: '/logo/apple%20music.jpg',
    activeBg: 'bg-red-50 dark:bg-red-900/30', activeText: 'text-red-700 dark:text-red-300',
    activeBorder: 'border-red-400 dark:border-red-600',
    badge: 'bg-red-100 dark:bg-red-900/40 text-red-600 dark:text-red-400',
  },
  apple_music_classical: {
    logo: '/logo/Apple%20Music%20Classical.jpg', short: 'AM Classical',
    activeBg: 'bg-pink-50 dark:bg-pink-900/30', activeText: 'text-pink-700 dark:text-pink-300',
    activeBorder: 'border-pink-400 dark:border-pink-600',
    badge: 'bg-pink-100 dark:bg-pink-900/40 text-pink-600 dark:text-pink-400',
  },
  discogs: {
    logo: '/logo/discogs.svg',
    activeBg: 'bg-neutral-100 dark:bg-neutral-800', activeText: 'text-neutral-800 dark:text-neutral-200',
    activeBorder: 'border-neutral-400 dark:border-neutral-500',
    badge: 'bg-neutral-200 dark:bg-neutral-700 text-neutral-700 dark:text-neutral-200',
  },
  musicbrainz: {
    logo: '/logo/musicbrainz.svg',
    activeBg: 'bg-fuchsia-50 dark:bg-fuchsia-900/30', activeText: 'text-fuchsia-700 dark:text-fuchsia-300',
    activeBorder: 'border-fuchsia-400 dark:border-fuchsia-600',
    badge: 'bg-fuchsia-100 dark:bg-fuchsia-900/40 text-fuchsia-600 dark:text-fuchsia-400',
  },
}

const FALLBACK_BADGE = 'bg-gray-100 dark:bg-gray-800 text-gray-500'

// 받아온 라벨 캐시. 템플릿의 providerLabel() 은 동기 호출이라 캐시가 필요하다.
// (검색 결과의 result.provider 는 목록에 없는 값일 수도 있다)
const labelCache = ref({})

function decorate(p) {
  const style = PROVIDER_STYLE[p.key] || {}
  return { ...p, ...style, badge: style.badge || FALLBACK_BADGE }
}

/**
 * 쓸 수 있는 provider 만 돌려준다. 로고·색이 합쳐진 객체다.
 * 백엔드를 못 읽으면 빈 배열이다 — 목록을 추측해서 띄우면
 * 골라도 결과가 비는 예전 문제로 되돌아간다.
 */
export async function fetchProviders() {
  try {
    const { data } = await client.get('/metadata/providers')
    const all = data?.providers ?? []
    const next = {}
    for (const p of all) next[p.key] = p.label
    labelCache.value = next
    return all.filter(p => p.enabled).map(decorate)
  } catch {
    return []
  }
}

/** 전체 목록(비활성 포함) — 설정 화면처럼 꺼진 것도 보여줄 때 쓴다. */
export async function fetchAllProviders() {
  try {
    const { data } = await client.get('/metadata/providers')
    return (data?.providers ?? []).map(decorate)
  } catch {
    return []
  }
}

export function providerLabel(key, { short = false } = {}) {
  if (!key) return ''
  if (short && PROVIDER_STYLE[key]?.short) return PROVIDER_STYLE[key].short
  return labelCache.value[key] || key
}

export function providerLogo(key) { return PROVIDER_STYLE[key]?.logo || null }

export function providerBadgeClass(key) {
  return PROVIDER_STYLE[key]?.badge || FALLBACK_BADGE
}

export function providerStyle(key) {
  return { label: providerLabel(key), ...(PROVIDER_STYLE[key] || {}) }
}
