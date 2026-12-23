export interface ParamSpec {
  name: string
  label: string
  type: 'float' | 'int'
  min: number
  max: number
  step: number
  default: number
  description: string
}

export interface AlgorithmInfo {
  code: string
  name: string
  english_name: string
  category: 'traditional' | 'deep_learning'
  subcategory: string
  description: string
  principle: string
  available: boolean
  status_note: string
  recommended_for_video: boolean
  params: ParamSpec[]
}

export interface HistogramData {
  bins: number[]
  r: number[]
  g: number[]
  b: number[]
  mean_r: number
  mean_g: number
  mean_b: number
}

export interface QualityMetrics {
  uiqm_before: number
  uiqm_after: number
  uiqm_delta: number
  uiqm_detail_before: Record<string, number>
  uiqm_detail_after: Record<string, number>
  uciqe_before: number
  uciqe_after: number
  uciqe_delta: number
  psnr: number | null
  ssim: number | null
  histogram_before: HistogramData
  histogram_after: HistogramData
}

export interface EnhanceItem {
  id: number
  original_filename: string
  algorithm_code: string
  algorithm_name: string
  params: Record<string, number>
  input_url: string
  output_url: string
  gt_url: string | null
  width: number
  height: number
  infer_ms: number
  metrics: QualityMetrics
}

export interface SingleEnhanceResponse {
  task_id: string
  item: EnhanceItem
}

export interface CompareEnhanceResponse {
  task_id: string
  source_name: string
  input_url: string
  gt_url: string | null
  elapsed_ms: number
  items: EnhanceItem[]
}

export interface TaskStatus {
  task_id: string
  task_type: 'single' | 'compare' | 'batch' | 'video'
  algorithm_code: string
  algorithm_name: string
  params: Record<string, any>
  alpha: number
  video_mode: string | null
  status: 'pending' | 'running' | 'completed' | 'failed' | 'cancelled'
  progress: number
  total_count: number
  completed_count: number
  elapsed_ms: number
  fps: number | null
  source_name: string
  input_media_url: string | null
  output_media_url: string | null
  download_url: string | null
  error_msg: string | null
  created_at: string
  updated_at: string
  items: EnhanceItem[]
}

export interface HistoryListItem {
  task_id: string
  task_type: string
  algorithm_code: string
  algorithm_name: string
  status: string
  total_count: number
  completed_count: number
  elapsed_ms: number
  source_name: string
  preview_input_url: string | null
  preview_output_url: string | null
  avg_uiqm_before: number | null
  avg_uiqm_after: number | null
  avg_uciqe_before: number | null
  avg_uciqe_after: number | null
  created_at: string
}

export interface HistoryListResponse {
  total: number
  page: number
  page_size: number
  items: HistoryListItem[]
}

export interface SampleImageInfo {
  id: string
  name: string
  scene_type: string
  description: string
  image_url: string
  gt_url: string | null
  width: number
  height: number
}

export interface SampleVideoInfo {
  id: string
  name: string
  description: string
  video_url: string
  duration_sec: number
}

export interface DatasetCollection {
  id: string
  name: string
  tag: string
  description: string
  count: number
  has_gt: boolean
}

export interface DatasetImageItem {
  dataset_id: string
  dataset_name: string
  filename: string
  has_gt: boolean
  thumb_url: string
  image_url: string
  gt_url: string | null
}

export interface DatasetImagesResponse {
  dataset_id: string
  dataset_name: string
  total: number
  page: number
  page_size: number
  items: DatasetImageItem[]
}

export interface SystemStatus {
  app_name: string
  app_version: string
  python_version: string
  opencv_version: string
  ffmpeg_available: boolean
  gpu_available: boolean
  gpu_name: string | null
  lan_ip?: string
  traditional_algorithm_count: number
  dl_plugin_count: number
  total_tasks: number
  total_enhanced_images: number
  algorithm_usage: Array<{
    algorithm_code: string
    algorithm_name: string
    count: number
    avg_ms: number
    avg_uiqm_gain: number
    avg_uciqe_gain: number
  }>
}
