import { useMemo, useState } from "react";
import { Search } from "lucide-react";

import { ErrorAlert } from "@/components/ErrorAlert";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Skeleton } from "@/components/ui/skeleton";
import type { Challenge, Question } from "@/lib/api";
import {
  isStoryQuestion,
  matchesSearch,
  storyFirst,
  storyLabel,
} from "@/lib/highlight";
import { cn } from "@/lib/utils";

interface QuestionListProps {
  challenge: Challenge;
  questions: Question[] | null;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
  selectedId: string | null;
  onSelect: (id: string) => void;
}

export function QuestionList({
  challenge,
  questions,
  loading,
  error,
  onRetry,
  selectedId,
  onSelect,
}: QuestionListProps) {
  const [term, setTerm] = useState("");

  const visible = useMemo(
    () =>
      storyFirst(
        challenge,
        (questions ?? []).filter((q) => matchesSearch(q, term)),
      ),
    [challenge, questions, term],
  );
  const hasStory = (questions ?? []).some((q) => isStoryQuestion(challenge, q));

  return (
    <div className="flex h-full min-h-0 flex-col gap-3">
      <div className="relative">
        <Search className="text-muted-foreground pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2" />
        <Input
          value={term}
          onChange={(e) => setTerm(e.target.value)}
          placeholder="Search by person, text, id or time"
          className="bg-card pl-9"
          aria-label="Search questions"
        />
      </div>
      <div className="text-muted-foreground flex items-center justify-between text-xs">
        <span>
          {questions
            ? `${visible.length} of ${questions.length} questions`
            : "Questions"}
        </span>
        {hasStory && <span>{storyLabel(challenge)}'s questions first</span>}
      </div>
      {error && (
        <ErrorAlert
          title="Could not load questions"
          message={error}
          onRetry={onRetry}
        />
      )}
      {!error && (
        <ScrollArea className="bg-card min-h-0 flex-1 rounded-xl border [&_[data-radix-scroll-area-viewport]>div]:block!">
          <div className="flex flex-col p-2">
            {loading &&
              Array.from({ length: 8 }, (_, i) => (
                <Skeleton key={i} className="m-1 h-16" />
              ))}
            {!loading && questions && visible.length === 0 && (
              <p className="text-muted-foreground p-4 text-sm">
                No questions match "{term}".
              </p>
            )}
            {visible.map((q) => (
              <QuestionRow
                key={q.id}
                question={q}
                selected={q.id === selectedId}
                storyLabel={
                  isStoryQuestion(challenge, q) ? storyLabel(challenge) : null
                }
                onSelect={onSelect}
              />
            ))}
          </div>
        </ScrollArea>
      )}
    </div>
  );
}

interface QuestionRowProps {
  question: Question;
  selected: boolean;
  storyLabel: string | null;
  onSelect: (id: string) => void;
}

function QuestionRow({
  question,
  selected,
  storyLabel: label,
  onSelect,
}: QuestionRowProps) {
  return (
    <button
      type="button"
      onClick={() => onSelect(question.id)}
      aria-current={selected}
      className={cn(
        "flex w-full min-w-0 cursor-pointer flex-col gap-1 overflow-hidden rounded-lg border border-transparent px-3 py-2 text-left transition-colors",
        selected ? "border-primary/20 bg-primary/5" : "hover:bg-muted",
      )}
    >
      <div className="flex items-center gap-2 text-xs">
        <span className="font-mono font-medium tabular-nums">
          {question.time}
        </span>
        <span className="text-muted-foreground min-w-0 flex-1 truncate">
          {question.who}
        </span>
        {label && (
          <Badge variant="warning" className="px-1.5 py-0 text-[10px]">
            {label}
          </Badge>
        )}
      </div>
      <p className="line-clamp-2 text-sm leading-snug">{question.text}</p>
    </button>
  );
}
