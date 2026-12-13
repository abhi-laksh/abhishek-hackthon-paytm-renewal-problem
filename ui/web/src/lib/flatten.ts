import type { JsonValue } from '@/lib/api'

export interface FlatRow {
  key: string
  value: JsonValue
}

function isPlainObject(value: JsonValue): value is { [key: string]: JsonValue } {
  return value !== null && typeof value === 'object' && !Array.isArray(value)
}

// Flattens nested objects to dotted keys (a.b.c). Arrays of scalars stay as one row.
export function flatten(value: JsonValue, prefix = ''): FlatRow[] {
  if (!isPlainObject(value)) return [{ key: prefix || '(value)', value }]
  const entries = Object.entries(value)
  if (entries.length === 0) return [{ key: prefix || '(empty)', value: null }]
  return entries.flatMap(([k, v]) => {
    const key = prefix ? `${prefix}.${k}` : k
    return isPlainObject(v) ? flatten(v, key) : [{ key, value: v }]
  })
}

export function formatValue(value: JsonValue): string {
  if (value === null) return 'null'
  if (typeof value === 'string') return value
  if (typeof value === 'number' || typeof value === 'boolean') return String(value)
  return JSON.stringify(value)
}
