import { http } from '@/lib/http'

export interface InterviewTurn {
  role: 'assistant' | 'user'
  content: string
}

export type InterviewState = 'asking' | 'ready'

export interface InterviewSession {
  id: string
  topic: string
  category: string
  state: InterviewState
  rounds: number
  max_rounds: number
  questions: string[]
  brief: string
  turns: InterviewTurn[]
  created_at: string
  updated_at: string
}

export interface InterviewSummary {
  id: string
  topic: string
  state: InterviewState
  rounds: number
  updated_at: string
}

export interface InterviewStartPayload {
  description: string
  category?: string | null
  max_rounds?: number | null
}

export async function listInterviewSessions(): Promise<InterviewSummary[]> {
  const result = await http('/api/interview/sessions')
  return result.sessions ?? []
}

export async function startInterview(payload: InterviewStartPayload): Promise<InterviewSession> {
  return await http('/api/interview/sessions', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function getInterviewSession(sessionId: string): Promise<InterviewSession> {
  return await http(`/api/interview/sessions/${sessionId}`)
}

export async function answerInterview(sessionId: string, answer: string): Promise<InterviewSession> {
  return await http(`/api/interview/sessions/${sessionId}/answers`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ answer }),
  })
}

export async function finalizeInterview(sessionId: string): Promise<InterviewSession> {
  return await http(`/api/interview/sessions/${sessionId}/finalize`, { method: 'POST' })
}

export async function deleteInterview(sessionId: string): Promise<void> {
  await http(`/api/interview/sessions/${sessionId}`, { method: 'DELETE' })
}
