<script setup lang="ts">
import { ref, computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { ResultItem } from '@/types/result.d.ts'
import {
  Card,
  CardContent,
  CardFooter,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import Badge from '@/components/ui/badge/Badge.vue'
import { ExternalLink, TrendingUp, TrendingDown, Info, User, Clock, CheckCircle2, XCircle, AlertCircle, EyeOff, Eye, Store, Heart } from 'lucide-vue-next'
import { formatDateTime } from '@/i18n'
import { useMarketPrice } from '@/composables/useMarketPrice'

interface Props {
  item: ResultItem
}

const props = defineProps<Props>()
const emit = defineEmits<{
  (e: 'toggle-block', item: ResultItem): void
  (e: 'toggle-favorite', item: ResultItem): void
}>()
const { t } = useI18n()
const { priceFor, showXianyuPrice, refreshOne, isRefreshing } = useMarketPrice()

const info = props.item.商品信息
const seller = props.item.卖家信息
const ai = props.item.ai_analysis
const priceInsight = props.item.price_insight

const isRecommended = ai?.is_recommended === true
const recommendationStatus = computed(() => {
  if (ai?.is_recommended === true) return { label: t('results.card.strongRecommend'), color: 'bg-emerald-500', icon: CheckCircle2, text: 'text-emerald-600', bg: 'bg-emerald-50' }
  if (ai?.is_recommended === false) return { label: t('results.card.notRecommended'), color: 'bg-rose-500', icon: XCircle, text: 'text-rose-600', bg: 'bg-rose-50' }
  return { label: t('results.card.pending'), color: 'bg-amber-500', icon: AlertCircle, text: 'text-amber-600', bg: 'bg-amber-50' }
})

const imageUrl = info.商品图片列表?.[0] || info.商品主图链接 || ''
const crawlTime = props.item.爬取时间
  ? formatDateTime(props.item.爬取时间, { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
  : t('common.unknown')
const matchScore = ai?.value_score ?? 0
const isHidden = computed(() => props.item._effective_hidden === true || props.item._status === 'hidden')
const isRuleHidden = computed(() => props.item._hidden_reason === 'rule')
const canToggleBlock = computed(() => props.item._hidden_reason !== 'rule' && props.item._hidden_reason !== 'expired')
const hiddenLabel = computed(() => {
  if (props.item._hidden_reason === 'rule') return t('results.card.blacklisted')
  if (props.item._hidden_reason === 'expired') return t('results.card.expired')
  return t('results.card.hidden')
})

const aiName = computed(() => String(ai?.product_name || '').trim())
// 卡片介绍直接用闲鱼原文（标题与卖家描述在抓取时是连成一整段的「商品标题」）
const originalDesc = computed(() => String(info.商品标题 || '').trim())
// 没有 AI 短名时，用原文的第一句做标题，避免标题与介绍整段重复
const titleFallback = computed(() => {
  const raw = originalDesc.value
  const first = raw.split(/[。！？\n]/)[0] || raw
  return first.slice(0, 40)
})
const marketPrice = computed(() => priceFor(info.商品ID))
// ok：有匹配样本；no-match：搜到但一条都不是同款；pending：本地还没抓过；service：服务类帖子不查；none：没有查询词
const marketState = computed<'ok' | 'no-match' | 'pending' | 'service' | 'none'>(() => {
  const value = marketPrice.value
  if (!value) return 'none'
  if (value.skipped === 'no-match') return 'no-match'
  if (value.skipped) return 'service'
  if (typeof value.recent_price === 'number' || typeof value.low_price === 'number') return 'ok'
  if (value.pending) return 'pending'
  return 'none'
})
const marketQuery = computed(() => String(ai?.product_name || props.item.搜索关键字 || '').trim())
const marketFetching = computed(() => isRefreshing(info.商品ID))
const marketRecent = computed(() => {
  const value = marketPrice.value?.recent_price
  return typeof value === 'number' ? `¥${value}` : '—'
})
const marketLow = computed(() => {
  const value = marketPrice.value?.low_price
  return typeof value === 'number' ? `¥${value}` : '—'
})

function formatMarketDate(value?: string): string {
  const raw = String(value || '').trim()
  const match = /^(\d{2})-(\d{2})-(\d{2})$/.exec(raw)
  return match ? `20${match[1]}-${match[2]}-${match[3]}` : raw
}

const marketRecentDate = computed(
  () => formatMarketDate(marketPrice.value?.recent_date) || t('results.card.marketDateUnknown'),
)
const marketLowDate = computed(
  () => formatMarketDate(marketPrice.value?.low_date) || t('results.card.marketDateUnknown'),
)

function handleFetchMarket() {
  if (marketFetching.value) return
  refreshOne({
    key: String(info.商品ID || ''),
    query: marketQuery.value,
    brand: String(ai?.product_brand || '').trim(),
  })
}
const marketHidden = computed(() => marketState.value === 'service' || marketState.value === 'none')

const isFavorite = computed(() => props.item._favorite === true)
const expanded = ref(false)
const introExpanded = ref(false)
</script>

<template>
  <Card
    class="group flex flex-col h-full border-none shadow-glass hover:shadow-card-hover transition-all duration-300 rounded-2xl overflow-hidden bg-white/80 backdrop-blur-sm"
    :class="{ 'opacity-50': isHidden, 'ring-2 ring-rose-400/80 bg-rose-50/70 shadow-rose-100': isFavorite && !isHidden }"
  >
    <!-- Image Header -->
    <div class="relative aspect-[4/3] overflow-hidden">
      <div class="absolute inset-0 bg-slate-200 animate-pulse" v-if="!imageUrl"></div>
      <img
        v-else
        :src="imageUrl"
        :alt="info.商品标题"
        class="w-full h-full object-cover transition-transform duration-500 group-hover:scale-110"
        loading="lazy"
      />
      <!-- Hidden overlay -->
      <div v-if="isHidden" class="absolute inset-0 bg-black/30 flex items-center justify-center">
        <span class="text-white/80 text-xs font-semibold uppercase tracking-wider">{{ hiddenLabel }}</span>
      </div>
      <!-- Overlays -->
      <div class="absolute top-3 left-3 flex gap-2">
        <Badge v-if="isRecommended && !isHidden" variant="default" class="bg-emerald-500/90 backdrop-blur-md border-none shadow-sm">
          {{ t('results.card.curated') }}
        </Badge>
        <Badge v-if="isRuleHidden" variant="secondary" class="bg-slate-900/75 text-white border-none backdrop-blur-md shadow-md">
          {{ t('results.card.blacklisted') }}
        </Badge>
      </div>
      <div class="absolute top-3 right-3 flex gap-1.5">
        <button
          type="button"
          @click.stop="emit('toggle-favorite', props.item)"
          :aria-label="isFavorite ? t('results.card.unfavorite') : t('results.card.favorite')"
          :aria-pressed="isFavorite"
          class="flex rounded-full p-1.5 backdrop-blur-md border shadow-sm transition-colors"
          :class="isFavorite
            ? 'bg-rose-500/90 text-white border-rose-300/70 hover:bg-rose-600/90'
            : 'bg-white/30 text-white border-white/40 hover:bg-white/50'"
        >
          <Heart class="w-4 h-4" :class="{ 'fill-current': isFavorite }" />
        </button>
        <button
          v-if="canToggleBlock"
          type="button"
          @click="emit('toggle-block', props.item)"
          :aria-label="isHidden ? t('results.card.unblock') : t('results.card.block')"
          class="flex rounded-full bg-white/30 p-1.5 text-white backdrop-blur-md border border-white/40 shadow-sm opacity-100 transition-opacity sm:opacity-0 sm:group-hover:opacity-100 sm:focus-visible:opacity-100 hover:bg-white/50"
        >
          <EyeOff v-if="!isHidden" class="w-4 h-4" />
          <Eye v-else class="w-4 h-4" />
        </button>
         <a
           :href="info.商品链接"
           target="_blank"
           rel="noopener noreferrer"
           :aria-label="t('results.card.detail')"
           class="flex rounded-full bg-white/30 p-1.5 text-white backdrop-blur-md border border-white/40 shadow-sm opacity-100 transition-opacity sm:opacity-0 sm:group-hover:opacity-100 sm:focus-visible:opacity-100"
         >
            <ExternalLink class="w-4 h-4" />
         </a>
      </div>
    </div>

    <CardHeader class="p-4 pb-1">
      <!-- AI 提炼的商品名在价格上方 -->
      <CardTitle class="text-base font-semibold text-slate-800 line-clamp-2 leading-snug">
        <a :href="info.商品链接" target="_blank" rel="noopener noreferrer" class="hover:text-primary transition-colors">
          {{ aiName || titleFallback }}
        </a>
      </CardTitle>
      <div class="flex items-baseline gap-1 mt-2">
        <span class="text-2xl font-bold text-rose-600 tracking-tight">{{ info.当前售价 }}</span>
        <span v-if="info['商品原价']" class="text-xs text-slate-400 line-through mb-1">{{ info['商品原价'] }}</span>
      </div>
      <!-- 商品介绍（闲鱼原描述）在价格下方 -->
      <p
        v-if="originalDesc"
        class="mt-1.5 text-xs leading-relaxed text-slate-500 whitespace-pre-line cursor-pointer"
        :class="{ 'line-clamp-2': !introExpanded }"
        @click="introExpanded = !introExpanded"
      >
        {{ originalDesc }}
      </p>
    </CardHeader>

    <CardContent class="p-4 pt-2 flex-grow">
      <!-- AI Insight Section -->
      <div class="rounded-xl p-3 border border-slate-100" :class="recommendationStatus.bg">
        <div class="flex items-center justify-between mb-2">
          <div class="flex items-center gap-2">
            <component :is="recommendationStatus.icon" class="w-4 h-4" :class="recommendationStatus.text" />
            <span class="text-sm font-bold" :class="recommendationStatus.text">{{ recommendationStatus.label }}</span>
          </div>
          <div class="flex items-center gap-1">
             <span class="text-[10px] font-medium uppercase tracking-wider text-slate-400">AI Match</span>
             <span class="text-sm font-black" :class="recommendationStatus.text">{{ matchScore }}%</span>
          </div>
        </div>

        <div class="w-full h-1.5 bg-white/50 rounded-full overflow-hidden mb-3">
          <div
            class="h-full transition-all duration-1000 ease-out rounded-full"
            :class="recommendationStatus.color"
            :style="{ width: `${matchScore}%` }"
          ></div>
        </div>

        <p class="text-xs leading-relaxed text-slate-600" :class="{ 'line-clamp-2': !expanded }">
           {{ ai?.reason || t('results.card.analyzing') }}
        </p>

        <button
          type="button"
          v-if="ai?.reason && ai.reason.length > 50"
          @click="expanded = !expanded"
          class="mt-1 text-[10px] font-bold uppercase text-primary/70 hover:text-primary transition-colors flex items-center gap-1"
        >
          {{ expanded ? t('results.card.collapse') : t('results.card.expand') }}
          <Info class="w-3 h-3" />
        </button>
      </div>

      <!-- 闲鱼价位（可隐藏） -->
      <div v-if="showXianyuPrice && priceInsight?.observation_count" class="mt-4 grid grid-cols-2 gap-3">
        <div class="bg-slate-50/50 p-2.5 rounded-xl border border-slate-100/50 group/stat">
          <div class="flex items-center gap-1.5 text-[10px] font-medium text-slate-400 mb-1">
            <TrendingUp class="w-3 h-3" /> {{ t('results.card.xianyuMarketAvg') }}
          </div>
          <div class="text-sm font-bold text-slate-700">
            {{ priceInsight.market_avg_price ? `¥${priceInsight.market_avg_price}` : '—' }}
          </div>
        </div>
        <div class="bg-slate-50/50 p-2.5 rounded-xl border border-slate-100/50">
          <div class="flex items-center gap-1.5 text-[10px] font-medium text-slate-400 mb-1">
            <TrendingDown class="w-3 h-3" /> {{ t('results.card.xianyuHistoricalLow') }}
          </div>
          <div class="text-sm font-bold text-slate-700">
            {{ priceInsight.min_price ? `¥${priceInsight.min_price}` : '—' }}
          </div>
        </div>
      </div>

      <!-- 市场价位（什么值得买前 5 个商品；只在有同款样本时给数） -->
      <div v-if="!marketHidden" class="mt-3 grid grid-cols-2 gap-3">
        <div class="bg-indigo-50/60 p-2.5 rounded-xl border border-indigo-100/70">
          <div class="flex items-center gap-1.5 text-[10px] font-medium text-indigo-400 mb-1">
            <Store class="w-3 h-3" /> {{ t('results.card.marketRecent') }}
          </div>
          <template v-if="marketState === 'ok'">
            <div class="text-sm font-bold text-indigo-700">{{ marketRecent }}</div>
            <div class="text-[10px] text-indigo-400 mt-0.5">{{ marketRecentDate }}</div>
          </template>
          <div v-else class="text-xs text-indigo-400">
            {{ marketState === 'pending' ? t('results.card.marketPending') : t('results.card.marketNoMatch') }}
          </div>
        </div>
        <div class="bg-indigo-50/60 p-2.5 rounded-xl border border-indigo-100/70">
          <div class="flex items-center gap-1.5 text-[10px] font-medium text-indigo-400 mb-1">
            <TrendingDown class="w-3 h-3" /> {{ t('results.card.marketLow') }}
          </div>
          <template v-if="marketState === 'ok'">
            <div class="text-sm font-bold text-indigo-700">{{ marketLow }}</div>
            <div class="text-[10px] text-indigo-400 mt-0.5">{{ marketLowDate }}</div>
          </template>
          <div v-else class="text-xs text-indigo-400">
            {{ marketState === 'pending' ? t('results.card.marketPending') : t('results.card.marketNoMatch') }}
          </div>
        </div>
      </div>
      <button
        v-if="!marketHidden && marketState !== 'ok'"
        type="button"
        class="mt-1.5 text-[10px] font-bold uppercase text-indigo-500 hover:text-indigo-700 disabled:opacity-50"
        :disabled="marketFetching"
        @click="handleFetchMarket"
      >
        {{ marketFetching ? t('results.card.marketFetching') : t('results.card.marketFetch') }}
      </button>
    </CardContent>

    <CardFooter class="px-4 py-3 bg-slate-50/30 border-t border-slate-100/60 flex items-center justify-between text-[10px]">
      <div class="flex items-center gap-3 text-slate-400">
        <div class="flex items-center gap-1">
          <User class="w-3 h-3" />
          <span class="truncate max-w-[60px]">{{ seller.卖家昵称 || info.卖家昵称 || t('results.card.anonymous') }}</span>
        </div>
        <div class="flex items-center gap-1">
          <Clock class="w-3 h-3" />
          <span>{{ crawlTime }}</span>
        </div>
      </div>
      <a :href="info.商品链接" target="_blank" rel="noopener noreferrer" class="flex items-center gap-1 text-primary font-bold hover:gap-1.5 transition-all">
        {{ t('results.card.detail') }} <ExternalLink class="w-3 h-3" />
      </a>
    </CardFooter>
  </Card>
</template>
