import type { AnswerResponse, AskResponse, Challenge } from '@/lib/api'

export const SUGGESTIONS: Record<Challenge, string[]> = {
  mira: ['Why this gate?', 'Why not the pass in the other mail?', 'What should I do now?'],
  renewal: ['Is the price increase right?', 'Who still needs to approve?', 'What is the next step?'],
}

export interface Match {
  asker: string
  time: string
  nearest: string | null
  viaGemini: boolean
}

export type ChatMessage =
  | { key: number; kind: 'user'; text: string }
  | { key: number; kind: 'pending' }
  | { key: number; kind: 'answer'; answer: AnswerResponse; match: Match }
  | { key: number; kind: 'clarify'; text: string }
  | { key: number; kind: 'reply'; result: AskResponse }
  | { key: number; kind: 'error'; error: string; message: string }
