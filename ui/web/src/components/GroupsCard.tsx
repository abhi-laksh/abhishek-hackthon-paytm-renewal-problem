import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import type { JsonValue } from '@/lib/api'
import { flatten, formatValue } from '@/lib/flatten'
import { cn } from '@/lib/utils'

interface GroupsCardProps {
  groups: Record<string, JsonValue>
}

export function GroupsCard({ groups }: GroupsCardProps) {
  const entries = Object.entries(groups)
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-muted-foreground text-sm font-medium">Answer groups</CardTitle>
      </CardHeader>
      <CardContent>
        {entries.length === 0 ? (
          <p className="text-muted-foreground text-sm">No answer groups returned.</p>
        ) : (
          <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
            {entries.map(([name, value]) => (
              <section key={name} className="bg-muted/40 rounded-lg border p-3">
                <h3 className="text-muted-foreground mb-2 text-[11px] font-semibold tracking-wider uppercase">
                  {name}
                </h3>
                <dl className="grid grid-cols-[minmax(0,max-content)_1fr] gap-x-3 gap-y-1 text-sm">
                  {flatten(value).map((row) => (
                    <div key={row.key} className="contents">
                      <dt className="text-muted-foreground truncate font-mono text-xs leading-5">{row.key}</dt>
                      <dd
                        className={cn(
                          'min-w-0 break-words',
                          row.value === null && 'text-muted-foreground italic',
                        )}
                      >
                        {formatValue(row.value)}
                      </dd>
                    </div>
                  ))}
                </dl>
              </section>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  )
}
