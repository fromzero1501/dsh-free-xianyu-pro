<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import {
  Check,
  Copy,
  Loader2,
  MessageSquareMore,
  Plus,
  RefreshCw,
  Save,
  Settings2,
  Sparkles,
  Trash2,
} from 'lucide-vue-next'
import {
  answerInterview,
  createInterviewPreset,
  deleteInterview,
  deleteInterviewPreset,
  finalizeInterview,
  generateInterviewPrompt,
  getInterviewPromptJob,
  getInterviewSession,
  listInterviewPresets,
  listInterviewSessions,
  startInterview,
  updateInterviewPreset,
  type InterviewPreset,
  type InterviewSession,
  type InterviewSummary,
} from '@/api/interview'
import { useTaskGenerationJob } from '@/composables/useTaskGenerationJob'
import TaskGenerationProgress from '@/components/tasks/TaskGenerationProgress.vue'
import PromptLibrary from '@/components/prompts/PromptLibrary.vue'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogScrollContent,
} from '@/components/ui/dialog'
import { toast } from '@/components/ui/toast'

const { t } = useI18n()
const router = useRouter()

const sessions = ref<InterviewSummary[]>([])
const presets = ref<InterviewPreset[]>([])
const session = ref<InterviewSession | null>(null)
const description = ref('')
const category = ref('')
const maxRounds = ref('4')
const answerDraft = ref('')
const briefDraft = ref('')
const docName = ref('')
const generatedFile = ref('')
const isStarting = ref(false)
const isAnswering = ref(false)
const isFinalizing = ref(false)
const isGeneratingPrompt = ref(false)
const isLoadingSessions = ref(false)
const copied = ref(false)
const libraryRef = ref<InstanceType<typeof PromptLibrary> | null>(null)

const presetDialogOpen = ref(false)
const manageDialogOpen = ref(false)
const editingPresetId = ref('')
const presetTitle = ref('')
const presetDescription = ref('')
const presetCategory = ref('')
const presetRounds = ref('4')
const isSavingPreset = ref(false)

const nowMs = ref(Date.now())
let ticker: number | undefined

const {
  activeJob,
  jobKind,
  pollingError,
  beginPolling,
  clearJob,
  ensureRestored,
} = useTaskGenerationJob()

const promptJob = computed(() => (jobKind.value === 'prompt' ? activeJob.value : null))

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

function parseTime(value?: string | null) {
  if (!value) return 0
  const ms = Date.parse(value)
  return Number.isNaN(ms) ? 0 : ms
}

function formatElapsed(seconds: number) {
  if (!Number.isFinite(seconds) || seconds < 0) return ''
  if (seconds < 60) return `${seconds.toFixed(0)}s`
  const minutes = Math.floor(seconds / 60)
  const rest = Math.floor(seconds % 60)
  return `${minutes}m ${String(rest).padStart(2, '0')}s`
}

function activeElapsed(item: InterviewSummary) {
  const started = parseTime(item.active_job?.created_at)
  if (!started) return ''
  return formatElapsed((nowMs.value - started) / 1000)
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

async function loadPresets() {
  try {
    presets.value = await listInterviewPresets()
  } catch (error) {
    notifyError(t('interview.presets.loadFailed'), (error as Error).message)
  }
}

function applySession(next: InterviewSession) {
  session.value = next
  briefDraft.value = next.brief || ''
}

async function openSession(id: string) {
  if (session.value?.id === id) return
  try {
    const detail = await getInterviewSession(id)
    applySession(detail)
    clearCopied()
    if (detail.active_job?.job_id) {
      const job = await getInterviewPromptJob(detail.active_job.job_id)
      beginPolling(job, 'prompt')
    }
  } catch (error) {
    notifyError(t('interview.openFailed'), (error as Error).message)
  }
}

function applyPreset(preset: InterviewPreset) {
  description.value = preset.description
  category.value = preset.category || ''
  if (preset.max_rounds) maxRounds.value = String(preset.max_rounds)
}

function openPresetDialog(preset?: InterviewPreset) {
  manageDialogOpen.value = false
  editingPresetId.value = preset?.id || ''
  presetTitle.value = preset?.title || ''
  presetDescription.value = preset?.description || description.value
  presetCategory.value = preset?.category || category.value
  presetRounds.value = String(preset?.max_rounds || Number(maxRounds.value) || 4)
  presetDialogOpen.value = true
}

async function handleSavePreset() {
  if (!presetDescription.value.trim()) {
    notifyError(t('interview.needDescription'))
    return
  }
  isSavingPreset.value = true
  const payload = {
    title: presetTitle.value.trim() || null,
    description: presetDescription.value.trim(),
    category: presetCategory.value.trim() || null,
    max_rounds: Number(presetRounds.value) || null,
  }
  try {
    if (editingPresetId.value) {
      await updateInterviewPreset(editingPresetId.value, payload)
      toast({ title: t('interview.presets.updated') })
    } else {
      await createInterviewPreset(payload)
      toast({ title: t('interview.presets.created') })
    }
    presetDialogOpen.value = false
    await loadPresets()
  } catch (error) {
    notifyError(t('interview.presets.saveFailed'), (error as Error).message)
  } finally {
    isSavingPreset.value = false
  }
}

async function handleDeletePreset(id: string) {
  try {
    await deleteInterviewPreset(id)
    if (editingPresetId.value === id) editingPresetId.value = ''
    await loadPresets()
  } catch (error) {
    notifyError(t('interview.presets.deleteFailed'), (error as Error).message)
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
      generatedFile.value = ''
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

async function handleGeneratePrompt() {
  if (!session.value || session.value.state !== 'ready') {
    notifyError(t('interview.needBrief'))
    return
  }
  if (isGeneratingPrompt.value) return
  isGeneratingPrompt.value = true
  generatedFile.value = ''
  try {
    const result = await generateInterviewPrompt(session.value.id, docName.value.trim() || undefined)
    beginPolling(result.job, 'prompt')
    await loadSessions()
  } catch (error) {
    notifyError(t('interview.promptFailed'), (error as Error).message)
  } finally {
    isGeneratingPrompt.value = false
  }
}

async function handleOpenTaskCreate() {
  if (!generatedFile.value) return
  await router.push({ path: '/tasks', query: { create: '1', prompt: generatedFile.value } })
}

watch(
  () => promptJob.value?.status,
  (status, previous) => {
    if (!status || status === previous) return
    if (status === 'completed') {
      generatedFile.value = promptJob.value?.result_file || ''
      toast({
        title: t('interview.promptGenerated'),
        description: generatedFile.value ? t('interview.promptFileIs', { file: generatedFile.value }) : undefined,
      })
      void libraryRef.value?.reload()
      void loadSessions()
      return
    }
    if (status === 'failed') {
      notifyError(t('interview.promptFailed'), promptJob.value?.error || promptJob.value?.message)
      void loadSessions()
    }
  }
)

watch(pollingError, (error) => {
  if (!error) return
  notifyError(t('interview.promptFailed'), error.message)
})

onMounted(() => {
  ticker = window.setInterval(() => {
    nowMs.value = Date.now()
  }, 1000)
  void loadSessions()
  void loadPresets()
  ensureRestored()
})

onUnmounted(() => {
  if (ticker) window.clearInterval(ticker)
})
</script>

<template>
  <div class="space-y-6">
    <div>
      <h1 class="text-2xl font-bold text-gray-800">{{ t('interview.title') }}</h1>
      <p class="mt-2 text-sm text-gray-500">{{ t('interview.description') }}</p>
    </div>

    <div class="grid gap-6 lg:grid-cols-[minmax(0,1fr)_340px]">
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
              <div class="flex flex-wrap items-center justify-between gap-2">
                <Label>{{ t('interview.presets.label') }}</Label>
                <div class="flex items-center gap-1">
                  <Button
                    variant="ghost"
                    size="sm"
                    :disabled="!description.trim()"
                    @click="openPresetDialog()"
                  >
                    <Save class="mr-1 h-4 w-4" />
                    {{ t('interview.presets.saveAs') }}
                  </Button>
                  <Button variant="ghost" size="sm" @click="manageDialogOpen = true">
                    <Settings2 class="mr-1 h-4 w-4" />
                    {{ t('interview.presets.manage') }}
                  </Button>
                </div>
              </div>
              <div v-if="presets.length" class="flex flex-wrap gap-2">
                <button
                  v-for="preset in presets"
                  :key="preset.id"
                  type="button"
                  class="max-w-full truncate rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs text-slate-600 transition-colors hover:border-primary/40 hover:bg-primary/5 hover:text-primary"
                  :title="preset.description"
                  @click="applyPreset(preset)"
                >
                  {{ preset.title }}
                </button>
              </div>
              <p v-else class="text-xs text-gray-500">{{ t('interview.presets.emptyHint') }}</p>
            </div>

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

        <!-- 生成提示词 -->
        <Card v-if="session && session.state === 'ready'">
          <CardHeader>
            <CardTitle class="flex items-center gap-2">
              <Sparkles class="h-4 w-4 text-primary" />
              {{ t('interview.promptTitle') }}
            </CardTitle>
            <CardDescription>{{ t('interview.promptDescription') }}</CardDescription>
          </CardHeader>
          <CardContent class="space-y-4">
            <div class="grid gap-3 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-start">
              <div class="grid gap-2">
                <Label>{{ t('interview.docNameLabel') }}</Label>
                <Input v-model="docName" :placeholder="t('interview.docNamePlaceholder')" />
                <p class="text-xs text-gray-500">{{ t('interview.docNameHint') }}</p>
              </div>
              <Button
                class="sm:mt-7"
                :disabled="isGeneratingPrompt || !!promptJob"
                @click="handleGeneratePrompt"
              >
                <Sparkles class="mr-1 h-4 w-4" />
                {{ isGeneratingPrompt ? t('interview.promptGenerating') : t('interview.promptGenerate') }}
              </Button>
            </div>

            <TaskGenerationProgress v-if="promptJob" :job="promptJob" />

            <div
              v-if="generatedFile"
              class="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800"
            >
              <p class="font-medium">{{ t('interview.promptGenerated') }}</p>
              <p class="mt-1 break-all font-mono text-xs">{{ generatedFile }}</p>
              <Button class="mt-3" size="sm" @click="handleOpenTaskCreate">
                {{ t('interview.promptCreateTask') }}
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>

      <!-- 右栏：历史沟通 + 提示词库 -->
      <div class="space-y-4">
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
                <p class="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-400">
                  <span>{{ item.state === 'ready' ? t('interview.stateReady') : t('interview.stateAsking') }}</span>
                  <span>{{ t('interview.roundsUsed', { rounds: item.rounds }) }}</span>
                </p>
                <p
                  v-if="item.active_job"
                  class="mt-1 flex items-center gap-1 text-xs font-medium text-primary"
                >
                  <Loader2 class="h-3 w-3 animate-spin" />
                  <span>{{ t('interview.historyGenerating') }}</span>
                  <span v-if="activeElapsed(item)" class="text-slate-400">{{ activeElapsed(item) }}</span>
                </p>
              </button>
              <Button variant="ghost" size="sm" class="text-slate-400 hover:text-red-500" @click="handleDelete(item.id)">
                <Trash2 class="h-4 w-4" />
              </Button>
            </div>
          </CardContent>
        </Card>

        <PromptLibrary ref="libraryRef" />
      </div>
    </div>

    <!-- 存为 / 编辑预制 -->
    <Dialog v-model:open="presetDialogOpen">
      <DialogContent class="sm:max-w-[640px]">
        <DialogHeader>
          <DialogTitle>
            {{ editingPresetId ? t('interview.presets.editTitle') : t('interview.presets.newTitle') }}
          </DialogTitle>
          <DialogDescription>{{ t('interview.presets.dialogHint') }}</DialogDescription>
        </DialogHeader>
        <div class="space-y-3">
          <div class="grid gap-2">
            <Label>{{ t('interview.presets.titleLabel') }}</Label>
            <Input v-model="presetTitle" :placeholder="t('interview.presets.titlePlaceholder')" />
          </div>
          <div class="grid gap-2">
            <Label>{{ t('interview.descriptionLabel') }}</Label>
            <Textarea v-model="presetDescription" class="min-h-[140px]" />
          </div>
          <div class="grid gap-3 sm:grid-cols-2">
            <div class="grid gap-2">
              <Label>{{ t('interview.categoryLabel') }}</Label>
              <Input v-model="presetCategory" :placeholder="t('interview.categoryPlaceholder')" />
            </div>
            <div class="grid gap-2">
              <Label>{{ t('interview.roundsLabel') }}</Label>
              <Select v-model="presetRounds">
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
        </div>
        <DialogFooter class="flex flex-wrap justify-end gap-2">
          <Button variant="outline" @click="presetDialogOpen = false">{{ t('common.cancel') }}</Button>
          <Button :disabled="isSavingPreset" @click="handleSavePreset">
            {{ isSavingPreset ? t('common.saving') : t('interview.presets.save') }}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>

    <!-- 管理预制 -->
    <Dialog v-model:open="manageDialogOpen">
      <DialogScrollContent class="sm:max-w-[720px]">
        <DialogHeader>
          <DialogTitle>{{ t('interview.presets.manageTitle') }}</DialogTitle>
          <DialogDescription>{{ t('interview.presets.manageHint') }}</DialogDescription>
        </DialogHeader>
        <div class="space-y-2">
          <p v-if="!presets.length" class="py-6 text-center text-sm text-gray-500">
            {{ t('interview.presets.empty') }}
          </p>
          <div
            v-for="preset in presets"
            :key="preset.id"
            class="flex items-start gap-2 rounded-xl border border-slate-200 px-3 py-2"
          >
            <div class="min-w-0 flex-1">
              <p class="truncate text-sm font-medium text-slate-800">{{ preset.title }}</p>
              <p class="mt-1 line-clamp-2 text-xs text-slate-500">{{ preset.description }}</p>
            </div>
            <Button variant="ghost" size="sm" @click="openPresetDialog(preset)">
              {{ t('interview.presets.edit') }}
            </Button>
            <Button
              variant="ghost"
              size="sm"
              class="text-slate-400 hover:text-red-500"
              @click="handleDeletePreset(preset.id)"
            >
              <Trash2 class="h-4 w-4" />
            </Button>
          </div>
        </div>
        <DialogFooter class="flex flex-wrap justify-end gap-2">
          <Button variant="outline" @click="manageDialogOpen = false">{{ t('common.close') }}</Button>
          <Button @click="openPresetDialog()">
            <Plus class="mr-1 h-4 w-4" />
            {{ t('interview.presets.newTitle') }}
          </Button>
        </DialogFooter>
      </DialogScrollContent>
    </Dialog>
  </div>
</template>
