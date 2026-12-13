// Typed fetch helpers for the Chief API (Python, proxied at /api by Vite).
// Every helper throws Error(<message from the API body>) on a non-2xx status,
// so callers can show the API's own words in an Alert.

export type Challenge = 'mira' | 'renewal'

export interface Health {
  ok: boolean
  gemini: boolean
  model: string
  size: number
  challenges: Challenge[]
}

export interface Question {
  id: string
  at: string
  time: string
  who: string
  text: string
  org: string
}

export interface QuestionsResponse {
  challenge: Challenge
  title: string
  questions: Question[]
}

export type JsonValue =
  | string
  | number
  | boolean
  | null
  | JsonValue[]
  | { [key: string]: JsonValue }

export interface EvidenceItem {
  id: string
  table: string
  label: string
  fields: Record<string, JsonValue>
}

export interface AnswerResponse {
  id: string
  challenge: Challenge
  question: Question
  summary: string
  groups: Record<string, JsonValue>
  evidence: EvidenceItem[]
}

export interface AskCheck {
  passed: boolean
  unknown_ids: string[]
  unknown_numbers: string[]
  checked_ids: number
  checked_numbers: number
}

export interface AskResponse {
  reply: string
  check: AskCheck
  fallback: string
  model: string
  tokens: { in: number; out: number }
}

const SERVER_DOWN =
  "Can't reach the Chief server. Start it with: python3 ui/api/server.py (from the hackathon folder), then press Try again."
// The dev proxy answers 502/504 when the Python API is not running.
const PROXY_DOWN = new Set([502, 503, 504])

async function readError(res: Response): Promise<string> {
  const raw = await res.text().catch(() => '')
  try {
    const body: unknown = JSON.parse(raw)
    if (body && typeof body === 'object' && 'error' in body) {
      return String((body as { error: unknown }).error)
    }
  } catch {
    // Body was not JSON; fall through to the raw text.
  }
  // Our API always sends {error}; a bare 502/503/504 comes from the dev proxy when the API is down.
  if (PROXY_DOWN.has(res.status)) return SERVER_DOWN
  return raw.trim() || `HTTP ${res.status} ${res.statusText}`
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(path, init)
  } catch (err: unknown) {
    const reason = err instanceof Error ? err.message : String(err)
    throw new Error(`${SERVER_DOWN} (${reason})`)
  }
  if (!res.ok) {
    throw new Error(await readError(res))
  }
  return (await res.json()) as T
}

export function getHealth(): Promise<Health> {
  return request<Health>('/api/health')
}

export function getQuestions(challenge: Challenge): Promise<QuestionsResponse> {
  return request<QuestionsResponse>(`/api/questions?challenge=${encodeURIComponent(challenge)}`)
}

export function getAnswer(challenge: Challenge, questionId: string): Promise<AnswerResponse> {
  const params = new URLSearchParams({ challenge, q: questionId })
  return request<AnswerResponse>(`/api/answer?${params.toString()}`)
}

export function ask(challenge: Challenge, questionId: string, message: string): Promise<AskResponse> {
  return request<AskResponse>('/api/ask', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ challenge, q: questionId, message }),
  })
}

export interface ChatContext {
  challenge: Challenge
  q: string
}

export type ChatResponse =
  | { kind: 'answer'; challenge: Challenge; q: string; answer: AnswerResponse; asker: string; time: string; nearest: string | null; understood: { person: string | null; time: string | null } | null }
  | { kind: 'clarify'; text: string }
  | ({ kind: 'reply'; challenge: Challenge; q: string } & AskResponse)

// Free text in, plain code decides who/when (no AI); follow-ups go to Gemini and are checked by code.
export interface Turn {
  role: 'user' | 'chief'
  text: string
}

export function chat(
  challenge: Challenge,
  message: string,
  context: ChatContext | null,
  history: string[],
  transcript: Turn[],
): Promise<ChatResponse> {
  return request<ChatResponse>('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ challenge, message, context, history, transcript }),
  })
}

export function errorMessage(err: unknown): string {
  return err instanceof Error ? err.message : String(err)
}
