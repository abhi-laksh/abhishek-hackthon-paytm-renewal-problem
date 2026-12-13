import { Cpu } from 'lucide-react'

import { Badge } from '@/components/ui/badge'
import { Card, CardAction, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Separator } from '@/components/ui/separator'
import type { AnswerResponse } from '@/lib/api'

interface AnswerCardProps {
  answer: AnswerResponse
}

export function AnswerCard({ answer }: AnswerCardProps) {
  const { question } = answer
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-muted-foreground text-sm font-medium">Chief's answer</CardTitle>
        <CardAction>
          <Badge variant="success">
            <Cpu />
            Computed by code - no AI
          </Badge>
        </CardAction>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <p className="text-xl leading-snug font-semibold text-balance">{answer.summary}</p>
        <Separator />
        <div className="flex flex-col gap-1 text-sm">
          <p className="leading-relaxed">"{question.text}"</p>
          <p className="text-muted-foreground text-xs">
            {question.who} · {question.time} · <span className="font-mono">{question.id}</span>
          </p>
        </div>
      </CardContent>
    </Card>
  )
}
