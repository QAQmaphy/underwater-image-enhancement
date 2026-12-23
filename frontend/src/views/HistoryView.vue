<template>
  <div class="history-page">
    <div class="page-header">
      <div>
        <h1 class="page-title">历史记录与评估报表导出</h1>
        <p class="page-subtitle">
          无需登录，自动记录所有单图、对比、批处理与视频任务，支持筛选回看与一键导出 Excel 兼容的 CSV 实验数据表
        </p>
      </div>
      <div style="display: flex; gap: 10px">
        <el-button @click="loadHistory">刷新列表</el-button>
        <el-button type="success" @click="exportCsv">导出全部指标 CSV 报告</el-button>
      </div>
    </div>

    <div class="panel-card filter-bar">
      <el-select v-model="filters.task_type" placeholder="全部任务类型" clearable style="width: 150px" @change="onFilterChange">
        <el-option label="单图增强" value="single" />
        <el-option label="多算法对比" value="compare" />
        <el-option label="批量图像" value="batch" />
        <el-option label="视频增强" value="video" />
      </el-select>

      <el-select v-model="filters.algorithm_code" placeholder="全部算法" clearable style="width: 210px" @change="onFilterChange">
        <el-option v-for="a in algorithms" :key="a.code" :label="a.name" :value="a.code" />
      </el-select>

      <el-input
        v-model="filters.keyword"
        placeholder="按源文件名搜索..."
        clearable
        style="width: 240px"
        @keyup.enter="onFilterChange"
        @clear="onFilterChange"
      />
      <el-button type="primary" plain @click="onFilterChange">检索</el-button>
    </div>

    <div class="panel-card table-wrap">
      <el-table v-loading="loading" :data="rows" stripe size="small">
        <el-table-column label="预览" width="128">
          <template #default="{ row }">
            <div v-if="row.preview_input_url && row.preview_output_url" class="thumb-pair">
              <img :src="row.preview_input_url" alt="in" />
              <span>→</span>
              <img :src="row.preview_output_url" alt="out" />
            </div>
            <el-tag v-else size="small" type="info">{{ typeLabel(row.task_type) }}</el-tag>
          </template>
        </el-table-column>

        <el-table-column label="类型" width="88">
          <template #default="{ row }">
            <el-tag size="small" :type="typeColor(row.task_type)">{{ typeLabel(row.task_type) }}</el-tag>
          </template>
        </el-table-column>

        <el-table-column prop="source_name" label="源名称" min-width="115" show-overflow-tooltip />
        <el-table-column prop="algorithm_name" label="算法" min-width="120" show-overflow-tooltip />

        <el-table-column label="平均 UIQM" width="116">
          <template #default="{ row }">
            <span v-if="row.avg_uiqm_after !== null" class="mono-num">
              {{ row.avg_uiqm_before?.toFixed(2) }}→<b>{{ row.avg_uiqm_after?.toFixed(2) }}</b>
            </span>
            <span v-else>-</span>
          </template>
        </el-table-column>

        <el-table-column label="平均 UCIQE" width="120">
          <template #default="{ row }">
            <span v-if="row.avg_uciqe_after !== null" class="mono-num">
              {{ row.avg_uciqe_before?.toFixed(3) }}→<b>{{ row.avg_uciqe_after?.toFixed(3) }}</b>
            </span>
            <span v-else>-</span>
          </template>
        </el-table-column>

        <el-table-column label="耗时" width="82">
          <template #default="{ row }">
            <span class="mono-num">{{ formatElapsed(row.elapsed_ms) }}</span>
          </template>
        </el-table-column>

        <el-table-column label="时间" width="144">
          <template #default="{ row }">
            <span class="mono-num">{{ formatTime(row.created_at) }}</span>
          </template>
        </el-table-column>

        <el-table-column label="操作" width="102" fixed="right">
          <template #default="{ row }">
            <el-button size="small" type="primary" link @click="openDetail(row.task_id)">详情</el-button>
            <el-popconfirm title="确定删除这条记录及关联文件？" @confirm="onDelete(row.task_id)">
              <template #reference>
                <el-button size="small" type="danger" link>删除</el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>

      <div class="pager">
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="total"
          layout="total, prev, pager, next"
          @current-change="loadHistory"
        />
      </div>
    </div>

    <el-dialog v-model="detailOpen" :title="detailTask ? `任务详情 · ${detailTask.source_name}` : '任务详情'" width="860px">
      <div v-if="detailTask" class="detail-body">
        <div v-if="detailTask.task_type === 'video' && detailTask.output_media_url" style="margin-bottom: 16px">
          <video :src="detailTask.output_media_url" controls style="width: 100%; border-radius: 10px" />
        </div>

        <div v-if="detailTask.items.length">
          <ImageSplitSlider
            :before-url="detailTask.items[0].input_url"
            :after-url="detailTask.items[0].output_url"
            :after-label="detailTask.items[0].algorithm_name"
          />
          <div style="margin-top: 16px">
            <RgbHistogramChart
              :before="detailTask.items[0].metrics.histogram_before"
              :after="detailTask.items[0].metrics.histogram_after"
            />
          </div>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  deleteHistoryTask,
  fetchAlgorithms,
  fetchHistory,
  fetchHistoryDetail,
  getHistoryExportUrl,
} from '@/api/client'
import ImageSplitSlider from '@/components/ImageSplitSlider.vue'
import RgbHistogramChart from '@/components/RgbHistogramChart.vue'
import type { AlgorithmInfo, HistoryListItem, TaskStatus } from '@/types/api'

const algorithms = ref<AlgorithmInfo[]>([])
const rows = ref<HistoryListItem[]>([])
const loading = ref(false)
const page = ref(1)
const pageSize = 10
const total = ref(0)

const filters = reactive({
  task_type: '',
  algorithm_code: '',
  keyword: '',
})

const detailOpen = ref(false)
const detailTask = ref<TaskStatus | null>(null)

function typeLabel(t: string): string {
  return ({ single: '单图增强', compare: '多算法对比', batch: '批量图像', video: '视频增强' }[t] || t)
}

function typeColor(t: string): 'primary' | 'success' | 'warning' | 'info' {
  if (t === 'compare') return 'success'
  if (t === 'video') return 'warning'
  if (t === 'batch') return 'info'
  return 'primary'
}

function formatElapsed(ms: number): string {
  return ms >= 1000 ? `${(ms / 1000).toFixed(2)} s` : `${ms.toFixed(1)} ms`
}

function formatTime(iso: string): string {
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleString('zh-CN', { hour12: false })
}

async function loadHistory() {
  loading.value = true
  try {
    const res = await fetchHistory({
      page: page.value,
      page_size: pageSize,
      task_type: filters.task_type || undefined,
      algorithm_code: filters.algorithm_code || undefined,
      keyword: filters.keyword || undefined,
    })
    rows.value = res.items
    total.value = res.total
  } catch {
    ElMessage.error('加载历史记录失败')
  } finally {
    loading.value = false
  }
}

function onFilterChange() {
  page.value = 1
  loadHistory()
}

async function openDetail(taskId: string) {
  try {
    detailTask.value = await fetchHistoryDetail(taskId)
    detailOpen.value = true
  } catch {
    ElMessage.error('读取详情失败')
  }
}

async function onDelete(taskId: string) {
  try {
    await deleteHistoryTask(taskId)
    ElMessage.success('已删除历史记录')
    loadHistory()
  } catch {
    ElMessage.error('删除失败')
  }
}

function exportCsv() {
  window.open(getHistoryExportUrl(), '_blank')
}

onMounted(async () => {
  algorithms.value = await fetchAlgorithms(true)
  await loadHistory()
})
</script>

<style scoped>
.filter-bar {
  padding: 14px 16px;
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  align-items: center;
  margin-bottom: 16px;
}

.table-wrap {
  padding: 16px;
}

.thumb-pair {
  display: flex;
  align-items: center;
  gap: 5px;
}

.thumb-pair img {
  width: 44px;
  height: 32px;
  object-fit: cover;
  border-radius: 5px;
  border: 1px solid #e2e8f0;
}

.pager {
  margin-top: 16px;
  display: flex;
  justify-content: flex-end;
}
</style>
