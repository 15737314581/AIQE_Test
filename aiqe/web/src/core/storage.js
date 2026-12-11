/**
 * 本地数据层：统一命名空间，替换为真实后端时只需改这里
 */
const NS = 'aiqe:'

export function read(key, fallback) {
  try {
    const raw = localStorage.getItem(NS + key)
    return raw === null ? fallback : JSON.parse(raw)
  } catch {
    return fallback
  }
}

export function write(key, value) {
  localStorage.setItem(NS + key, JSON.stringify(value))
}

export function remove(key) {
  localStorage.removeItem(NS + key)
}
