<template>
  <div v-loading="loading" class="models-hub" element-loading-text="正在加载环境与算法信息...">
    <div class="page-header">
      <div>
        <h1 class="page-title">算法原理与深度学习扩展中心</h1>
        <p class="page-subtitle">
          查看运行环境状态、4 种传统水下图像增强算法核心原理，以及系统预留的 PyTorch / ONNX 深度学习模型插件接入规范
        </p>
      </div>
      <el-button @click="loadData">刷新状态</el-button>
    </div>

    <!-- 运行环境概览 -->
    <div v-if="status" class="status-grid">
      <div class="panel-card stat-card">
        <div class="stat-label">运行环境</div>
        <div class="stat-val">Python {{ status.python_version }}</div>
        <div class="stat-sub">OpenCV {{ status.opencv_version }} · FFmpeg {{ status.ffmpeg_available ? '已就绪' : '未安装' }}</div>
      </div>
      <div class="panel-card stat-card">
        <div class="stat-label">硬件加速检测</div>
        <div class="stat-val">{{ status.gpu_available ? 'CUDA GPU 就绪' : 'CPU 运行模式' }}</div>
        <div class="stat-sub">{{ status.gpu_name || '传统算法纯 CPU 毫秒级运行' }}</div>
      </div>
      <div class="panel-card stat-card">
        <div class="stat-label">算法引擎状态</div>
        <div class="stat-val">{{ status.traditional_algorithm_count }} 传统 + {{ status.dl_plugin_count }} 深度</div>
        <div class="stat-sub">策略模式统一调度，支持热扩展</div>
      </div>
      <div class="panel-card stat-card">
        <div class="stat-label">累计处理统计</div>
        <div class="stat-val mono-num">{{ status.total_tasks }} 任务 / {{ status.total_enhanced_images }} 图</div>
        <div class="stat-sub">SQLite 本地实时持久化</div>
      </div>
    </div>

    <div v-if="status && status.lan_ip" class="panel-card lan-banner">
      <div>
        <div class="lan-title">📱 手机 / 组员局域网同屏访问（同一 Wi-Fi 下浏览器直接打开）</div>
        <div class="lan-url mono-num">{{ lanAccessUrl }}</div>
      </div>
      <el-button type="primary" plain size="small" @click="copyLanUrl">复制局域网地址</el-button>
    </div>

    <!-- 已内置传统算法卡片 -->
    <div class="section-title">内置传统水下图像增强算法库（无需训练 · 参数实时可调）</div>
    <div class="algo-cards">
      <div v-for="algo in traditionalAlgos" :key="algo.code" class="panel-card algo-card">
        <div class="algo-top">
          <div>
            <div class="algo-title">{{ algo.name }}</div>
            <div class="algo-en">{{ algo.english_name }}</div>
          </div>
          <el-tag type="success">已启用</el-tag>
        </div>
        <div class="algo-tag-line">
          <el-tag size="small" type="primary" effect="plain">{{ algo.subcategory }}</el-tag>
          <el-tag v-if="algo.recommended_for_video" size="small" type="info" effect="plain">
            适合视频逐帧处理
          </el-tag>
        </div>
        <p class="algo-desc">{{ algo.description }}</p>
        <div class="principle-box">
          <b>算法原理：</b>{{ algo.principle }}
        </div>
        <div class="params-summary">
          可调参数：
          <el-tag v-for="p in algo.params" :key="p.name" size="small" style="margin: 2px 4px 2px 0">
            {{ p.label }} ({{ p.min }}~{{ p.max }})
          </el-tag>
        </div>
      </div>
    </div>

    <!-- 深度学习预留接口专区 -->
    <div class="section-title" style="margin-top: 24px">深度学习模型扩展接口（预留插件架构）</div>
    <div class="panel-card dl-card">
      <div class="dl-head">
        <div>
          <div class="algo-title">DeepLearningEnhancerBase 统一推理适配层</div>
          <div class="algo-en">支持 PyTorch (.pth/.pt) 与 ONNX Runtime (.onnx) 水下增强模型热插拔接入</div>
        </div>
        <el-tag type="warning" size="large">预留接口 · 待接入权重</el-tag>
      </div>

      <p class="algo-desc" style="margin-top: 10px">
        系统后端采用面向对象策略模式（<code>BaseEnhancer</code> + <code>EnhancerRegistry</code>），已在
        <code>backend/app/engines/dl_plugins/base_dl.py</code> 中封装好 RGB 归一化、16/32 倍数自动反射填充与裁剪、大图安全缩放和 GPU/CPU 自动设备管理。后续毕业设计或模型扩展时，仅需 3 步即可将 FUnIE-GAN、Water-Net、Ucolor 或 U-Shape Transformer 接入全系统（单图、多算法对比、批处理与视频管线全部自动适配，无需改动前端代码）：
      </p>

      <div class="dl-steps">
        <div class="dl-step">
          <span class="step-num">1</span>
          <div>
            <b>安装深度学习依赖</b>
            <div class="code-line">uv sync --extra dl</div>
          </div>
        </div>
        <div class="dl-step">
          <span class="step-num">2</span>
          <div>
            <b>放置模型权重文件</b>
            <div class="code-line">backend/weights/your_model.onnx (或 .pth)</div>
          </div>
        </div>
        <div class="dl-step">
          <span class="step-num">3</span>
          <div>
            <b>继承基类并注册插件</b>
            <div class="code-line">参考 dl_plugins/example_plugin.py 在 registry.py 注册即可</div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { fetchAlgorithms, fetchSystemStatus } from '@/api/client'
import type { AlgorithmInfo, SystemStatus } from '@/types/api'

const algorithms = ref<AlgorithmInfo[]>([])
const status = ref<SystemStatus | null>(null)
const loading = ref(true)

const traditionalAlgos = computed(() =>
  algorithms.value.filter((a) => a.category === 'traditional')
)

const lanAccessUrl = computed(() => {
  const ip = status.value?.lan_ip || '127.0.0.1'
  const port = window.location.port || '8000'
  return `http://${ip}:${port}`
})

async function copyLanUrl() {
  try {
    await navigator.clipboard.writeText(lanAccessUrl.value)
    ElMessage.success(`已复制地址: ${lanAccessUrl.value}`)
  } catch {
    ElMessage.info(lanAccessUrl.value)
  }
}

async function loadData() {
  loading.value = true
  try {
    const [algos, st] = await Promise.all([fetchAlgorithms(), fetchSystemStatus()])
    algorithms.value = algos
    status.value = st
  } finally {
    loading.value = false
  }
}

onMounted(loadData)
</script>

<style scoped>
.status-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 22px;
}

.stat-card {
  padding: 16px;
}

.stat-label {
  font-size: 12px;
  color: #64748b;
}

.stat-val {
  font-size: 18px;
  font-weight: 700;
  color: #071426;
  margin: 6px 0 4px;
}

.stat-sub {
  font-size: 11px;
  color: #64748b;
}

.lan-banner {
  padding: 12px 16px;
  margin-bottom: 20px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  background: linear-gradient(90deg, #f0f9ff 0%, #ecfeff 100%);
  border-color: #bae6fd;
}

.lan-title {
  font-size: 13px;
  font-weight: 700;
  color: #0369a1;
}

.lan-url {
  margin-top: 3px;
  font-size: 14px;
  font-weight: 700;
  color: #0f172a;
}

.section-title {
  font-size: 16px;
  font-weight: 700;
  color: #071426;
  margin-bottom: 12px;
}

.algo-cards {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.algo-card {
  padding: 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.algo-top,
.dl-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
}

.algo-title {
  font-size: 16px;
  font-weight: 700;
  color: #0f172a;
}

.algo-en {
  font-size: 12px;
  color: #64748b;
  margin-top: 2px;
}

.algo-tag-line {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.algo-desc {
  margin: 0;
  font-size: 13px;
  color: #334155;
  line-height: 1.6;
}

.principle-box {
  background: #f0f9ff;
  border-left: 3px solid #0891b2;
  padding: 10px 12px;
  border-radius: 6px;
  font-size: 12px;
  color: #1e293b;
  line-height: 1.55;
}

.params-summary {
  font-size: 12px;
  color: #475569;
}

.dl-card {
  padding: 20px;
  border: 1.5px dashed #0891b2;
  background: linear-gradient(180deg, #ffffff 0%, #f0f9ff 100%);
}

.dl-steps {
  margin-top: 14px;
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.dl-step {
  background: #fff;
  border: 1px solid #bae6fd;
  border-radius: 10px;
  padding: 12px;
  display: flex;
  gap: 10px;
  align-items: flex-start;
}

.step-num {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: #0891b2;
  color: #fff;
  font-size: 12px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.code-line {
  margin-top: 4px;
  font-size: 11px;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  color: #0369a1;
  background: #f0f9ff;
  padding: 4px 7px;
  border-radius: 5px;
  overflow-wrap: break-word;
  word-break: normal;
}

@media (max-width: 1020px) {
  .status-grid,
  .algo-cards,
  .dl-steps {
    grid-template-columns: 1fr;
  }
}
</style>
