<template>
  <div class="app-frame tactical-grid-bg" :class="{ 'workbench-frame': route.path === '/' }">
    <!-- 顶部 52px 战术主指令栏 -->
    <header class="topbar">
      <RouterLink to="/" class="brand-link">
        <svg class="brand-svg" viewBox="0 0 64 64" fill="none" aria-hidden="true">
          <defs>
            <clipPath id="aq-logo-circle">
              <circle cx="32" cy="32" r="25.5" />
            </clipPath>
            <clipPath id="aq-logo-left">
              <polygon points="0,0 42,0 24.8,64 0,64" />
            </clipPath>
            <mask id="aq-logo-mask">
              <rect x="0" y="0" width="64" height="64" fill="white" />
              <g clip-path="url(#aq-logo-left)">
                <path d="M4 20.8 C12 17.6, 20 23.6, 29 20.6 C34 18.9, 38 19.6, 42 20.4" stroke="black" stroke-width="3.2" fill="none" />
                <path d="M3 31.6 C11 28.0, 20 34.8, 28.5 31.4 C33 29.6, 36.5 30.6, 40 31.4" stroke="black" stroke-width="3.6" fill="none" />
                <path d="M4 43.2 C12 39.4, 21 46.2, 30 42.8 C34 41.2, 37 42.0, 40 42.8" stroke="black" stroke-width="4.0" fill="none" />
              </g>
              <line x1="42" y1="0" x2="24.8" y2="64" stroke="black" stroke-width="3.1" />
            </mask>
          </defs>
          <g clip-path="url(#aq-logo-circle)" mask="url(#aq-logo-mask)">
            <polygon points="0,0 42,0 24.8,64 0,64" fill="var(--text-main)" />
            <polygon points="42,0 64,0 64,64 24.8,64" fill="var(--accent-sonar)" />
          </g>
        </svg>
        <div class="brand-wordmark">
          <span class="brand-main">AQUAVISION</span>
          <span class="brand-ver mono-num">// OPTICS STUDIO</span>
        </div>
      </RouterLink>

      <nav class="top-nav">
        <RouterLink
          v-for="item in navItems"
          :key="item.path"
          :to="item.path"
          class="top-tab"
          :class="{ active: route.path === item.path }"
        >
          <span class="tab-idx mono-num">{{ item.idx }}</span>
          <el-icon class="tab-icon"><component :is="item.icon" /></el-icon>
          <span class="tab-label">{{ item.label }}</span>
        </RouterLink>
      </nav>

      <div class="topbar-right">
        <button
          type="button"
          class="theme-toggle"
          :title="theme === 'light' ? '切换至暗房模式' : '切换至亮色实验室模式'"
          @click="toggleTheme"
        >
          <el-icon><component :is="theme === 'light' ? Moon : Sunny" /></el-icon>
          <span>{{ theme === 'light' ? '暗房' : '亮色' }}</span>
        </button>
      </div>
    </header>

    <main class="app-viewport" :class="{ 'workbench-viewport': route.path === '/' }">
      <RouterView />
    </main>
  </div>
</template>

<script setup lang="ts">
import { useRoute } from 'vue-router'
import {
  Clock,
  DataAnalysis,
  Moon,
  Picture,
  Sunny,
  VideoCamera,
} from '@element-plus/icons-vue'
import { useTheme } from '@/composables/useTheme'

const route = useRoute()
const { theme, toggleTheme } = useTheme()

const navItems = [
  { path: '/', idx: '01', label: '增强工作台', icon: Picture },
  { path: '/compare', idx: '02', label: '算法对比实验室', icon: DataAnalysis },
  { path: '/batch-video', idx: '03', label: '批处理与视频', icon: VideoCamera },
  { path: '/history', idx: '04', label: '实验档案', icon: Clock },
]
</script>

<style scoped>
.app-frame {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  width: 100%;
}

.app-frame.workbench-frame {
  height: 100vh;
  overflow: hidden;
}

.topbar {
  height: 52px;
  flex-shrink: 0;
  background: var(--bg-topbar);
  backdrop-filter: blur(14px);
  border-bottom: 1px solid var(--border-hairline);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 14px;
  gap: 10px;
  position: sticky;
  top: 0;
  z-index: 40;
}

.brand-link {
  display: flex;
  align-items: center;
  gap: 10px;
  text-decoration: none;
  flex-shrink: 0;
}

.brand-svg {
  width: 28px;
  height: 28px;
}

.brand-wordmark {
  display: flex;
  align-items: baseline;
  gap: 8px;
}

.brand-main {
  font-size: 15px;
  font-weight: 800;
  letter-spacing: 0.1em;
  color: var(--text-main);
}

.brand-ver {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: var(--accent-sonar);
}

.top-nav {
  display: flex;
  align-items: center;
  height: 100%;
  gap: 2px;
  overflow-x: auto;
  scrollbar-width: none;
}

.top-nav::-webkit-scrollbar {
  display: none;
}

.top-tab {
  position: relative;
  height: 100%;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 0 11px;
  text-decoration: none;
  color: var(--text-secondary);
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
  transition: color 0.15s ease, background 0.15s ease;
}

.top-tab:hover {
  color: var(--text-main);
  background: var(--bg-elevated);
}

.top-tab.active {
  color: var(--text-main);
  font-weight: 700;
  background: var(--accent-sonar-dim);
}

.top-tab.active::after {
  content: '';
  position: absolute;
  left: 10px;
  right: 10px;
  bottom: 0;
  height: 2.5px;
  background: var(--accent-sonar);
}

.tab-idx {
  font-size: 10px;
  color: var(--text-dim);
  font-weight: 700;
  padding: 1px 4px;
}

.top-tab.active .tab-idx {
  background: var(--accent-signal);
  color: var(--accent-signal-ink);
}

.tab-icon {
  font-size: 15px;
}

.top-tab.active .tab-icon {
  color: var(--accent-sonar);
}

.topbar-right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.theme-toggle {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  background: var(--bg-elevated);
  border: 1px solid var(--border-strong);
  color: var(--text-secondary);
  padding: 5px 10px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  clip-path: polygon(0 0, calc(100% - 6px) 0, 100% 6px, 100% 100%, 6px 100%, 0 calc(100% - 6px));
  transition: all 0.15s ease;
}

.theme-toggle:hover {
  border-color: var(--accent-sonar);
  color: var(--text-main);
}

.app-viewport {
  flex: 1;
  min-width: 0;
  padding: 18px 22px 28px;
}

.app-viewport.workbench-viewport {
  padding: 10px 14px 12px;
  height: calc(100vh - 52px);
  min-height: 0;
  overflow: hidden;
}

@media (max-width: 1180px) {
  .brand-ver {
    display: none;
  }
  .top-tab {
    padding: 0 9px;
    font-size: 12px;
  }
}

@media (max-width: 1120px) {
  .app-frame.workbench-frame {
    height: auto;
    overflow: visible;
  }
  .app-viewport.workbench-viewport {
    height: auto;
    overflow: visible;
  }
}
</style>
