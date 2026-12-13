import type { AnswerResponse } from '@/lib/api'
import { AssistantBubble } from './Bubbles'
import type { Match } from './types'

interface AnswerBubbleProps {
  answer: AnswerResponse
  match: Match
}

const RECORD_ID = /\s+x[0-9a-f]{12}\b/g
const ACTION_CODE = /Next: [a-z_]+\.\s*/
const SENTENCE_END = /(?<=\.)\s+(?=[A-Z₹])/

// Chief's summary as a headline plus one line per point, without record IDs or action codes.
function toLines(summary: string): string[] {
  const clean = summary.replace(RECORD_ID, '').replace(ACTION_CODE, 'Next: ')
  return clean.split(SENTENCE_END).map((line) => line.trim()).filter(Boolean)
}

export function AnswerBubble({ answer, match }: AnswerBubbleProps) {
  const [headline, ...points] = toLines(answer.summary)
  return (
    <AssistantBubble>
      <p className="text-base font-semibold leading-snug">{headline}</p>
      {points.length > 0 && (
        <ul className="flex list-disc flex-col gap-1 pl-5 leading-relaxed marker:text-muted-foreground">
          {points.map((point) => (
            <li key={point}>{point}</li>
          ))}
        </ul>
      )}
      {match.nearest && (
        <p className="text-muted-foreground text-xs">As of {match.time}, your latest check before {match.nearest}.</p>
      )}
    </AssistantBubble>
  )
}
