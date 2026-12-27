<template>
  <el-dialog
    :model-value="modelValue"
    :title="multiple ? 'DATASET LIBRARY // 快捷测试图库（支持多选）' : 'DATASET LIBRARY // 快捷测试图库'"
    width="min(960px, 94vw)"
    top="6vh"
    destroy-on-close
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div class="picker-shell">
      <div class="collection-tabs">
        <button
          v-for="col in collections"
          :key="col.id"
          type="button"
          class="col-pill"
          :class="{ active: activeDatasetId === col.id }"
          @click="switchDataset(col.id)"
        >
          <span class="col-name">{{ col.name }}</span>
          <span class="col-count mono-num">{{ col.count }}</span>
        </button>
      </div>

      <div class="toolbar-row">
        <div class="col-desc">
          <span v-if="activeCollection?.has_gt" class="gt-pill mono-num">GT PAIRED</span>
          <span>{{ activeCollection?.description }}</span>
        </div>

        <div class="tool-actions">
          <el-input
            v-model="keyword"
            size="small"
            placeholder="按文件名筛选..."
            clearable
            style="width: 160px"
            @keyup.enter="onSearch"
            @clear="onSearch"
          />
          <button v-if="!multiple" type="button" class="btn-ghost" @click="pickRandomOne">
            <el-icon><Refresh /></el-icon>
            随机挑一张
          </button>
          <template v-else>
            <button type="button" class="btn-ghost" @click="selectAllCurrentPage">全选本页</button>
            <button type="button" class="btn-ghost" @click="pickRandomBatch(6)">
              <el-icon><Refresh /></el-icon>
              随机选 6 张
            </button>
            <el-button
              v-if="selectedList.length"
              size="small"
              type="danger"
              link
              @click="clearSelection"
            >
              清空 ({{ selectedList.length }})
            </el-button>
          </template>
        </div>
      </div>

      <div v-loading="loading" class="thumb-grid">
        <div
          v-for="img in images"
          :key="`${img.dataset_id}:${img.filename}`"
          class="thumb-card"
          :class="{ selected: isSelected(img) }"
          @click="onCardClick(img)"
        >
          <div class="thumb-media">
            <img :src="img.thumb_url" :alt="img.filename" loading="lazy" />
            <span v-if="img.has_gt" class="gt-badge mono-num">GT</span>
            <span v-if="multiple && isSelected(img)" class="check-badge">✓</span>
          </div>
          <div class="thumb-name mono-num" :title="img.filename">{{ img.filename }}</div>
        </div>
      </div>

      <el-empty v-if="!loading && images.length === 0" description="当前测试集下暂无图片（可向 datasets/custom/ 拖入）" />

      <div class="picker-footer">
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="total"
          layout="total, prev, pager, next"
          small
          @current-change="loadImages"
        />
        <div v-if="multiple" class="confirm-bar">
          <span class="selected-hint mono-num">SELECTED: <b>{{ selectedList.length }}</b></span>
          <button type="button" class="btn-ghost" @click="emit('update:modelValue', false)">取消</button>
          <button
            type="button"
            class="btn-signal"
            :disabled="selectedList.length === 0"
            @click="confirmMultiple"
          >
            确认导入 ({{ selectedList.length }} 张)
          </button>
        </div>
      </div>
    </div>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import { fetchDatasetImages, fetchDatasets } from '@/api/client'
import type { DatasetCollection, DatasetImageItem } from '@/types/api'

const props = withDefaults(
  defineProps<{
    modelValue: boolean
    multiple?: boolean
  }>(),
  {
    multiple: false,
  }
)

const emit = defineEmits<{
  'update:modelValue': [val: boolean]
  select: [item: DatasetImageItem]
  'select-many': [items: DatasetImageItem[]]
}>()

const collections = ref<DatasetCollection[]>([])
const activeDatasetId = ref<string>('uieb_t90')
const images = ref<DatasetImageItem[]>([])
const loading = ref(false)
const page = ref(1)
const pageSize = 24
const total = ref(0)
const keyword = ref('')
const selectedMap = ref<Record<string, DatasetImageItem>>({})

const activeCollection = computed(() =>
  collections.value.find((c) => c.id === activeDatasetId.value)
)

const selectedList = computed(() => Object.values(selectedMap.value))

function itemKey(item: DatasetImageItem): string {
  return `${item.dataset_id}::${item.filename}`
}

function isSelected(item: DatasetImageItem): boolean {
  return Boolean(selectedMap.value[itemKey(item)])
}

async function initCollections() {
  try {
    const list = await fetchDatasets()
    collections.value = list
    if (!collections.value.some((c) => c.id === activeDatasetId.value)) {
      const firstNonEmpty = list.find((c) => c.count > 0) || list[0]
      if (firstNonEmpty) activeDatasetId.value = firstNonEmpty.id
    }
  } catch {
    ElMessage.error('加载快捷测试图库列表失败')
    return
  }
  await loadImages()
}

async function loadImages() {
  if (!activeDatasetId.value) return
  loading.value = true
  try {
    const res = await fetchDatasetImages(activeDatasetId.value, {
      page: page.value,
      page_size: pageSize,
      keyword: keyword.value || undefined,
    })
    images.value = res.items
    total.value = res.total
  } catch {
    ElMessage.error('读取测试集图片失败')
  } finally {
    loading.value = false
  }
}

function switchDataset(id: string) {
  if (activeDatasetId.value === id) return
  activeDatasetId.value = id
  page.value = 1
  keyword.value = ''
  loadImages()
}

function onSearch() {
  page.value = 1
  loadImages()
}

function onCardClick(img: DatasetImageItem) {
  if (!props.multiple) {
    emit('select', img)
    emit('update:modelValue', false)
    return
  }
  const key = itemKey(img)
  if (selectedMap.value[key]) {
    const next = { ...selectedMap.value }
    delete next[key]
    selectedMap.value = next
  } else {
    selectedMap.value = { ...selectedMap.value, [key]: img }
  }
}

function selectAllCurrentPage() {
  const next = { ...selectedMap.value }
  images.value.forEach((img) => {
    next[itemKey(img)] = img
  })
  selectedMap.value = next
}

function clearSelection() {
  selectedMap.value = {}
}

function pickRandomOne() {
  if (!images.value.length) return
  const picked = images.value[Math.floor(Math.random() * images.value.length)]
  emit('select', picked)
  emit('update:modelValue', false)
}

function pickRandomBatch(count: number) {
  if (!images.value.length) return
  const pool = [...images.value].sort(() => Math.random() - 0.5)
  const chosen = pool.slice(0, Math.min(count, pool.length))
  const next = { ...selectedMap.value }
  chosen.forEach((img) => {
    next[itemKey(img)] = img
  })
  selectedMap.value = next
}

function confirmMultiple() {
  emit('select-many', selectedList.value)
  emit('update:modelValue', false)
}

watch(
  () => props.modelValue,
  (open) => {
    if (open) {
      if (props.multiple) selectedMap.value = {}
      initCollections()
    }
  }
)
</script>

<style scoped>
.picker-shell {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.collection-tabs {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.col-pill {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 6px 12px;
  border: 1px solid var(--border-strong);
  background: var(--bg-elevated);
  color: var(--text-secondary);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  clip-path: polygon(0 0, calc(100% - 7px) 0, 100% 7px, 100% 100%, 7px 100%, 0 calc(100% - 7px));
  transition: all 0.15s ease;
}

.col-pill:hover {
  border-color: var(--accent-sonar);
  color: var(--text-main);
}

.col-pill.active {
  background: var(--accent-signal);
  border-color: var(--accent-signal-border);
  color: var(--accent-signal-ink);
  font-weight: 700;
}

.col-count {
  font-size: 10px;
  padding: 1px 6px;
  background: rgba(15, 23, 42, 0.08);
}

.toolbar-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  padding: 8px 12px;
  background: var(--bg-sub);
  border: 1px solid var(--border-hairline);
}

.col-desc {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: var(--text-secondary);
}

.gt-pill {
  font-size: 10px;
  font-weight: 700;
  padding: 2px 6px;
  background: var(--accent-gain-bg);
  border: 1px solid rgba(5, 150, 105, 0.38);
  color: var(--accent-gain);
}

.tool-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.thumb-grid {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 10px;
  min-height: 220px;
  max-height: 410px;
  overflow-y: auto;
  padding: 2px;
}

.thumb-card {
  border: 1.5px solid var(--border-hairline);
  overflow: hidden;
  cursor: pointer;
  background: var(--bg-panel);
  transition: all 0.15s ease;
}

.thumb-card:hover {
  border-color: var(--accent-sonar);
  transform: translateY(-1px);
}

.thumb-card.selected {
  border-color: var(--accent-sonar);
  box-shadow: 0 0 0 2px var(--accent-sonar-dim);
}

.thumb-media {
  position: relative;
  width: 100%;
  height: 88px;
  background: var(--bg-sub);
  overflow: hidden;
}

.thumb-media img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.gt-badge {
  position: absolute;
  left: 5px;
  top: 5px;
  padding: 1px 5px;
  font-size: 9px;
  font-weight: 800;
  background: #0f172a;
  color: #ffffff;
}

.check-badge {
  position: absolute;
  right: 5px;
  top: 5px;
  width: 20px;
  height: 20px;
  background: var(--accent-signal);
  color: var(--accent-signal-ink);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 800;
}

.thumb-name {
  padding: 5px 6px;
  font-size: 10px;
  color: var(--text-secondary);
  text-align: center;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.picker-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  padding-top: 8px;
  border-top: 1px solid var(--border-hairline);
}

.confirm-bar {
  display: flex;
  align-items: center;
  gap: 10px;
}

.selected-hint {
  font-size: 12px;
  color: var(--text-secondary);
}

.selected-hint b {
  color: var(--accent-sonar-strong);
}

@media (max-width: 860px) {
  .thumb-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
</style>
