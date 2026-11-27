import { ref, onMounted } from 'vue'
import * as settingsApi from '@/api/settings'
import type {
  NotificationSettings,
  NotificationSettingsUpdate,
  NotificationTestResponse,
  AiSettings,
  RotationSettings,
  SystemStatus
} from '@/api/settings'

const AI_PAYLOAD_KEYS = [
  'OPENAI_BASE_URL',
  'OPENAI_MODEL_NAME',
  'SKIP_AI_ANALYSIS',
  'PROXY_URL',
  'AI_DEBUG_MODE',
  'ENABLE_THINKING',
  'ENABLE_RESPONSE_FORMAT',
  'AI_REASONING_EFFORT',
  'AI_CONTEXT_WINDOW',
  'AI_MAX_OUTPUT_TOKENS_CRITERIA',
  'AI_MAX_OUTPUT_TOKENS_ANALYSIS',
  'AI_MAX_OUTPUT_TOKENS_RETRY',
  'AI_TEMPERATURE_CRITERIA',
  'AI_TEMPERATURE_ANALYSIS',
  'AI_TEMPERATURE_RETRY',
] as const

function buildAiPayload(settings: AiSettings): AiSettings {
  // 只发后端认识的键：不把 runtime 快照、API Key 是否已配置之类的只读字段回传
  const payload: Record<string, unknown> = {}
  for (const key of AI_PAYLOAD_KEYS) {
    const value = settings[key]
    if (value === undefined || value === null) continue
    payload[key] = value
  }
  const apiKey = (settings.OPENAI_API_KEY || '').trim()
  if (apiKey) {
    payload.OPENAI_API_KEY = apiKey
  }
  return payload as AiSettings
}

export function useSettings() {
  const notificationSettings = ref<NotificationSettings>({})
  const aiSettings = ref<AiSettings>({})
  const rotationSettings = ref<RotationSettings>({})
  const systemStatus = ref<SystemStatus | null>(null)
  const isReady = ref(false)
  
  const isLoading = ref(false)
  const isSaving = ref(false)
  const error = ref<Error | null>(null)

  async function fetchAll() {
    isLoading.value = true
    error.value = null
    try {
      const [notif, ai, rotation, status] = await Promise.all([
        settingsApi.getNotificationSettings(),
        settingsApi.getAiSettings(),
        settingsApi.getRotationSettings(),
        settingsApi.getSystemStatus()
      ])
      notificationSettings.value = notif
      aiSettings.value = ai
      rotationSettings.value = rotation
      systemStatus.value = status
    } catch (e) {
      if (e instanceof Error) error.value = e
    } finally {
      isLoading.value = false
      isReady.value = true
    }
  }

  async function refreshStatus() {
    isLoading.value = true
    error.value = null
    try {
      systemStatus.value = await settingsApi.getSystemStatus()
    } catch (e) {
      if (e instanceof Error) error.value = e
      throw e
    } finally {
      isLoading.value = false
    }
  }

  async function saveNotificationSettings(payload: NotificationSettingsUpdate) {
    isSaving.value = true
    try {
      await settingsApi.updateNotificationSettings(payload)
      const [notif, status] = await Promise.all([
        settingsApi.getNotificationSettings(),
        settingsApi.getSystemStatus()
      ])
      notificationSettings.value = notif
      systemStatus.value = status
    } catch (e) {
      if (e instanceof Error) error.value = e
      throw e
    } finally {
      isSaving.value = false
    }
  }

  async function testNotification(payload: {
    channel?: string
    settings: NotificationSettingsUpdate
  }): Promise<NotificationTestResponse> {
    isSaving.value = true
    try {
      return await settingsApi.testNotificationSettings(payload)
    } catch (e) {
      if (e instanceof Error) error.value = e
      throw e
    } finally {
      isSaving.value = false
    }
  }

  async function saveAiSettings() {
    isSaving.value = true
    try {
      await settingsApi.updateAiSettings(buildAiPayload(aiSettings.value))
      if (aiSettings.value.OPENAI_API_KEY) {
        aiSettings.value.OPENAI_API_KEY = ''
      }
      // 保存后后端已热加载，这里把最新快照（含 runtime）读回来
      aiSettings.value = { ...(await settingsApi.getAiSettings()), OPENAI_API_KEY: '' }
      systemStatus.value = await settingsApi.getSystemStatus()
    } catch (e) {
      if (e instanceof Error) error.value = e
      throw e
    } finally {
      isSaving.value = false
    }
  }

  async function reloadAiRuntime() {
    isSaving.value = true
    try {
      const res = await settingsApi.reloadAiRuntime()
      aiSettings.value = { ...(await settingsApi.getAiSettings()), OPENAI_API_KEY: '' }
      return res
    } catch (e) {
      if (e instanceof Error) error.value = e
      throw e
    } finally {
      isSaving.value = false
    }
  }

  async function saveRotationSettings() {
    isSaving.value = true
    try {
      await settingsApi.updateRotationSettings(rotationSettings.value)
    } catch (e) {
      if (e instanceof Error) error.value = e
      throw e
    } finally {
      isSaving.value = false
    }
  }

  async function testAiConnection() {
    isSaving.value = true
    try {
      const res = await settingsApi.testAiSettings(buildAiPayload(aiSettings.value))
      return res
    } catch (e) {
      if (e instanceof Error) error.value = e
      throw e
    } finally {
      isSaving.value = false
    }
  }

  onMounted(fetchAll)

  return {
    notificationSettings,
    aiSettings,
    rotationSettings,
    systemStatus,
    isLoading,
    isSaving,
    isReady,
    error,
    fetchAll,
    saveNotificationSettings,
    testNotification,
    saveAiSettings,
    reloadAiRuntime,
    saveRotationSettings,
    testAiConnection,
    refreshStatus,
  }
}
