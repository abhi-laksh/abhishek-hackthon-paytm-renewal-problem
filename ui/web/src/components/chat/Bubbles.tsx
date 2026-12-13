import type { ReactNode } from 'react'
import { Loader2 } from 'lucide-react'

interface BubbleProps {
  children: ReactNode
}

export function UserBubble({ children }: BubbleProps) {
  return (
    <div className="flex justify-end">
      <div className="bg-primary text-primary-foreground max-w-[85%] rounded-2xl rounded-br-sm px-4 py-2 text-sm whitespace-pre-wrap">
        {children}
      </div>
    </div>
  )
}

export function AssistantBubble({ children }: BubbleProps) {
  return (
    <div className="flex justify-start">
      <div className="bg-card flex max-w-[90%] flex-col gap-2 rounded-2xl rounded-bl-sm border px-4 py-3 text-sm">
        {children}
      </div>
    </div>
  )
}

export function Spinner({ label }: { label: string }) {
  return (
    <p className="text-muted-foreground flex items-center gap-2" role="status">
      <Loader2 className="size-4 animate-spin" />
      {label}
    </p>
  )
}
