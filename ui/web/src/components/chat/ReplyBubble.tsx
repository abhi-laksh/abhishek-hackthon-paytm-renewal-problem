import { RotateCcw } from 'lucide-react'

import { ErrorAlert } from '@/components/ErrorAlert'
import { Button } from '@/components/ui/button'
import type { AskResponse } from '@/lib/api'
import { AssistantBubble } from './Bubbles'

// Code checks every ID and number in Gemini's reply; if the check fails, Chief's own checked answer is shown.
export function ReplyBubble({ result }: { result: AskResponse }) {
  return (
    <AssistantBubble>
      <p className="leading-relaxed whitespace-pre-wrap">{result.check.passed ? result.reply : result.fallback}</p>
    </AssistantBubble>
  )
}

interface ReplyErrorProps {
  error: string
  disabled: boolean
  onRetry: () => void
}

export function ReplyErrorBubble({ error, disabled, onRetry }: ReplyErrorProps) {
  return (
    <AssistantBubble>
      <ErrorAlert title="That did not work" message={error} />
      <Button variant="outline" size="sm" className="self-start" disabled={disabled} onClick={onRetry}>
        <RotateCcw /> Try again
      </Button>
    </AssistantBubble>
  )
}
