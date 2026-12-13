import { useState } from 'react'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import type { EvidenceItem, JsonValue } from '@/lib/api'
import { formatValue } from '@/lib/flatten'
import { cn } from '@/lib/utils'

const LONG_TEXT = 120

interface EvidenceCardProps {
  evidence: EvidenceItem[]
}

export function EvidenceCard({ evidence }: EvidenceCardProps) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-muted-foreground text-sm font-medium">Evidence (records cited)</CardTitle>
        <CardDescription>{evidence.length} records the answer was computed from</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        {evidence.length === 0 && <p className="text-muted-foreground text-sm">No records cited.</p>}
        {evidence.map((item) => (
          <EvidenceRow key={`${item.table}:${item.id}`} item={item} />
        ))}
      </CardContent>
    </Card>
  )
}

function EvidenceRow({ item }: { item: EvidenceItem }) {
  return (
    <div className="rounded-lg border p-3">
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <span className="text-sm font-medium">{item.label}</span>
        <Badge variant="secondary">{item.table}</Badge>
        <span className="text-muted-foreground ml-auto font-mono text-xs">{item.id}</span>
      </div>
      <dl className="grid grid-cols-1 gap-x-4 gap-y-2 sm:grid-cols-2">
        {Object.entries(item.fields).map(([key, value]) => (
          <FieldCell key={key} name={key} value={value} />
        ))}
      </dl>
    </div>
  )
}

function FieldCell({ name, value }: { name: string; value: JsonValue }) {
  const [expanded, setExpanded] = useState(false)
  const text = formatValue(value)
  const isLong = text.length > LONG_TEXT
  return (
    <div className={cn('min-w-0', isLong && 'sm:col-span-2')}>
      <dt className="text-muted-foreground font-mono text-[11px]">{name}</dt>
      <dd
        className={cn(
          'text-sm break-words whitespace-pre-wrap',
          value === null && 'text-muted-foreground italic',
          isLong && !expanded && 'line-clamp-3',
        )}
      >
        {text}
      </dd>
      {isLong && (
        <Button variant="link" size="sm" className="h-auto p-0 text-xs" onClick={() => setExpanded((v) => !v)}>
          {expanded ? 'Show less' : 'Show more'}
        </Button>
      )}
    </div>
  )
}
