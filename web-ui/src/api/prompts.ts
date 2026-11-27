import { http } from '@/lib/http'

export interface PromptContent {
  filename: string
  content: string
}

export interface PromptMeta {
  filename: string
  size: number
  updated_at: string
  is_criteria: boolean
}

export async function listPrompts(): Promise<string[]> {
  return await http('/api/prompts')
}

export async function listPromptMeta(criteriaOnly = false): Promise<PromptMeta[]> {
  return await http(`/api/prompts/meta?criteria_only=${criteriaOnly ? 'true' : 'false'}`)
}

export async function getPromptContent(filename: string): Promise<PromptContent> {
  return await http(`/api/prompts/${filename}`)
}

export async function updatePrompt(filename: string, content: string): Promise<{ message: string }> {
  return await http(`/api/prompts/${filename}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ content }),
  })
}

export async function deletePrompt(filename: string): Promise<{ message: string }> {
  return await http(`/api/prompts/${filename}`, { method: 'DELETE' })
}
