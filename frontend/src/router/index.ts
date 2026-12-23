import { createRouter, createWebHistory } from 'vue-router'
import WorkbenchView from '@/views/WorkbenchView.vue'
import CompareLabView from '@/views/CompareLabView.vue'
import BatchVideoView from '@/views/BatchVideoView.vue'
import HistoryView from '@/views/HistoryView.vue'
import ModelsHubView from '@/views/ModelsHubView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'workbench', component: WorkbenchView, meta: { title: '单图增强工作台' } },
    { path: '/compare', name: 'compare', component: CompareLabView, meta: { title: '多算法对比实验室' } },
    { path: '/batch-video', name: 'batch-video', component: BatchVideoView, meta: { title: '批量与视频增强' } },
    { path: '/history', name: 'history', component: HistoryView, meta: { title: '历史记录与导出' } },
    { path: '/models', name: 'models', component: ModelsHubView, meta: { title: '算法原理与模型扩展' } },
  ],
})

export default router
