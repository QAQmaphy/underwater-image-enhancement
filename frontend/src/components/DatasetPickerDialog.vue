<template>
  <el-dialog
    :model-value="modelValue"
    :title="multiple ? '快捷测试图库（支持多选批量导入）' : '快捷测试图库（点击图片直接选中）'"
    width="min(940px, 94vw)"
    top="6vh"
    destroy-on-close
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div class="picker-shell">
      <!-- 顶部数据集分组标签 -->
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
          <span class="col-count">{{ col.count }}</span>
        </button>
      </div>

      <!-- 描述与快捷操作条 -->
      <div class="toolbar-row">
        <div class="col-desc">
          <el-tag v-if="activeCollection?.has_gt" size="small" type="success" effect="dark">
            含 GT 真值（自动算 PSNR/SSIM）
          </el-tag>
          <span>{{ activeCollection?.description }}</span>
        </div>

        <div class="tool-actions">
          <el-input
            v-model="keyword"
            size="small"
            placeholder="按文件名筛选..."
            clearable
            style="width: 165px"
            @keyup.enter="onSearch"
            @clear="onSearch"
          />
          <el-button v-if="!multiple" size="small" type="primary" plain @click="pickRandomOne">
            🎲 随机挑一张
          </el-button>
          <template v-else>
            <el-button size="small" plain @click="selectAllCurrentPage">全选本页</el-button>
            <el-button size="small" type="primary" plain @click="pickRandomBatch(6)">
              🎲 随机选 6 张
            </el-button>
            <el-button v-if="selectedList.length" size="small" type="danger" link @click="clearSelection">
              清空已选 ({{ selectedList.length }})
            </el-button>
          </template>
        </div>
      </div>

      <!-- 缩略图网格 -->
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
            <span v-if="img.has_gt" class="gt-badge">含 GT</span>
            <span v-if="multiple && isSelected(img)" class="check-badge">✓</span>
          </div>
          <div class="thumb-name" :title="img.filename">{{ img.filename }}</div>
        </div>
      </div>

      <el-empty v-if="!loading && images.length === 0" description="当前测试集下没有匹配图片" />

      <!-- 分页 -->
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
          <span class="selected-hint">已选 <b>{{ selectedList.length }}</b> 张图片</span>
          <el-button @click="emit('update:modelValue', false)">取消</el-button>
          <el-button
            type="primary"
            :disabled="selectedList.length === 0"
            @click="confirmMultiple"
          >
            确认导入 ({{ selectedList.length }} 张)
          </el-button>
        </div>
      </div>
    </div>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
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
      if (firstNonEmpty) {
        activeDatasetId.value = firstNonEmpty.id
      }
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
      if (props.multiple) {
        selectedMap.value = {}
      }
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
  gap: 6px;
  padding: 7px 12px;
  border-radius: 999px;
  border: 1.5px solid #cbd5e1;
  background: #f8fafc;
  color: #334155;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.16s ease;
}

.col-pill:hover {
  border-color: #38bdf8;
  color: #0369a1;
}

.col-pill.active {
  background: #0891b2;
  border-color: #0891b2;
  color: #ffffff;
}

.col-count {
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 999px;
  background: rgba(15, 23, 42, 0.1);
}

.col-pill.active .col-count {
  background: rgba(255, 255, 255, 0.24);
}

.toolbar-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  padding: 8px 12px;
  background: #f0f9ff;
  border-radius: 9px;
  border: 1px solid #bae6fd;
}

.col-desc {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: #334155;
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
  min-height: 240px;
  max-height: 430px;
  overflow-y: auto;
  padding: 2px;
}

.thumb-card {
  border: 2px solid #e2e8f0;
  border-radius: 9px;
  overflow: hidden;
  cursor: pointer;
  background: #fff;
  transition: all 0.15s ease;
}

.thumb-card:hover {
  border-color: #38bdf8;
  transform: translateY(-1px);
}

.thumb-card.selected {
  border-color: #0891b2;
  box-shadow: 0 0 0 2px rgba(8, 145, 178, 0.24);
}

.thumb-media {
  position: relative;
  width: 100%;
  height: 92px;
  background: #071426;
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
  padding: 1px 6px;
  border-radius: 4px;
  font-size: 10px;
  font-weight: 700;
  background: rgba(5, 150, 105, 0.88);
  color: #fff;
}

.check-badge {
  position: absolute;
  right: 5px;
  top: 5px;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: #0891b2;
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  font-weight: 700;
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.35);
}

.thumb-name {
  padding: 5px 6px;
  font-size: 11px;
  color: #334155;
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
  border-top: 1px solid #e2e8f0;
}

.confirm-bar {
  display: flex;
  align-items: center;
  gap: 10px;
}

.selected-hint {
  font-size: 13px;
  color: #334155;
}

@media (max-width: 860px) {
  .thumb-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
</style>
