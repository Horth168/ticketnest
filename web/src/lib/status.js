// Is TicketNest itself down? When a request fails because of the network or a server error, ask the API (and its
// database) directly. Only if that fails twice, while the website's own files still load, is it an outage on our
// side: components/Maintenance then covers the page and this file keeps checking until the API answers again.
// A visitor who simply lost their internet connection never sees the maintenance page.
import { useSyncExternalStore } from 'react'

const BASE = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '')
const RETRY_MS = 15_000
let down = false
let busy = false
let lostPage = false      // a page failed to load its data, so it must be loaded again afterwards
let timer = 0
const subs = new Set()

const wait = (ms) => new Promise((r) => setTimeout(r, ms))
function setDown(v) {
  if (down === v) return
  down = v
  subs.forEach((f) => f())
}

async function reach(url, good) {
  const stop = new AbortController()
  const t = setTimeout(() => stop.abort(), 10_000)
  try {
    return good(await fetch(url, { cache: 'no-store', signal: stop.signal }))
  } catch {
    return false
  } finally {
    clearTimeout(t)
  }
}
const apiUp = () => reach(`${BASE}/api/health/db`, (r) => r.status < 500)
const siteUp = () => reach(`/favicon.svg?ping=${Date.now()}`, (r) => r.ok)

export async function checkNow() {
  if (busy) return
  busy = true
  clearTimeout(timer)
  try {
    let up = await apiUp()
    if (!up && !down) { await wait(2500); up = await apiUp() }   // not for a short hiccup
    if (up) {
      const reload = down && lostPage
      lostPage = false
      // a page without its data is loaded again; otherwise just uncover it, so a half-filled form is kept
      if (reload) location.reload()
      else setDown(false)
    } else {
      if (!down && await siteUp()) setDown(true)
      if (!down) lostPage = false                                // the visitor's own connection
    }
  } finally {
    busy = false
    if (down) timer = setTimeout(checkNow, RETRY_MS + Math.random() * 5000)   // spread out, so we aren't flooded on return
  }
}

// Called by lib/api for every request that failed with no answer or a 5xx.
export function requestFailed(method) {
  if (method === 'GET') lostPage = true
  if (!down) checkNow()
}

export const useDown = () => useSyncExternalStore((f) => { subs.add(f); return () => subs.delete(f) }, () => down)
