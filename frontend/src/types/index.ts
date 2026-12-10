export type OrgRole = 'ADMIN' | 'ANALYST' | 'REVIEWER' | 'VIEWER'

export interface OrganizationSummary {
  id: string
  name: string
  slug: string
  role: OrgRole
  is_default: boolean
  created_at: string
}

export interface UserProfile {
  id: string
  email: string
  full_name: string
  job_title: string
  created_at: string
  organizations: OrganizationSummary[]
}

export interface UploadedFileItem {
  id: string
  original_filename: string
  file_type: 'CSV' | 'XLSX' | 'XLS' | 'PDF' | 'DOCX' | 'TXT' | 'TEXT'
  mime_type: string
  file_size_bytes: number
  sha256_hash: string
  raw_text_preview: string
  status: string
  error_message: string
  created_at: string
  latest_job_id?: string | null
  latest_job_status?: string | null
}

export interface ProcessingJobItem {
  id: string
  uploaded_file: string
  uploaded_file_name: string
  job_type: string
  status: 'QUEUED' | 'RUNNING' | 'COMPLETED' | 'PARTIAL' | 'FAILED'
  progress_pct: number
  records_extracted: number
  entities_created: number
  relationships_created: number
  duplicates_found: number
  retry_count: number
  error_summary: string
  started_at: string | null
  completed_at: string | null
  created_at: string
}

export interface ProcessingLogItem {
  id: string
  level: 'INFO' | 'WARNING' | 'ERROR'
  stage: string
  message: string
  details_json: Record<string, unknown>
  created_at: string
}

export interface LeadInterestItem {
  id: string
  product_or_service: string
  interest_level: string
  source_snippet: string
  confidence_score: number
}

export interface LeadItem {
  id: string
  full_name: string
  email: string
  phone: string
  normalized_phone: string
  job_title: string
  company: string | null
  company_name: string
  location: string
  normalized_location: string
  industry: string
  marketing_source_name: string
  campaign_name: string
  source_file_id: string | null
  source_file_name: string
  lead_status: 'NEW' | 'CONTACTED' | 'QUALIFIED' | 'UNQUALIFIED' | 'CONVERTED' | 'DUPLICATE'
  conversion_stage: string
  interaction_date: string | null
  requirements_summary: string
  source_snippet: string
  extraction_method: string
  confidence_score: number
  needs_review: boolean
  is_duplicate: boolean
  field_confidence_json: Record<string, number>
  graph_sync_status: string
  interests: LeadInterestItem[]
  created_at: string
}

export interface CompanyItem {
  id: string
  name: string
  normalized_name: string
  industry: string
  location: string
  country: string
  website: string
  lead_count: number
  graph_sync_status: string
  created_at: string
}

export interface DuplicateCandidateItem {
  id: string
  lead_a: LeadItem
  lead_b: LeadItem
  match_reason: string
  similarity_score: number
  status: 'PENDING' | 'MERGED' | 'DISMISSED'
  created_at: string
}

export interface GraphNode {
  id: string
  label: string
  entity_type: string
  properties: Record<string, unknown>
  pg_id?: string
  source_files?: string[]
}

export interface GraphEdge {
  id: string
  source: string
  target: string
  label: string
  confidence: number
  snippet: string
  extraction_method: string
}

export interface GraphPayload {
  nodes: GraphNode[]
  edges: GraphEdge[]
  stats: {
    node_count: number
    edge_count: number
    by_label: Record<string, number>
    by_relationship: Record<string, number>
    backend: 'neo4j' | 'postgres_fallback'
  }
}
