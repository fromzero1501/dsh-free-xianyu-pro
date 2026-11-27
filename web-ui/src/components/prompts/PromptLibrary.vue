<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ChevronDown, FileText, Pencil, RefreshCw, Trash2 } from 'lucide-vue-next'
import { deletePrompt, getPromptContent, listPromptMeta, updatePrompt } from '@/api/prompts'
import type { PromptMeta } from '@/api/prompts'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Dialog,
  DialogScrollContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Textarea } from '@/components/ui/textarea'
import { toast } from '@/components/ui/toast'

const props = withDefaults(defineProps<{ defaultOpen?: boolean }>(), { defaultOpen: false })

const { t } = useI18n()

const prompts = ref<PromptMeta[]>([])
const isOpen = ref(props.defaultOpen)
const isLoading = ref(false)
const error = ref<string | null>(null)

const editorOpen = ref(false)
const editingFile = ref('')
const content = ref('')
const isLoadingContent = ref(false)
const isSaving = ref(false)

const deleteOpen = ref(false)
const deleteTarget = ref<PromptMeta | null>(null)
const isDeleting = ref(false)

const SYSTEM_FILES = new Set(['base_prompt.txt', 'macbook_criteria.txt'])

const deleteIsSystemFile = computed(() =>
  deleteTarget.value ? SYSTEM_FILES.has(deleteTarget.value.filename) : false,
)

const countLabel = computed(() => t('interview.library.count', { count: prompts.value.length }))

function formatTime(value: string) {
  if (!value) return ''
  return value.replace('T', ' ').slice(5, 16)
}

function formatSize(size: number) {
  if (!Number.isFinite(size) || size <= 0) return ''
  if (size >= 1024 * 1024) return `${(size / 1024 / 1024).toFixed(1)} MB`
  if (size >= 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${size} B`
}

async function loadPrompts() {
  isLoading.value = true
  error.value = null
  try {
    prompts.value = await listPromptMeta(false)
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    isLoading.value = false
  }
}

async function openEditor(filename: string) {
  deleteOpen.value = false
  editingFile.value = filename
  content.value = ''
  editorOpen.value = true
  isLoadingContent.value = true
  try {
    const data = await getPromptContent(filename)
    content.value = data.content
  } catch (e) {
    toast({
      title: t('interview.library.loadFailed'),
      description: (e as Error).message,
      variant: 'destructive',
    })
    editorOpen.value = false
  } finally {
    isLoadingContent.value = false
  }
}

async function handleSave() {
  if (!editingFile.value) return
  isSaving.value = true
  try {
    const res = await updatePrompt(editingFile.value, content.value)
    toast({ title: t('settings.prompts.saveSuccess'), description: res.message })
    editorOpen.value = false
    await loadPrompts()
  } catch (e) {
    toast({
      title: t('settings.prompts.saveFailed'),
      description: (e as Error).message,
      variant: 'destructive',
    })
  } finally {
    isSaving.value = false
  }
}

function askDelete(item: PromptMeta) {
  editorOpen.value = false
  deleteTarget.value = item
  deleteOpen.value = true
}

async function handleDelete() {
  const target = deleteTarget.value
  if (!target) return
  isDeleting.value = true
  try {
    const res = await deletePrompt(target.filename)
    toast({ title: t('interview.library.deleted'), description: res.message })
    deleteOpen.value = false
    deleteTarget.value = null
    await loadPrompts()
  } catch (e) {
    toast({
      title: t('interview.library.deleteFailed'),
      description: (e as Error).message,
      variant: 'destructive',
    })
  } finally {
    isDeleting.value = false
  }
}

onMounted(() => {
  void loadPrompts()
})

defineExpose({ reload: loadPrompts })
</script>

<template>
  <Card>
    <CardHeader class="cursor-pointer select-none py-4" @click="isOpen = !isOpen">
      <CardTitle class="flex items-center justify-between gap-2 text-base">
        <span class="flex min-w-0 items-center gap-2">
          <FileText class="h-4 w-4 shrink-0 text-primary" />
          <span class="truncate">{{ t('interview.library.title') }}</span>
          <span class="shrink-0 text-xs font-normal text-slate-400">{{ countLabel }}</span>
        </span>
        <span class="flex shrink-0 items-center gap-1">
          <Button
            variant="ghost"
            size="sm"
            :disabled="isLoading"
            @click.stop="loadPrompts"
          >
            <RefreshCw class="h-4 w-4" :class="isLoading ? 'animate-spin' : ''" />
          </Button>
          <ChevronDown
            class="h-4 w-4 text-slate-400 transition-transform"
            :class="isOpen ? 'rotate-180' : ''"
          />
        </span>
      </CardTitle>
    </CardHeader>
    <CardContent v-if="isOpen" class="space-y-2 pt-0">
      <div v-if="error" class="app-alert-error" role="alert">{{ error }}</div>
      <p v-if="!prompts.length && !isLoading" class="py-4 text-center text-sm text-gray-500">
        {{ t('interview.library.empty') }}
      </p>
      <div v-else class="max-h-[320px] space-y-1 overflow-y-auto pr-1">
        <div
          v-for="item in prompts"
          :key="item.filename"
          class="group flex items-center gap-2 rounded-lg border border-slate-200 px-2 py-1.5 hover:bg-slate-50"
        >
          <button type="button" class="min-w-0 flex-1 text-left" @click="openEditor(item.filename)">
            <p class="truncate text-sm text-slate-800" :title="item.filename">{{ item.filename }}</p>
            <p class="mt-0.5 text-[11px] text-slate-400">
              {{ formatSize(item.size) }} · {{ formatTime(item.updated_at) }}
            </p>
          </button>
          <Button
            variant="ghost"
            size="sm"
            class="shrink-0 text-slate-400 hover:text-primary"
            :title="t('interview.library.edit')"
            @click="openEditor(item.filename)"
          >
            <Pencil class="h-4 w-4" />
          </Button>
          <Button
            variant="ghost"
            size="sm"
            class="shrink-0 text-slate-400 hover:text-destructive"
            :title="t('interview.library.delete')"
            @click="askDelete(item)"
          >
            <Trash2 class="h-4 w-4" />
          </Button>
        </div>
      </div>
    </CardContent>
  </Card>

  <Dialog v-model:open="editorOpen">
    <DialogScrollContent class="sm:max-w-[900px]">
      <DialogHeader>
        <DialogTitle class="break-all">{{ editingFile }}</DialogTitle>
        <DialogDescription>{{ t('interview.library.editHint') }}</DialogDescription>
      </DialogHeader>
      <Textarea
        v-model="content"
        class="min-h-[52vh] font-mono text-xs"
        :disabled="isLoadingContent"
        :placeholder="isLoadingContent ? t('common.loading') : t('settings.prompts.contentPlaceholder')"
      />
      <DialogFooter class="flex flex-wrap justify-end gap-2">
        <Button variant="outline" @click="editorOpen = false">{{ t('common.cancel') }}</Button>
        <Button :disabled="isSaving || isLoadingContent" @click="handleSave">
          {{ isSaving ? t('common.saving') : t('settings.prompts.save') }}
        </Button>
      </DialogFooter>
    </DialogScrollContent>
  </Dialog>

  <Dialog v-model:open="deleteOpen">
    <DialogScrollContent class="sm:max-w-[520px]">
      <DialogHeader>
        <DialogTitle>{{ t('interview.library.deleteTitle') }}</DialogTitle>
        <DialogDescription>{{ t('interview.library.deleteHint') }}</DialogDescription>
      </DialogHeader>
      <div class="space-y-3">
        <p class="break-all rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-800">
          {{ deleteTarget?.filename }}
        </p>
        <p v-if="deleteIsSystemFile" class="app-alert-error" role="alert">
          {{ t('interview.library.deleteSystemWarn') }}
        </p>
      </div>
      <DialogFooter class="flex flex-wrap justify-end gap-2">
        <Button variant="outline" :disabled="isDeleting" @click="deleteOpen = false">
          {{ t('common.cancel') }}
        </Button>
        <Button variant="destructive" :disabled="isDeleting" @click="handleDelete">
          {{ isDeleting ? t('common.saving') : t('interview.library.deleteConfirm') }}
        </Button>
      </DialogFooter>
    </DialogScrollContent>
  </Dialog>
</template>
