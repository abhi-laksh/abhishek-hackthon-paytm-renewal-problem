import { useCallback, useRef, useState } from 'react'

import { chat, errorMessage, type Challenge, type ChatContext, type ChatResponse, type Turn } from '@/lib/api'
import type { ChatMessage } from './types'

interface UseChat {
  messages: ChatMessage[]
  busy: boolean
  context: ChatContext | null
  followedUp: boolean
  send: (text: string) => void
  retry: (key: number) => void
}

// What each side said, for Gemini's wording only (so it does not repeat itself or greet twice).
function toTurns(messages: ChatMessage[]): Turn[] {
  return messages.flatMap((m): Turn[] => {
    if (m.kind === 'user') return [{ role: 'user', text: m.text }]
    if (m.kind === 'clarify') return [{ role: 'chief', text: m.text }]
    if (m.kind === 'answer') return [{ role: 'chief', text: m.answer.summary }]
    if (m.kind === 'reply') return [{ role: 'chief', text: m.result.reply }]
    return []
  })
}

function toMessage(key: number, res: ChatResponse): ChatMessage {
  if (res.kind === 'answer')
    return { key, kind: 'answer', answer: res.answer, match: { asker: res.asker, time: res.time, nearest: res.nearest, viaGemini: res.understood !== null } }
  if (res.kind === 'clarify') return { key, kind: 'clarify', text: res.text }
  return { key, kind: 'reply', result: res }
}

// One free-text conversation. The server works out who is asking and when; later messages are
// follow-ups on that question until a message names someone or a time again.
export function useChat(challenge: Challenge): UseChat {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [busy, setBusy] = useState(false)
  const [context, setContext] = useState<ChatContext | null>(null)
  const [followedUp, setFollowedUp] = useState(false)
  const counter = useRef(0)
  const since = useRef<string[]>([]) // user messages since the last answer
  const nextKey = () => (counter.current += 1)

  const patch = useCallback((key: number, next: ChatMessage) => {
    setMessages((prev) => prev.map((m) => (m.key === key ? next : m)))
  }, [])

  const run = useCallback(
    (text: string, key: number) => {
      setBusy(true)
      const history = since.current.filter((m) => m !== text)
      since.current = [...history, text]
      chat(challenge, text, context, history, toTurns(messages))
        .then(
          (res) => {
            patch(key, toMessage(key, res))
            if (res.kind === 'answer') {
              since.current = []
              setContext({ challenge: res.challenge, q: res.q })
              setFollowedUp(false)
            } else if (res.kind === 'reply') {
              setFollowedUp(true)
            }
          },
          (err: unknown) => patch(key, { key, kind: 'error', error: errorMessage(err), message: text }),
        )
        .finally(() => setBusy(false))
    },
    [challenge, context, messages, patch],
  )

  const send = useCallback(
    (text: string) => {
      const trimmed = text.trim()
      if (!trimmed || busy) return
      const key = nextKey()
      setMessages((prev) => [...prev, { key: nextKey(), kind: 'user', text: trimmed }, { key, kind: 'pending' }])
      run(trimmed, key)
    },
    [busy, run],
  )

  const retry = useCallback(
    (key: number) => {
      const failed = messages.find((m) => m.key === key)
      if (busy || !failed || failed.kind !== 'error') return
      patch(key, { key, kind: 'pending' })
      run(failed.message, key)
    },
    [busy, messages, patch, run],
  )

  return { messages, busy, context, followedUp, send, retry }
}
