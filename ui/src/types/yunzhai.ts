export type ModelStatus = 'uploading' | 'ready' | 'failed'
export type RepositoryKind = 'model' | 'database'

export interface ModelFacets {
  tasks: string[]
  architectures: string[]
  parameter_sizes: string[]
  quantizations: string[]
  formats: string[]
  libraries: string[]
  languages: string[]
  licenses: string[]
  tags: string[]
}

export interface ModelRecord {
  id: string
  name: string
  source_folder: string
  bucket: string
  prefix: string
  status: ModelStatus
  file_count: number
  size_bytes: number
  error: string | null
  tags?: string[]
  facets?: ModelFacets
  parameter_count?: number | null
  created_at: string
  updated_at: string
}

export interface DatabaseRecord {
  id: string
  name: string
  source_folder: string
  bucket: string
  prefix: string
  status: ModelStatus
  file_count: number
  size_bytes: number
  error: string | null
  created_at: string
  updated_at: string
}

export interface ModelsResponse {
  items: ModelRecord[]
  total: number
  total_bytes: number
}

export interface DatabasesResponse {
  items: DatabaseRecord[]
  total: number
  total_bytes: number
}

export interface ModelFile {
  relative_path: string
  object_key: string
  size_bytes: number
  content_type: string | null
  etag: string | null
  uploaded_at: string | null
}

export interface ModelDetails extends ModelRecord {
  files: ModelFile[]
}

export interface DatabaseDetails extends DatabaseRecord {
  files: ModelFile[]
}

export interface StorageFolder {
  name: string
  prefix: string
  resource_type: RepositoryKind | null
  model_id: string | null
  model_name: string | null
  database_id: string | null
  database_name: string | null
  file_count: number | null
  size_bytes: number | null
  updated_at: string | null
}

export interface StorageObject {
  name: string
  key: string
  size_bytes: number
  content_type: string | null
  etag: string | null
  last_modified: string | null
  storage_class: string | null
  resource_type: RepositoryKind | null
  model_id: string | null
  model_name: string | null
  database_id: string | null
  database_name: string | null
  relative_path: string | null
}

export interface StorageBrowseResponse {
  bucket: string
  prefix: string
  folders: StorageFolder[]
  files: StorageObject[]
  truncated: boolean
  page_size: number
  next_continuation_token: string | null
}

export interface DeleteModelResponse {
  id: string
  name: string
  deleted_objects: number
}

export interface DeleteDatabaseResponse {
  id: string
  name: string
  deleted_objects: number
}

export interface HealthResponse {
  status: 'ok' | 'degraded'
  mongo: {
    ok: boolean
  }
  s3: {
    ok: boolean
    bucket: string
    endpoint: string
  }
}

export interface RuntimeResponse {
  public_endpoint: string
}

export interface SettingsResponse {
  s3_endpoint_url: string
  s3_access_key: string
  s3_secret_key_configured: boolean
  s3_bucket: string
  s3_region: string
  mongo_uri: string
  mongo_db: string
  public_endpoint: string
  cors_origins: string[]
  restart_required: boolean
}

export interface UpdateSettingsRequest {
  s3_endpoint_url: string
  s3_access_key: string
  s3_secret_key: string | null
  s3_bucket: string
  s3_region: string
  mongo_uri: string
  mongo_db: string
  public_endpoint: string | null
  cors_origins: string[]
}

export interface RestartResponse {
  restarting: boolean
}

