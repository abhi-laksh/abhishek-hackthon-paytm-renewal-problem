import { Button } from '@/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { getHealth, type Challenge } from '@/lib/api'
import { useAsync } from '@/lib/use-async'
import { Composer } from './Composer'
import { MessageList } from './MessageList'
import { SUGGESTIONS } from './types'
import { useChat } from './use-chat'

interface ChatTab {
  challenge: Challenge
  label: string
  placeholder: string
}

const TABS: ChatTab[] = [
  {
    challenge: 'mira',
    label: 'P1 · Will Mira catch her bus?',
    placeholder: "Give your work login, the time and your question, e.g. I'm mira.sen@tamarind.example, it's 8:52 am. I'm at Gate 4, where should I go?",
  },
  {
    challenge: 'renewal',
    label: 'P2 · Are the 12 buses booked?',
    placeholder: "Give your work login, the time and your question, e.g. I'm leena.das.e46014dc@tamarind.example, it's 4:12 pm. Has anyone secured the buses?",
  },
]

// One isolated conversation per problem: its own messages, its own data, its own Gemini context.
function ChatPanel({ tab }: { tab: ChatTab }) {
  const chat = useChat(tab.challenge)
  return (
    <div className="flex min-h-[calc(100vh-7rem)] flex-col">
      <MessageList messages={chat.messages} busy={chat.busy} onRetry={chat.retry} />
      <Composer
        suggestions={chat.context && !chat.followedUp ? SUGGESTIONS[tab.challenge] : []}
        busy={chat.busy}
        disabled={false}
        placeholder={chat.context ? 'Ask a follow-up, or give another login and time.' : tab.placeholder}
        onSend={chat.send}
      />
    </div>
  )
}

export function ChatApp() {
  const health = useAsync('health', getHealth)

  if (health.error) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-3 px-6 text-center">
        <p className="text-sm">The Chief server is not running. Start it with: python3 ui/api/server.py (from the hackathon folder)</p>
        <Button variant="outline" onClick={() => window.location.reload()}>
          Try again
        </Button>
      </div>
    )
  }

  const geminiOn = health.data?.gemini === true
  return (
    <Tabs defaultValue="mira" className="mx-auto flex min-h-screen max-w-3xl flex-col px-4">
      <header className="flex items-center justify-between gap-3 border-b py-3">
        <h1 className="text-base font-semibold">Chief</h1>
        <TabsList>
          {TABS.map((t) => (
            <TabsTrigger key={t.challenge} value={t.challenge}>
              {t.label}
            </TabsTrigger>
          ))}
        </TabsList>
        <span className="text-muted-foreground flex items-center gap-2 text-xs">
          <span className={`size-2 rounded-full ${geminiOn ? 'bg-emerald-500' : 'bg-zinc-400'}`} aria-hidden="true" />
          {health.data ? (geminiOn ? 'Gemini ready' : 'Gemini off') : 'Connecting…'}
        </span>
      </header>
      {TABS.map((t) => (
        <TabsContent key={t.challenge} value={t.challenge} forceMount className="data-[state=inactive]:hidden">
          <ChatPanel tab={t} />
        </TabsContent>
      ))}
    </Tabs>
  )
}
