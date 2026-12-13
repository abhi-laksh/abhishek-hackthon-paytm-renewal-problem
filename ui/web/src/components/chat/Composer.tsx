import { useEffect, useRef, useState } from 'react'
import { Loader2, SendHorizontal } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'

interface ComposerProps {
  suggestions: string[]
  busy: boolean
  disabled: boolean
  placeholder: string
  onSend: (text: string) => void
}

export function Composer({ suggestions, busy, disabled, placeholder, onSend }: ComposerProps) {
  const [text, setText] = useState('')
  const ref = useRef<HTMLTextAreaElement>(null)

  // Return focus to the box once a reply (or error) has arrived.
  useEffect(() => {
    if (!busy && !disabled) ref.current?.focus()
  }, [busy, disabled])

  function submit(value: string) {
    if (!value.trim() || busy || disabled) return
    onSend(value)
    setText('')
  }

  return (
    <div className="bg-background sticky bottom-0 flex flex-col gap-2 border-t py-3">
      {suggestions.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {suggestions.map((s) => (
            <Button key={s} variant="outline" size="sm" className="rounded-full" disabled={busy || disabled} onClick={() => submit(s)}>
              {s}
            </Button>
          ))}
        </div>
      )}
      <div className="flex items-end gap-2">
        <label htmlFor="chat-input" className="sr-only">
          Ask Chief a follow-up question
        </label>
        <Textarea
          id="chat-input"
          ref={ref}
          value={text}
          rows={2}
          disabled={busy || disabled}
          placeholder={placeholder}
          className="bg-card min-h-0 flex-1 resize-none"
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault()
              submit(text)
            }
          }}
        />
        <Button onClick={() => submit(text)} disabled={busy || disabled || !text.trim()}>
          {busy ? <Loader2 className="animate-spin" /> : <SendHorizontal />}
          Send
        </Button>
      </div>
    </div>
  )
}
