<template>
  <div class="app-shell">
    <aside class="sidebar">
      <div class="brand">
        <div class="brand-logo">🌊</div>
        <div>
          <div class="brand-name">AquaVision</div>
          <div class="brand-sub">水下图像增强系统</div>
        </div>
      </div>

      <nav class="nav-list">
        <RouterLink
          v-for="item in navItems"
          :key="item.path"
          :to="item.path"
          class="nav-item"
          :class="{ active: route.path === item.path }"
        >
          <el-icon class="nav-icon"><component :is="item.icon" /></el-icon>
          <div class="nav-text">
            <div class="nav-title">{{ item.label }}</div>
            <div class="nav-desc">{{ item.desc }}</div>
          </div>
        </RouterLink>
      </nav>

      <div class="sidebar-footer">
        <div class="status-pill">
          <span class="dot" :class="{ ok: backendHealthy }" />
          <span>{{ backendHealthy ? '推理服务运行中' : '等待后端连接...' }}</span>
        </div>
        <div class="footer-note">
          内置 4 种传统算法 · 预留深度学习插件接口
        </div>
      </div>
    </aside>

    <main class="main-content">
      <RouterView />
    </main>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import {
  Clock,
  Cpu,
  DataAnalysis,
  Picture,
  VideoCamera,
} from '@element-plus/icons-vue'
import axios from 'axios'

const route = useRoute()
const backendHealthy = ref(false)

const navItems = [
  { path: '/', label: '单图增强工作台', desc: '实时调参 · 分屏 · 放大镜', icon: Picture },
  { path: '/compare', label: '多算法对比实验室', desc: '横向评估 · 直方图 · 雷达图', icon: DataAnalysis },
  { path: '/batch-video', label: '批量与视频增强', desc: '多图 ZIP · 视频逐帧分屏', icon: VideoCamera },
  { path: '/history', label: '历史记录与导出', desc: '任务回看 · CSV 指标报表', icon: Clock },
  { path: '/models', label: '算法与模型中心', desc: '原理解析 · DL 插件接口', icon: Cpu },
]

onMounted(async () => {
  try {
    const { data } = await axios.get('/health', { timeout: 4000 })
    backendHealthy.value = data?.status === 'ok'
  } catch {
    backendHealthy.value = false
  }
})
</script>

<style scoped>
.app-shell {
  display: flex;
  min-height: 100vh;
  width: 100%;
}

.sidebar {
  width: 248px;
  flex-shrink: 0;
  background: linear-gradient(180deg, #071426 0%, #0b223d 62%, #0e2d4d 100%);
  color: #e2e8f0;
  display: flex;
  flex-direction: column;
  padding: 20px 14px;
  position: sticky;
  top: 0;
  height: 100vh;
}

.brand {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 6px 10px 20px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.16);
  margin-bottom: 16px;
}

.brand-logo {
  width: 40px;
  height: 40px;
  border-radius: 12px;
  background: linear-gradient(135deg, #06b6d4, #0284c7);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 20px;
  box-shadow: 0 4px 14px rgba(6, 182, 212, 0.35);
}

.brand-name {
  font-size: 17px;
  font-weight: 700;
  color: #ffffff;
  letter-spacing: 0.02em;
}

.brand-sub {
  font-size: 11px;
  color: #7dd3fc;
  margin-top: 2px;
}

.nav-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  flex: 1;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 11px 12px;
  border-radius: 10px;
  text-decoration: none;
  color: #cbd5e1;
  transition: all 0.18s ease;
}

.nav-item:hover {
  background: rgba(255, 255, 255, 0.07);
  color: #fff;
}

.nav-item.active {
  background: linear-gradient(90deg, rgba(6, 182, 212, 0.28), rgba(2, 132, 199, 0.14));
  color: #ffffff;
  border: 1px solid rgba(34, 211, 238, 0.42);
}

.nav-icon {
  font-size: 19px;
  color: #38bdf8;
}

.nav-title {
  font-size: 14px;
  font-weight: 600;
  line-height: 1.25;
}

.nav-desc {
  font-size: 11px;
  color: #94a3b8;
  margin-top: 2px;
}

.nav-item.active .nav-desc {
  color: #bae6fd;
}

.sidebar-footer {
  margin-top: auto;
  padding: 12px;
  border-radius: 10px;
  background: rgba(15, 23, 42, 0.48);
  border: 1px solid rgba(148, 163, 184, 0.14);
}

.status-pill {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  font-weight: 600;
  color: #e2e8f0;
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #f59e0b;
}

.dot.ok {
  background: #10b981;
  box-shadow: 0 0 8px #10b981;
}

.footer-note {
  margin-top: 6px;
  font-size: 11px;
  color: #94a3b8;
  line-height: 1.45;
}

.main-content {
  flex: 1;
  min-width: 0;
  padding: 22px 26px 36px;
  overflow-y: auto;
}

@media (max-width: 960px) {
  .app-shell {
    flex-direction: column;
  }
  .sidebar {
    width: 100%;
    height: auto;
    position: static;
  }
  .nav-list {
    flex-direction: row;
    flex-wrap: wrap;
  }
}
</style>
