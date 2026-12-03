// Concert pages start loading the moment a finger touches a concert card, so by the time the tap ends
// the real page is ready and the opening animation can grow the poster straight into it (no grey placeholder).
import { api } from './api'

const FRESH_MS = 15000
const cache = new Map()   // slug -> { at, promise, data }

export function prefetchConcert(slug) {
  const hit = cache.get(slug)
  if (hit && Date.now() - hit.at < FRESH_MS) return hit.promise
  const entry = { at: Date.now(), data: null, promise: null }
  entry.promise = api(`/api/concerts/${slug}`).then((d) => { entry.data = d; return d })
  entry.promise.catch(() => cache.delete(slug))
  cache.set(slug, entry)
  return entry.promise
}

export function cachedConcert(slug) {
  const hit = cache.get(slug)
  return hit && hit.data && Date.now() - hit.at < FRESH_MS ? hit.data : null
}
