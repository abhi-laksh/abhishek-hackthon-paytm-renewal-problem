import { useState } from 'react'
import { Loader2 } from 'lucide-react'

import { AnswerCard } from '@/components/AnswerCard'
import { AskCard } from '@/components/AskCard'
import { ErrorAlert } from '@/components/ErrorAlert'
import { EvidenceCard } from '@/components/EvidenceCard'
import { GroupsCard } from '@/components/GroupsCard'
import { QuestionList } from '@/components/QuestionList'
import { Skeleton } from '@/components/ui/skeleton'
import { getAnswer, getQuestions, type Challenge } from '@/lib/api'
import { storyFirst } from '@/lib/highlight'
import { useAsync } from '@/lib/use-async'

interface ChallengeViewProps {
  challenge: Challenge
}

export function ChallengeView({ challenge }: ChallengeViewProps) {
  const questions = useAsync(challenge, () => getQuestions(challenge))
  const [pickedId, setPickedId] = useState<string | null>(null)

  const list = questions.data?.questions ?? []
  const selectedId = pickedId ?? storyFirst(challenge, list)[0]?.id ?? null
  const answer = useAsync(selectedId && `${challenge}:${selectedId}`, () =>
    getAnswer(challenge, selectedId ?? ''),
  )

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-[380px_minmax(0,1fr)]">
      <aside className="lg:sticky lg:top-4 lg:h-[calc(100vh-9rem)]">
        <QuestionList
          challenge={challenge}
          questions={questions.data?.questions ?? null}
          loading={questions.loading}
          error={questions.error}
          onRetry={questions.retry}
          selectedId={selectedId}
          onSelect={(id) => {
            setPickedId(id)
            window.scrollTo({ top: 0, behavior: 'smooth' })
          }}
        />
      </aside>
      <main className="flex min-w-0 flex-col gap-4">
        {!selectedId && !questions.loading && !questions.error && (
          <p className="text-muted-foreground rounded-xl border border-dashed p-8 text-center text-sm">
            Pick a question on the left to see Chief's answer.
          </p>
        )}
        {answer.loading && <AnswerSkeleton />}
        {answer.error && <ErrorAlert title="Could not load the answer" message={answer.error} onRetry={answer.retry} />}
        {answer.data && selectedId && (
          <>
            <AnswerCard answer={answer.data} />
            <AskCard key={`${challenge}:${selectedId}`} challenge={challenge} questionId={selectedId} />
            <EvidenceCard evidence={answer.data.evidence} />
            <GroupsCard groups={answer.data.groups} />
          </>
        )}
      </main>
    </div>
  )
}

function AnswerSkeleton() {
  return (
    <div className="flex flex-col gap-4" role="status" aria-live="polite">
      <p className="text-muted-foreground flex items-center gap-2 text-sm">
        <Loader2 className="size-4 animate-spin" /> Loading Chief's answer…
      </p>
      <Skeleton className="h-40 w-full rounded-xl" />
      <Skeleton className="h-56 w-full rounded-xl" />
      <Skeleton className="h-72 w-full rounded-xl" />
    </div>
  )
}
