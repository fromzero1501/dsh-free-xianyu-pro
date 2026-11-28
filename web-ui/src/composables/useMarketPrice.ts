import { computed, reactive, ref } from 'vue'
import {
  lookupMarketPrices,
  type MarketPriceMode,
  type MarketPriceQuery,
  type MarketPriceResult,
} from '@/api/marketPrice'

const STORAGE_KEY = 'xianyu.showXianyuPrice'
const BATCH_SIZE = 5

// 服务/配件类帖子（同城安装、维修、租赁、教程…）没有市场比价意义，前端先挡掉，不占批次
const SERVICE_WORDS = [
  '维修', '安装', '上门', '服务', '教程', '说明书', '配件', '租赁', '出租', '招租',
  '换购', '回收', '批发', '定制', '代购', '加盟', '培训', '课程', '咨询', '师傅',
  '贴膜', '刷机',
]

type QueueEntry = MarketPriceQuery & { mode: MarketPriceMode }

function looksLikeService(text: string): boolean {
  const head = text.slice(0, 40)
  return SERVICE_WORDS.some((word) => head.includes(word))
}

function readShowXianyuPrice(): boolean {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (raw === null) return true
    return raw !== '0'
  } catch {
    return true
  }
}

const showXianyuPrice = ref(readShowXianyuPrice())
const prices = reactive<Record<string, MarketPriceResult>>({})
const queue: QueueEntry[] = []
const requested = new Set<string>()
const refreshingKeys = new Set<string>()
const running = ref(false)

let timer: ReturnType<typeof setTimeout> | null = null

function scheduleFlush(delay = 200) {
  if (timer !== null) return
  timer = setTimeout(() => {
    timer = null
    void flush()
  }, delay)
}

async function flush() {
  if (running.value) return
  const first = queue[0]
  if (!first) return
  const mode = first.mode
  const batch: QueueEntry[] = []
  for (let i = 0; i < queue.length && batch.length < BATCH_SIZE; ) {
    const entry = queue[i]
    if (!entry) break
    if (entry.mode !== mode) {
      i += 1
      continue
    }
    batch.push(entry)
    queue.splice(i, 1)
  }
  if (batch.length === 0) return
  running.value = true
  try {
    const result = await lookupMarketPrices(batch, { mode })
    Object.entries(result).forEach(([key, value]) => {
      prices[key] = value
    })
  } catch {
    batch.forEach((entry) => {
      prices[entry.key] = { error: 'lookup-failed' }
    })
  } finally {
    batch.forEach((entry) => refreshingKeys.delete(entry.key))
    running.value = false
    if (queue.length > 0) scheduleFlush(150)
  }
}

export function useMarketPrice() {
  /** 页面加载：只读后端缓存，不触发任何抓取 */
  function enqueue(items: MarketPriceQuery[]) {
    let queued = false
    items.forEach((item) => {
      const key = String(item.key || '').trim()
      const query = String(item.query || '').trim()
      if (!key || query.length < 2) return
      if (requested.has(key)) return
      requested.add(key)
      if (looksLikeService(query)) {
        prices[key] = { skipped: 'service' }
        return
      }
      queue.push({ key, query, brand: (item.brand || '').trim(), mode: 'cache' })
      queued = true
    })
    if (queued) scheduleFlush()
  }

  /** 用户主动点「获取价位」：允许起浏览器，抓完写缓存 */
  function refresh(items: MarketPriceQuery[]) {
    let queued = false
    items.forEach((item) => {
      const key = String(item.key || '').trim()
      const query = String(item.query || '').trim()
      if (!key || query.length < 2) return
      if (refreshingKeys.has(key)) return
      if (looksLikeService(query)) {
        prices[key] = { skipped: 'service' }
        return
      }
      refreshingKeys.add(key)
      requested.add(key)
      const previous = prices[key]
      if (!previous || typeof previous.recent_price !== 'number') {
        prices[key] = { pending: true }
      }
      queue.push({ key, query, brand: (item.brand || '').trim(), mode: 'refresh' })
      queued = true
    })
    if (queued) scheduleFlush(0)
  }

  function refreshOne(item: MarketPriceQuery) {
    refresh([item])
  }

  function priceFor(key: string): MarketPriceResult | undefined {
    return prices[String(key || '')]
  }

  function isRefreshing(key?: string): boolean {
    if (key) return refreshingKeys.has(String(key))
    return refreshingKeys.size > 0
  }

  function setShowXianyuPrice(value: boolean) {
    showXianyuPrice.value = value
    try {
      localStorage.setItem(STORAGE_KEY, value ? '1' : '0')
    } catch {
      // ignore
    }
  }

  function reset() {
    requested.clear()
    refreshingKeys.clear()
    queue.splice(0, queue.length)
    Object.keys(prices).forEach((key) => {
      delete prices[key]
    })
  }

  return {
    prices,
    priceFor,
    enqueue,
    refresh,
    refreshOne,
    isRefreshing,
    reset,
    isLoading: computed(() => running.value || queue.length > 0),
    showXianyuPrice: computed(() => showXianyuPrice.value),
    setShowXianyuPrice,
  }
}
