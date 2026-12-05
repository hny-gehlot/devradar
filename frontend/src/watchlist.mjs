export const WATCHLIST_KEY = 'devradar-watchlist-v1'
export const WATCHLIST_LIMIT = 100

export function normalizeRepository(value) {
  if (typeof value !== 'string') return null
  const name = value.trim()
  if (name.length > 140 || !/^[A-Za-z0-9-]+\/[A-Za-z0-9_.-]+$/.test(name)) return null
  if (['.', '..'].includes(name.split('/')[1])) return null
  return name.toLowerCase()
}

export function parseWatchlist(raw) {
  try {
    const values = JSON.parse(raw || '[]')
    if (!Array.isArray(values)) return []
    return [...new Set(values.map(normalizeRepository).filter(Boolean))].slice(0, WATCHLIST_LIMIT)
  } catch {
    return []
  }
}

export function toggleRepository(items, value) {
  const name = normalizeRepository(value)
  if (!name) return items
  if (items.includes(name)) return items.filter(item => item !== name)
  if (items.length >= WATCHLIST_LIMIT) return items
  return [...items, name]
}
