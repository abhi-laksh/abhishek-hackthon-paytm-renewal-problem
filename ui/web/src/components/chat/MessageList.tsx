import { useEffect, useRef } from 'react'

import { AnswerBubble } from './AnswerBubble'
import { AssistantBubble, Spinner, UserBubble } from './Bubbles'
import { ReplyBubble, ReplyErrorBubble } from './ReplyBubble'
import type { ChatMessage } from './types'

interface MessageListProps {
  messages: ChatMessage[]
  busy: boolean
  onRetry: (key: number) => void
}

function renderMessage(m: ChatMessage, busy: boolean, onRetry: (key: number) => void) {
  switch (m.kind) {
    case 'user':
      return <UserBubble key={m.key}>{m.text}</UserBubble>
    case 'pending':
      return (
        <AssistantBubble key={m.key}>
          <Spinner label="Checking the records…" />
        </AssistantBubble>
      )
    case 'answer':
      return <AnswerBubble key={m.key} answer={m.answer} match={m.match} />
    case 'clarify':
      return (
        <AssistantBubble key={m.key}>
          <p className="text-sm leading-relaxed">{m.text}</p>
        </AssistantBubble>
      )
    case 'reply':
      return <ReplyBubble key={m.key} result={m.result} />
    case 'error':
      return <ReplyErrorBubble key={m.key} error={m.error} disabled={busy} onRetry={() => onRetry(m.key)} />
  }
}

export function MessageList({ messages, busy, onRetry }: MessageListProps) {
  const endRef = useRef<HTMLDivElement>(null)
  useEffect(() => {
    endRef.current?.scrollIntoView({ block: 'end' })
  }, [messages])

  return (
    <div className="flex flex-1 flex-col gap-3 py-4" aria-live="polite" aria-label="Conversation">
      {messages.map((m) => renderMessage(m, busy, onRetry))}
      <div ref={endRef} />
    </div>
  )
}
