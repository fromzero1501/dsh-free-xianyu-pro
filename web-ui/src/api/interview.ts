import { http } from '@/lib/http'
import type { TaskGenerationJob } from '@/types/task.d.ts'

export interface InterviewTurn {
  role: 'assistant' | 'user'
  content: string
}

export type InterviewState = 'asking' | 'ready'

export interface InterviewActiveJob {
  job_id: string
  status: string
  current_step?: string | null
  message?: string
  created_at?: string
  updated_at?: string
}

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
  active_job?: InterviewActiveJob | null
}

export interface InterviewSummary {
  id: string
  topic: string
  state: InterviewState
  rounds: number
  updated_at: string
  active_job?: InterviewActiveJob | null
}

export interface InterviewPreset {
  id: string
  title: string
  description: string
  category: string
  max_rounds: number | null
  created_at: string
  updated_at: string
}

export interface InterviewPresetPayload {
  title?: string | null
  description?: string | null
  category?: string | null
  max_rounds?: number | null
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

export async function generateInterviewPrompt(
  sessionId: string,
  name?: string,
): Promise<{ message: string; job: TaskGenerationJob }> {
  return await http(`/api/interview/sessions/${sessionId}/prompt`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name: name && name.trim() ? name.trim() : null }),
  })
}

export async function getInterviewPromptJob(jobId: string): Promise<TaskGenerationJob> {
  const result = await http(`/api/interview/prompt-jobs/${jobId}`)
  return result.job
}

export async function listInterviewPromptJobs(activeOnly = false): Promise<TaskGenerationJob[]> {
  const result = await http(`/api/interview/prompt-jobs?active=${activeOnly ? 1 : 0}`)
  return result.jobs ?? []
}

export async function listInterviewPresets(): Promise<InterviewPreset[]> {
  const result = await http('/api/interview/presets')
  return result.presets ?? []
}

export async function createInterviewPreset(payload: InterviewPresetPayload): Promise<InterviewPreset> {
  return await http('/api/interview/presets', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function updateInterviewPreset(
  presetId: string,
  payload: InterviewPresetPayload,
): Promise<InterviewPreset> {
  return await http(`/api/interview/presets/${presetId}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function deleteInterviewPreset(presetId: string): Promise<void> {
  await http(`/api/interview/presets/${presetId}`, { method: 'DELETE' })
}
