import { computed, ref } from 'vue'
import { getTaskGenerationJob, listTaskGenerationJobs } from '@/api/tasks'
import { getInterviewPromptJob, listInterviewPromptJobs } from '@/api/interview'
import type { TaskGenerationJob, TaskGenerationKind } from '@/types/task.d.ts'

const POLL_INTERVAL_MS = 800
const STORAGE_KEY = 'xianyu.activeGenerationJob'

// 模块级单例：作业状态挂在模块上而不是组件上，路由切换/重新挂载都不会丢进度
const activeJob = ref<TaskGenerationJob | null>(null)
const jobKind = ref<TaskGenerationKind>('task')
const pollingError = ref<Error | null>(null)
const isPolling = ref(false)
let pollTimer: ReturnType<typeof window.setTimeout> | null = null
let restoreStarted = false

function isTerminalStatus(status: TaskGenerationJob['status']) {
  return status === 'completed' || status === 'failed'
}

function persist(job: TaskGenerationJob, kind: TaskGenerationKind) {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify({ jobId: job.job_id, kind }))
  } catch {
    // 隐私模式下写不了 localStorage，不影响本次会话
  }
}

function readPersisted(): { jobId: string; kind: TaskGenerationKind } | null {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    if (!raw) return null
    const parsed = JSON.parse(raw) as { jobId?: string; kind?: TaskGenerationKind }
    if (!parsed?.jobId) return null
    return { jobId: parsed.jobId, kind: parsed.kind === 'prompt' ? 'prompt' : 'task' }
  } catch {
    return null
  }
}

function clearPersisted() {
  try {
    window.localStorage.removeItem(STORAGE_KEY)
  } catch {
    // ignore
  }
}

function clearTimer() {
  if (pollTimer === null) return
  window.clearTimeout(pollTimer)
  pollTimer = null
}

async function fetchJob(jobId: string, kind: TaskGenerationKind): Promise<TaskGenerationJob> {
  return kind === 'prompt' ? await getInterviewPromptJob(jobId) : await getTaskGenerationJob(jobId)
}

async function refreshJob() {
  const job = activeJob.value
  if (!job) return
  try {
    const nextJob = await fetchJob(job.job_id, jobKind.value)
    activeJob.value = nextJob
    pollingError.value = null
    if (isTerminalStatus(nextJob.status)) {
      isPolling.value = false
      clearTimer()
      return
    }
    scheduleNextPoll()
  } catch (error) {
    isPolling.value = false
    clearTimer()
    pollingError.value = error as Error
  }
}

function scheduleNextPoll() {
  clearTimer()
  pollTimer = window.setTimeout(() => {
    void refreshJob()
  }, POLL_INTERVAL_MS)
}

function beginPolling(job: TaskGenerationJob, kind: TaskGenerationKind = 'task') {
  activeJob.value = job
  jobKind.value = kind
  pollingError.value = null
  persist(job, kind)
  if (isTerminalStatus(job.status)) {
    isPolling.value = false
    clearTimer()
    return
  }
  isPolling.value = true
  scheduleNextPoll()
}

function clearJob() {
  activeJob.value = null
  pollingError.value = null
  isPolling.value = false
  clearTimer()
  clearPersisted()
}

/**
 * 页面挂载时调用：把上次没看完的作业接回来（切页、刷新、重开都能续看）。
 */
async function ensureRestored() {
  if (restoreStarted || activeJob.value) return
  restoreStarted = true
  const persisted = readPersisted()
  if (!persisted) return
  jobKind.value = persisted.kind
  isPolling.value = true
  try {
    const job = await fetchJob(persisted.jobId, persisted.kind)
    activeJob.value = job
    if (isTerminalStatus(job.status)) {
      isPolling.value = false
      return
    }
    scheduleNextPoll()
  } catch {
    // 作业已随后端重启消失，静默丢掉这条记录
    clearJob()
  }
}

/** 后端重启后内存里的作业全会丢，页面可主动核对一次「还有没有在跑的作业」。 */
async function syncActiveFromServer(kind: TaskGenerationKind = 'task') {
  if (activeJob.value && !isTerminalStatus(activeJob.value.status)) return
  try {
    const jobs = kind === 'prompt'
      ? await listInterviewPromptJobs(true)
      : await listTaskGenerationJobs(true)
    const job = jobs[0]
    if (job) beginPolling(job, kind)
  } catch {
    // 列表拿不到就保持现状
  }
}

export function useTaskGenerationJob() {
  return {
    activeJob,
    jobKind,
    pollingError,
    isGenerating: computed(() => isPolling.value),
    beginPolling,
    clearJob,
    refreshJob,
    ensureRestored,
    syncActiveFromServer,
  }
}
