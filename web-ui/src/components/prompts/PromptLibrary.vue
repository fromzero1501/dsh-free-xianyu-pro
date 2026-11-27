<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { getPromptContent, listPromptMeta, updatePrompt } from '@/api/prompts'
import type { PromptMeta } from '@/api/prompts'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Textarea } from '@/components/ui/textarea'
import { toast } from '@/components/ui/toast'

const { t } = useI18n()

const prompts = ref<PromptMeta[]>([])
const selected = ref<string>('')
const content = ref('')
const isLoading = ref(false)
const isSaving = ref(false)
const error = ref<string | null>(null)

const STORAGE_KEY = 'xianyu.lastSelectedPrompt'

function formatTime(value: string) {
  if (!value) return ''
  return value.replace('T', ' ').slice(0, 19)
}

function formatSize(size: number) {
  if (!Number.isFinite(size) || size <= 0) return ''
  if (size >= 1024 * 1024) return `${(size / 1024 / 1024).toFixed(1)} MB`
  if (size >= 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${size} B`
}

async function loadPrompts(keepSelection = true) {
  isLoading.value = true
  error.value = null
  try {
    const list = await listPromptMeta(false)
    prompts.value = list
    const current = keepSelection ? selected.value : ''
    if (current && list.some((item) => item.filename === current)) {
      selected.value = current
      return
    }
    const remembered = localStorage.getItem(STORAGE_KEY) || ''
    if (remembered && list.some((item) => item.filename === remembered)) {
      selected.value = remembered
      return
    }
    selected.value = list[0]?.filename || ''
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    isLoading.value = false
  }
}

watch(selected, async (value) => {
  if (!value) {
    content.value = ''
    return
  }
  localStorage.setItem(STORAGE_KEY, value)
  isLoading.value = true
  error.value = null
  try {
    const data = await getPromptContent(value)
    content.value = data.content
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    isLoading.value = false
  }
})

async function handleSave() {
  if (!selected.value) return
  isSaving.value = true
  try {
    const res = await updatePrompt(selected.value, content.value)
    toast({ title: t('settings.prompts.saveSuccess'), description: res.message })
    await loadPrompts(true)
  } catch (e) {
    toast({ title: t('settings.prompts.saveFailed'), description: (e as Error).message, variant: 'destructive' })
  } finally {
    isSaving.value = false
  }
}

onMounted(() => {
  void loadPrompts(false)
})

defineExpose({ reload: loadPrompts })
</script>

<template>
  <Card>
    <CardHeader>
      <CardTitle>{{ t('interview.library.title') }}</CardTitle>
      <CardDescription>{{ t('interview.library.description') }}</CardDescription>
    </CardHeader>
    <CardContent class="space-y-4">
      <div v-if="error" class="app-alert-error" role="alert">{{ error }}</div>

      <div class="grid gap-2">
        <div class="flex items-center justify-between gap-2">
          <Label>{{ t('settings.prompts.selectFile') }}</Label>
          <Button variant="ghost" size="sm" :disabled="isLoading" @click="loadPrompts(false)">
            {{ t('common.refresh') }}
          </Button>
        </div>
        <Select v-model="selected" :disabled="isLoading">
          <SelectTrigger>
            <SelectValue :placeholder="t('settings.prompts.placeholder')" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem v-for="item in prompts" :key="item.filename" :value="item.filename">
              {{ item.filename }}
            </SelectItem>
          </SelectContent>
        </Select>
        <p v-if="!prompts.length && !isLoading" class="text-sm text-gray-500">
          {{ t('settings.prompts.none') }}
        </p>
        <p v-else-if="selected" class="text-xs text-gray-500">
          {{ formatSize(prompts.find((item) => item.filename === selected)?.size || 0) }}
          · {{ formatTime(prompts.find((item) => item.filename === selected)?.updated_at || '') }}
        </p>
      </div>

      <div class="grid gap-2">
        <Label>{{ t('settings.prompts.content') }}</Label>
        <Textarea
          v-model="content"
          class="min-h-[200px] font-mono text-xs"
          :disabled="!selected || isLoading"
          :placeholder="t('settings.prompts.contentPlaceholder')"
        />
      </div>
    </CardContent>
    <CardFooter>
      <Button :disabled="isSaving || !selected" @click="handleSave">
        {{ isSaving ? t('common.saving') : t('settings.prompts.save') }}
      </Button>
    </CardFooter>
  </Card>
</template>
