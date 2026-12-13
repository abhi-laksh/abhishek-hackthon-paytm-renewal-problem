import { useEffect, useRef, useState } from 'react'
import { Loader2, RotateCcw, ShieldCheck, ShieldX, Sparkles } from 'lucide-react'

import { ErrorAlert } from '@/components/ErrorAlert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Separator } from '@/components/ui/separator'
import { Textarea } from '@/components/ui/textarea'
import { ask, errorMessage, type AskResponse, type Challenge } from '@/lib/api'

const SUGGESTIONS: Record<Challenge, string[]> = {
  mira: ['Why this gate?', 'Why not the pass in the other mail?', 'What should I do now?'],
  renewal: ['Is the price increase right?', 'Who still needs to approve?', 'What is the next step?'],
}

interface Exchange {
  id: number
  message: string
  result: AskResponse | null
  error: string | null
  pending: boolean
}

interface AskCardProps {
  challenge: Challenge
  questionId: string
}

export function AskCard({ challenge, questionId }: AskCardProps) {
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(false)
  const [history, setHistory] = useState<Exchange[]>([])
  const inputRef = useRef<HTMLTextAreaElement>(null)

  // Put the cursor back in the box once an answer (or error) arrives.
  useEffect(() => {
    if (!loading && history.length > 0) inputRef.current?.focus()
  }, [loading, history.length])

  async function submit(text: string) {
    const trimmed = text.trim()
    if (!trimmed || loading) return
    setLoading(true)
    setMessage('')
    const id = Date.now()
    const settle = (patch: Partial<Exchange>) =>
      setHistory((prev) => prev.map((ex) => (ex.id === id ? { ...ex, ...patch, pending: false } : ex)))
    setHistory((prev) => [{ id, message: trimmed, result: null, error: null, pending: true }, ...prev])
    try {
      settle({ result: await ask(challenge, questionId, trimmed) })
    } catch (err: unknown) {
      settle({ error: errorMessage(err) })
    } finally {
      setLoading(false)
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-sm font-medium">
          <Sparkles className="size-4" />
          Ask Chief (Gemini, then checked by code)
        </CardTitle>
        <CardDescription>
          Every ID and number in the reply must appear in the evidence above, or code rejects it.
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <div className="flex flex-wrap gap-2">
          {SUGGESTIONS[challenge].map((s) => (
            <Button key={s} variant="outline" size="sm" className="rounded-full" disabled={loading} onClick={() => void submit(s)}>
              {s}
            </Button>
          ))}
        </div>
        <Textarea
          ref={inputRef}
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault()
              void submit(message)
            }
          }}
          placeholder="Ask anything about this answer. Enter to send, Shift+Enter for a new line."
          className="bg-card min-h-20"
          disabled={loading}
        />
        <div className="flex justify-end">
          <Button onClick={() => void submit(message)} disabled={loading || !message.trim()}>
            {loading && <Loader2 className="animate-spin" />}
            {loading ? 'Asking…' : 'Ask'}
          </Button>
        </div>
        {history.length > 0 && <Separator />}
        {history.map((ex) => (
          <ExchangeView key={ex.id} exchange={ex} onRetry={() => void submit(ex.message)} retryDisabled={loading} />
        ))}
      </CardContent>
    </Card>
  )
}

interface ExchangeViewProps {
  exchange: Exchange
  onRetry: () => void
  retryDisabled: boolean
}

function ExchangeView({ exchange, onRetry, retryDisabled }: ExchangeViewProps) {
  return (
    <div className="animate-in fade-in flex flex-col gap-2 rounded-lg border p-3" aria-live="polite">
      <p className="text-muted-foreground text-xs">You asked: "{exchange.message}"</p>
      {exchange.pending && (
        <p className="text-muted-foreground flex items-center gap-2 text-sm" role="status">
          <Loader2 className="size-4 animate-spin" />
          Gemini is answering, then code will check every ID and number…
        </p>
      )}
      {exchange.error && (
        <>
          <ErrorAlert title="Ask failed" message={exchange.error} />
          <Button variant="outline" size="sm" className="self-start" onClick={onRetry} disabled={retryDisabled}>
            <RotateCcw /> Try again
          </Button>
        </>
      )}
      {exchange.result && <ReplyView result={exchange.result} />}
    </div>
  )
}

function ReplyView({ result }: { result: AskResponse }) {
  const { check } = result
  const unknown = [...check.unknown_ids, ...check.unknown_numbers]
  return (
    <div className="flex flex-col gap-2">
      <p
        className={
          check.passed
            ? 'text-sm leading-relaxed whitespace-pre-wrap'
            : 'text-muted-foreground text-sm leading-relaxed whitespace-pre-wrap line-through decoration-red-400/60'
        }
      >
        {result.reply}
      </p>
      {check.passed ? (
        <Badge variant="success" className="whitespace-normal">
          <ShieldCheck />
          Checked by code: {check.checked_ids} IDs, {check.checked_numbers} numbers found in the evidence
        </Badge>
      ) : (
        <>
          <Badge variant="destructive" className="whitespace-normal">
            <ShieldX />
            Rejected by code: unknown {unknown.join(', ') || '(no detail)'}
          </Badge>
          <div className="rounded-md border border-emerald-200 bg-emerald-50 p-3">
            <p className="mb-1 text-xs font-medium text-emerald-800">Chief's checked answer instead</p>
            <p className="text-sm leading-relaxed whitespace-pre-wrap">{result.fallback}</p>
          </div>
        </>
      )}
      <p className="text-muted-foreground text-[11px]">
        {result.model} · {result.tokens.in} tokens in / {result.tokens.out} out
      </p>
    </div>
  )
}
