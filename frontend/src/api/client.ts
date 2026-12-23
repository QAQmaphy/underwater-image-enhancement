import axios from 'axios'
import type {
  AlgorithmInfo,
  CompareEnhanceResponse,
  DatasetCollection,
  DatasetImagesResponse,
  HistoryListResponse,
  SampleImageInfo,
  SampleVideoInfo,
  SingleEnhanceResponse,
  SystemStatus,
  TaskStatus,
} from '@/types/api'

const http = axios.create({
  baseURL: '/api/v1',
  timeout: 120000,
})

export async function fetchAlgorithms(onlyAvailable = false): Promise<AlgorithmInfo[]> {
  const { data } = await http.get<AlgorithmInfo[]>('/algorithms', {
    params: { only_available: onlyAvailable },
  })
  return data
}

export async function fetchSamples(): Promise<{
  images: SampleImageInfo[]
  video: SampleVideoInfo | null
}> {
  const { data } = await http.get('/samples')
  return data
}

export async function fetchDatasets(): Promise<DatasetCollection[]> {
  const { data } = await http.get<DatasetCollection[]>('/datasets')
  return data
}

export async function fetchDatasetImages(
  datasetId: string,
  params: { page?: number; page_size?: number; keyword?: string } = {}
): Promise<DatasetImagesResponse> {
  const { data } = await http.get<DatasetImagesResponse>(`/datasets/${datasetId}/images`, {
    params,
  })
  return data
}

export async function fetchSystemStatus(): Promise<SystemStatus> {
  const { data } = await http.get<SystemStatus>('/system/status')
  return data
}

export async function enhanceSingle(payload: {
  file?: File | null
  gtFile?: File | null
  sampleId?: string | null
  datasetId?: string | null
  datasetFilename?: string | null
  useSampleGt?: boolean
  algorithmCode: string
  params: Record<string, number>
  alpha: number
  saveHistory?: boolean
}): Promise<SingleEnhanceResponse> {
  const form = new FormData()
  form.append('algorithm_code', payload.algorithmCode)
  form.append('params', JSON.stringify(payload.params))
  form.append('alpha', String(payload.alpha))
  form.append('use_sample_gt', String(payload.useSampleGt ?? true))
  form.append('save_history', String(payload.saveHistory ?? true))
  if (payload.file) {
    form.append('file', payload.file)
  } else if (payload.datasetId && payload.datasetFilename) {
    form.append('dataset_id', payload.datasetId)
    form.append('dataset_filename', payload.datasetFilename)
  } else if (payload.sampleId) {
    form.append('sample_id', payload.sampleId)
  }
  if (payload.gtFile) {
    form.append('gt_file', payload.gtFile)
  }
  const { data } = await http.post<SingleEnhanceResponse>('/enhance/single', form)
  return data
}

export async function enhanceCompare(payload: {
  file?: File | null
  gtFile?: File | null
  sampleId?: string | null
  datasetId?: string | null
  datasetFilename?: string | null
  useSampleGt?: boolean
  algorithms: string[]
  alpha: number
}): Promise<CompareEnhanceResponse> {
  const form = new FormData()
  form.append('algorithms', JSON.stringify(payload.algorithms))
  form.append('alpha', String(payload.alpha))
  form.append('use_sample_gt', String(payload.useSampleGt ?? true))
  if (payload.file) {
    form.append('file', payload.file)
  } else if (payload.datasetId && payload.datasetFilename) {
    form.append('dataset_id', payload.datasetId)
    form.append('dataset_filename', payload.datasetFilename)
  } else if (payload.sampleId) {
    form.append('sample_id', payload.sampleId)
  }
  if (payload.gtFile) {
    form.append('gt_file', payload.gtFile)
  }
  const { data } = await http.post<CompareEnhanceResponse>('/enhance/compare', form)
  return data
}

export async function createBatchTask(payload: {
  files?: File[]
  datasetItems?: Array<{ dataset_id: string; filename: string }>
  algorithmCode: string
  params: Record<string, number>
  alpha: number
}): Promise<TaskStatus> {
  const form = new FormData()
  ;(payload.files || []).forEach((f) => form.append('files', f))
  if (payload.datasetItems && payload.datasetItems.length > 0) {
    form.append('dataset_items', JSON.stringify(payload.datasetItems))
  }
  form.append('algorithm_code', payload.algorithmCode)
  form.append('params', JSON.stringify(payload.params))
  form.append('alpha', String(payload.alpha))
  const { data } = await http.post<TaskStatus>('/batch/create', form)
  return data
}

export async function createVideoTask(payload: {
  file?: File | null
  useSampleVideo?: boolean
  algorithmCode: string
  params: Record<string, number>
  alpha: number
  videoMode: 'split' | 'enhanced'
}): Promise<TaskStatus> {
  const form = new FormData()
  form.append('algorithm_code', payload.algorithmCode)
  form.append('params', JSON.stringify(payload.params))
  form.append('alpha', String(payload.alpha))
  form.append('video_mode', payload.videoMode)
  form.append('use_sample_video', String(Boolean(payload.useSampleVideo)))
  if (payload.file) {
    form.append('file', payload.file)
  }
  const { data } = await http.post<TaskStatus>('/video/create', form)
  return data
}

export async function fetchTaskStatus(taskId: string): Promise<TaskStatus> {
  const { data } = await http.get<TaskStatus>(`/tasks/${taskId}`)
  return data
}

export async function cancelTask(taskId: string): Promise<void> {
  await http.post(`/tasks/${taskId}/cancel`)
}

export async function fetchHistory(params: {
  page?: number
  page_size?: number
  task_type?: string
  algorithm_code?: string
  keyword?: string
}): Promise<HistoryListResponse> {
  const { data } = await http.get<HistoryListResponse>('/history', { params })
  return data
}

export async function fetchHistoryDetail(taskId: string): Promise<TaskStatus> {
  const { data } = await http.get<TaskStatus>(`/history/${taskId}`)
  return data
}

export async function deleteHistoryTask(taskId: string): Promise<void> {
  await http.delete(`/history/${taskId}`)
}

export function getHistoryExportUrl(): string {
  return '/api/v1/history/export'
}
