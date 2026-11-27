<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { Check, Copy, MessageSquareMore, RefreshCw, Sparkles, Trash2 } from 'lucide-vue-next'
import {
  answerInterview,
  deleteInterview,
  finalizeInterview,
  getInterviewSession,
  listInterviewSessions,
  startInterview,
  type InterviewSession,
  type InterviewSummary,
} from '@/api/interview'
import { createTaskWithAI } from '@/api/tasks'
import { useTaskGenerationJob } from '@/composables/useTaskGenerationJob'
import TaskGenerationProgress from '@/components/tasks/TaskGenerationProgress.vue'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { toast } from '@/components/ui/toast'

const { t } = useI18n()
const router = useRouter()

const sessions = ref<InterviewSummary[]>([])
const session = ref<InterviewSession | null>(null)
const description = ref('')
const category = ref('')
const maxRounds = ref('4')
const answerDraft = ref('')
const briefDraft = ref('')
const taskName = ref('')
const keyword = ref('')
const isStarting = ref(false)
const isAnswering = ref(false)
const isFinalizing = ref(false)
const isSavingBrief = ref(false)
const isCreatingTask = ref(false)
const isLoadingSessions = ref(false)
const copied = ref(false)

const { activeJob, pollingError, beginPolling, clearJob } = useTaskGenerationJob()

const roundHint = computed(() => {
  if (!session.value) return ''
  return t('interview.roundHint', {
    rounds: session.value.rounds,
    max: session.value.max_rounds,
  })
})

function notifyError(title: string, description?: string) {
  toast({ title, description, variant: 'destructive' })
}

async function loadSessions() {
  isLoadingSessions.value = true
  try {
    sessions.value = await listInterviewSessions()
  } catch (error) {
    notifyError(t('interview.loadFailed'), (error as Error).message)
  } finally {
    isLoadingSessions.value = false
  }
}

function applySession(next: InterviewSession) {
  session.value = next
  briefDraft.value = next.brief || ''
  if (!taskName.value) {
    taskName.value = next.topic.slice(0, 40)
  }
}

async function openSession(id: string) {
  if (session.value?.id === id) return
  try {
    const detail = await getInterviewSession(id)
    applySession(detail)
    clearCopied()
  } catch (error) {
    notifyError(t('interview.openFailed'), (error as Error).message)
  }
}

async function handleStart() {
  if (!description.value.trim()) {
    notifyError(t('interview.needDescription'))
    return
  }
  isStarting.value = true
  clearJob()
  try {
    const created = await startInterview({
      description: description.value.trim(),
      category: category.value.trim() || null,
      max_rounds: Number(maxRounds.value) || 4,
    })
    taskName.value = created.topic.slice(0, 40)
    keyword.value = ''
    applySession(created)
    await loadSessions()
  } catch (error) {
    notifyError(t('interview.startFailed'), (error as Error).message)
  } finally {
    isStarting.value = false
  }
}

async function handleAnswer() {
  if (!session.value) return
  if (!answerDraft.value.trim()) {
    notifyError(t('interview.needAnswer'))
    return
  }
  isAnswering.value = true
  try {
    const next = await answerInterview(session.value.id, answerDraft.value.trim())
    answerDraft.value = ''
    applySession(next)
    await loadSessions()
  } catch (error) {
    notifyError(t('interview.answerFailed'), (error as Error).message)
  } finally {
    isAnswering.value = false
  }
}

async function handleFinalize() {
  if (!session.value) return
  isFinalizing.value = true
  try {
    const next = await finalizeInterview(session.value.id)
    applySession(next)
    await loadSessions()
  } catch (error) {
    notifyError(t('interview.finalizeFailed'), (error as Error).message)
  } finally {
    isFinalizing.value = false
  }
}

async function handleDelete(id: string) {
  try {
    await deleteInterview(id)
    if (session.value?.id === id) {
      session.value = null
      briefDraft.value = ''
      taskName.value = ''
      keyword.value = ''
    }
    await loadSessions()
  } catch (error) {
    notifyError(t('interview.deleteFailed'), (error as Error).message)
  }
}

function clearCopied() {
  copied.value = false
}

async function handleCopyBrief() {
  try {
    await navigator.clipboard.writeText(briefDraft.value)
    copied.value = true
    window.setTimeout(clearCopied, 2000)
  } catch {
    notifyError(t('interview.copyFailed'))
  }
}

async function handleCreateTask() {
  if (!briefDraft.value.trim()) {
    notifyError(t('interview.needBrief'))
    return
  }
  if (!taskName.value.trim() || !keyword.value.trim()) {
    notifyError(t('interview.needTaskFields'))
    return
  }
  isCreatingTask.value = true
  isSavingBrief.value = true
  try {
    const result = await createTaskWithAI({
      task_name: taskName.value.trim(),
      keyword: keyword.value.trim(),
      description: briefDraft.value.trim(),
      decision_mode: 'ai',
      analyze_images: true,
    })
    if (result.job) {
      beginPolling(result.job)
      return
    }
    toast({ title: t('interview.taskCreated') })
    await router.push('/tasks')
  } catch (error) {
    notifyError(t('interview.taskFailed'), (error as Error).message)
  } finally {
    isSavingBrief.value = false
    isCreatingTask.value = false
  }
}

watch(
  () => activeJob.value?.status,
  (status, previous) => {
    if (!status || status === previous) return
    if (status === 'completed') {
      toast({ title: t('interview.taskCreated') })
      clearJob()
      void router.push('/tasks')
      return
    }
    if (status === 'failed') {
      notifyError(t('interview.taskFailed'), activeJob.value?.error || activeJob.value?.message)
    }
  }
)

watch(pollingError, (error) => {
  if (!error) return
  notifyError(t('interview.taskFailed'), error.message)
})

onMounted(loadSessions)
</script>

<template>
  <div class="space-y-6">
    <div>
      <h1 class="text-2xl font-bold text-gray-800">{{ t('interview.title') }}</h1>
      <p class="mt-2 text-sm text-gray-500">{{ t('interview.description') }}</p>
    </div>

    <div class="grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
      <div class="space-y-6">
        <!-- 需求输入 -->
        <Card>
          <CardHeader>
            <CardTitle class="flex items-center gap-2">
              <Sparkles class="h-4 w-4 text-primary" />
              {{ t('interview.startTitle') }}
            </CardTitle>
            <CardDescription>{{ t('interview.startDescription') }}</CardDescription>
          </CardHeader>
          <CardContent class="space-y-4">
            <div class="grid gap-2">
              <Label>{{ t('interview.descriptionLabel') }}</Label>
              <Textarea
                v-model="description"
                class="min-h-[96px]"
                :placeholder="t('interview.descriptionPlaceholder')"
              />
            </div>
            <div class="grid gap-4 sm:grid-cols-2">
              <div class="grid gap-2">
                <Label>{{ t('interview.categoryLabel') }}</Label>
                <Input v-model="category" :placeholder="t('interview.categoryPlaceholder')" />
              </div>
              <div class="grid gap-2">
                <Label>{{ t('interview.roundsLabel') }}</Label>
                <Select v-model="maxRounds">
                  <SelectTrigger>
                    <SelectValue :placeholder="t('interview.roundsLabel')" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem v-for="value in ['2', '3', '4', '5', '6']" :key="value" :value="value">
                      {{ value }}
                    </SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>
          </CardContent>
          <CardFooter>
            <Button :disabled="isStarting" @click="handleStart">
              {{ isStarting ? t('interview.starting') : t('interview.start') }}
            </Button>
          </CardFooter>
        </Card>

        <!-- 当前会话 -->
        <Card v-if="session">
          <CardHeader>
            <CardTitle class="flex flex-wrap items-center gap-2">
              <MessageSquareMore class="h-4 w-4 text-primary" />
              <span class="min-w-0 break-words">{{ session.topic }}</span>
              <Badge :variant="session.state === 'ready' ? 'default' : 'secondary'">
                {{ session.state === 'ready' ? t('interview.stateReady') : t('interview.stateAsking') }}
              </Badge>
            </CardTitle>
            <CardDescription>{{ roundHint }}</CardDescription>
          </CardHeader>
          <CardContent class="space-y-4">
            <div class="space-y-3">
              <div
                v-for="(turn, index) in session.turns"
                :key="index"
                class="rounded-xl border px-3 py-2 text-sm whitespace-pre-wrap"
                :class="turn.role === 'assistant'
                  ? 'border-slate-200 bg-slate-50 text-slate-700'
                  : 'border-primary/20 bg-primary/5 text-slate-800'"
              >
                <p class="mb-1 text-[11px] font-bold tracking-wide text-slate-400">
                  {{ turn.role === 'assistant' ? t('interview.modelTurn') : t('interview.myTurn') }}
                </p>
                {{ turn.content }}
              </div>
            </div>

            <div v-if="session.state === 'asking'" class="space-y-3">
              <div v-if="session.questions.length" class="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3">
                <p class="mb-2 text-xs font-bold text-amber-700">{{ t('interview.questionsTitle') }}</p>
                <ol class="list-decimal space-y-1 pl-5 text-sm text-amber-900">
                  <li v-for="(question, index) in session.questions" :key="index">{{ question }}</li>
                </ol>
              </div>
              <div class="grid gap-2">
                <Label>{{ t('interview.answerLabel') }}</Label>
                <Textarea
                  v-model="answerDraft"
                  class="min-h-[96px]"
                  :placeholder="t('interview.answerPlaceholder')"
                />
              </div>
              <div class="flex flex-wrap gap-2">
                <Button :disabled="isAnswering" @click="handleAnswer">
                  {{ isAnswering ? t('interview.answering') : t('interview.answer') }}
                </Button>
                <Button variant="outline" :disabled="isFinalizing" @click="handleFinalize">
                  {{ isFinalizing ? t('interview.finalizing') : t('interview.finalize') }}
                </Button>
              </div>
            </div>

            <div v-else class="space-y-3">
              <div class="grid gap-2">
                <Label>{{ t('interview.briefLabel') }}</Label>
                <Textarea v-model="briefDraft" class="min-h-[200px]" />
                <p class="text-xs text-gray-500">{{ t('interview.briefHint') }}</p>
              </div>
              <div class="flex flex-wrap gap-2">
                <Button variant="outline" @click="handleCopyBrief">
                  <component :is="copied ? Check : Copy" class="mr-1 h-4 w-4" />
                  {{ copied ? t('interview.copied') : t('interview.copyBrief') }}
                </Button>
                <Button variant="outline" :disabled="isFinalizing" @click="handleFinalize">
                  {{ t('interview.regenerateBrief') }}
                </Button>
              </div>
            </div>
          </CardContent>
        </Card>

        <!-- 生成任务 -->
        <Card v-if="session && session.state === 'ready'">
          <CardHeader>
            <CardTitle>{{ t('interview.createTaskTitle') }}</CardTitle>
            <CardDescription>{{ t('interview.createTaskDescription') }}</CardDescription>
          </CardHeader>
          <CardContent class="space-y-4">
            <div class="grid gap-4 sm:grid-cols-2">
              <div class="grid gap-2">
                <Label>{{ t('interview.taskNameLabel') }}</Label>
                <Input v-model="taskName" :placeholder="t('interview.taskNamePlaceholder')" />
              </div>
              <div class="grid gap-2">
                <Label>{{ t('interview.keywordLabel') }}</Label>
                <Input v-model="keyword" :placeholder="t('interview.keywordPlaceholder')" />
              </div>
            </div>
            <TaskGenerationProgress v-if="activeJob" :job="activeJob" />
          </CardContent>
          <CardFooter>
            <Button :disabled="isCreatingTask || isSavingBrief" @click="handleCreateTask">
              {{ isCreatingTask ? t('interview.taskCreating') : t('interview.createTask') }}
            </Button>
          </CardFooter>
        </Card>
      </div>

      <!-- 历史会话 -->
      <Card class="h-fit">
        <CardHeader>
          <CardTitle class="flex items-center justify-between gap-2">
            <span>{{ t('interview.historyTitle') }}</span>
            <Button variant="ghost" size="sm" :disabled="isLoadingSessions" @click="loadSessions">
              <RefreshCw class="h-4 w-4" :class="isLoadingSessions ? 'animate-spin' : ''" />
            </Button>
          </CardTitle>
          <CardDescription>{{ t('interview.historyDescription') }}</CardDescription>
        </CardHeader>
        <CardContent class="space-y-2">
          <p v-if="!sessions.length" class="py-6 text-center text-sm text-gray-500">
            {{ t('interview.historyEmpty') }}
          </p>
          <div
            v-for="item in sessions"
            :key="item.id"
            class="group flex items-start gap-2 rounded-xl border px-3 py-2 transition-colors"
            :class="session?.id === item.id ? 'border-primary/40 bg-primary/5' : 'border-slate-200 hover:bg-slate-50'"
          >
            <button type="button" class="min-w-0 flex-1 text-left" @click="openSession(item.id)">
              <p class="truncate text-sm font-medium text-slate-800">{{ item.topic }}</p>
              <p class="mt-1 flex items-center gap-2 text-xs text-slate-400">
                <span>{{ item.state === 'ready' ? t('interview.stateReady') : t('interview.stateAsking') }}</span>
                <span>{{ t('interview.roundsUsed', { rounds: item.rounds }) }}</span>
              </p>
            </button>
            <Button variant="ghost" size="sm" class="text-slate-400 hover:text-red-500" @click="handleDelete(item.id)">
              <Trash2 class="h-4 w-4" />
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  </div>
</template>
