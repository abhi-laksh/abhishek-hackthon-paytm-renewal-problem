import type { Challenge, Question } from '@/lib/api'

// The demo story's person for each challenge, so their questions sit on top.
const STORY_PERSON: Record<Challenge, { match: string; label: string }> = {
  // Exact story logins: other people share these names (seven Mira Sens, several Leena Das).
  mira: { match: 'mira.sen@tamarind.example', label: 'Mira' },
  renewal: { match: '<leena.das.e46014dc@tamarind.example>', label: 'Leena' },
}

export function storyLabel(challenge: Challenge): string {
  return STORY_PERSON[challenge].label
}

export function isStoryQuestion(challenge: Challenge, question: Question): boolean {
  const who = question.who.trim().toLowerCase()
  const match = STORY_PERSON[challenge].match
  return challenge === 'mira' ? who === match : who.endsWith(match)
}

export function storyFirst(challenge: Challenge, questions: readonly Question[]): Question[] {
  const story = questions.filter((q) => isStoryQuestion(challenge, q))
  const rest = questions.filter((q) => !isStoryQuestion(challenge, q))
  return [...story, ...rest]
}

export function matchesSearch(question: Question, term: string): boolean {
  const needle = term.trim().toLowerCase()
  if (!needle) return true
  return [question.who, question.text, question.id, question.time].some((field) =>
    field.toLowerCase().includes(needle),
  )
}
