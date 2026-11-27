<script setup lang="ts">
import { computed, onUnmounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { Badge } from '@/components/ui/badge'
import type { TaskGenerationJob, TaskGenerationStep } from '@/types/task.d.ts'

const props = defineProps<{
  job: TaskGenerationJob
}>()
const { t } = useI18n()

// 每 250ms 刷新一次「现在」，让计时读数真的在走，而不是等下一次轮询
const now = ref(Date.now())
const ticker = window.setInterval(() => {
  now.value = Date.now()
}, 250)
onUnmounted(() => window.clearInterval(ticker))

function parseTs(value?: string | null): number | null {
  if (!value) return null
  const parsed = Date.parse(value)
  return Number.isNaN(parsed) ? null : parsed
}

function formatDuration(ms: number): string {
  const safe = Math.max(ms, 0)
  const seconds = safe / 1000
  if (seconds < 60) return `${seconds.toFixed(1)}s`
  const minutes = Math.floor(seconds / 60)
  const rest = Math.floor(seconds % 60)
  return `${minutes}m ${String(rest).padStart(2, '0')}s`
}

const isRunning = computed(() => props.job.status === 'running' || props.job.status === 'queued')

const totalElapsed = computed(() => {
  const started = parseTs(props.job.created_at)
  if (started === null) return ''
  const ended = parseTs(props.job.updated_at)
  const reference = isRunning.value || ended === null ? now.value : ended
  return formatDuration(reference - started)
})

function stepElapsed(step: TaskGenerationStep): string {
  const started = parseTs(step.started_at)
  if (started === null) return ''
  const ended = parseTs(step.ended_at)
  const reference = ended === null ? now.value : ended
  return formatDuration(reference - started)
}

const statusMeta = computed(() => {
  if (props.job.status === 'completed') {
    return { label: t('tasks.generation.status.completed'), variant: 'default' as const }
  }
  if (props.job.status === 'failed') {
    return { label: t('tasks.generation.status.failed'), variant: 'destructive' as const }
  }
  if (props.job.status === 'running') {
    return { label: t('tasks.generation.status.running'), variant: 'secondary' as const }
  }
  return { label: t('tasks.generation.status.queued'), variant: 'outline' as const }
})

function resolveStepDotClass(step: TaskGenerationStep) {
  if (step.status === 'completed') return 'border-emerald-500 bg-emerald-500'
  if (step.status === 'running') return 'border-amber-500 bg-amber-500 shadow-[0_0_0_4px_rgba(245,158,11,0.18)]'
  if (step.status === 'failed') return 'border-red-500 bg-red-500'
  return 'border-slate-300 bg-white'
}

function resolveStepTextClass(step: TaskGenerationStep) {
  if (step.status === 'completed') return 'text-slate-700'
  if (step.status === 'running') return 'text-slate-900'
  if (step.status === 'failed') return 'text-red-600'
  return 'text-slate-400'
}
</script>

<template>
  <section class="rounded-2xl border border-slate-200 bg-slate-50/80 p-4 shadow-sm">
    <div class="flex items-start justify-between gap-4">
      <div class="min-w-0 space-y-1">
        <p class="truncate text-sm font-semibold text-slate-900">
          {{ job.task_name }}
        </p>
        <p class="text-sm text-slate-600">
          {{ job.message }}
        </p>
      </div>
      <div class="flex shrink-0 flex-col items-end gap-1">
        <Badge :variant="statusMeta.variant">
          {{ statusMeta.label }}
        </Badge>
        <span v-if="totalElapsed" class="text-xs tabular-nums text-slate-500">
          {{ t('tasks.generation.elapsed') }} {{ totalElapsed }}
        </span>
      </div>
    </div>

    <div class="mt-4 grid gap-3">
      <div
        v-for="step in job.steps"
        :key="step.key"
        class="flex items-start gap-3 rounded-xl border border-white/70 bg-white px-3 py-2"
      >
        <span
          class="mt-1 h-3 w-3 shrink-0 rounded-full border-2 transition-colors"
          :class="resolveStepDotClass(step)"
        />
        <div class="min-w-0 flex-1 space-y-1">
          <div class="flex items-baseline justify-between gap-2">
            <p class="text-sm font-medium" :class="resolveStepTextClass(step)">
              {{ step.label }}
            </p>
            <span
              v-if="stepElapsed(step)"
              class="shrink-0 text-xs tabular-nums text-slate-400"
              :class="step.status === 'running' ? 'text-amber-600' : ''"
            >
              {{ stepElapsed(step) }}
            </span>
          </div>
          <p
            v-if="step.message"
            class="text-xs"
            :class="step.status === 'failed' ? 'text-red-500' : 'text-slate-500'"
          >
            {{ step.message }}
          </p>
        </div>
      </div>
    </div>

    <p
      v-if="job.error"
      class="mt-4 rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-600"
    >
      {{ job.error }}
    </p>
  </section>
</template>
