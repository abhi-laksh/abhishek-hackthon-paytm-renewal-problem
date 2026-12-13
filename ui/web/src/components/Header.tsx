import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import type { Health } from '@/lib/api'
import type { AsyncState } from '@/lib/use-async'

interface HeaderProps {
  health: AsyncState<Health>
}

export function Header({ health }: HeaderProps) {
  const h = health.data
  return (
    <header className="bg-card border-b">
      <div className="mx-auto flex max-w-[1600px] items-center gap-4 px-6 py-3">
        <div className="flex items-baseline gap-3">
          <span className="text-xl font-bold tracking-tight">Chief</span>
          <span className="text-muted-foreground text-sm">Answers from the records, checked by code</span>
        </div>
        <div className="ml-auto flex items-center gap-2">
          {health.loading && <Skeleton className="h-5 w-48" />}
          {h && (
            <>
              <Badge variant={h.gemini ? 'success' : 'secondary'}>
                Gemini: {h.gemini ? 'on' : 'off'} ({h.model})
              </Badge>
              <Badge variant="outline">Data: {h.size.toLocaleString('en-US')} people</Badge>
            </>
          )}
          {health.error && <Badge variant="destructive">API offline</Badge>}
        </div>
      </div>
    </header>
  )
}
