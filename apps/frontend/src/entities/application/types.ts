export type ApplicationStatus =
  | 'seen'
  | 'preparing'
  | 'ready_to_apply'
  | 'applied'
  | 'interview'
  | 'offer'
  | 'accepted'
  | 'rejected'
  | 'withdrawn'
  | 'expired'

export type ApplicationDocumentType = 'tailored_resume' | 'cover_letter'

export type ApplicationArtifactType = 'roadmap' | ApplicationDocumentType | 'rejection_analysis'

export interface RejectionCausePayload {
  category: string
  label: string
  confidence: number
  evidence: string[]
}

/** Validated analysis payload persisted by the rejection_analysis workflow. */
export interface RejectionAnalysisPayload {
  summary: string
  primary_cause: RejectionCausePayload
  gaps: string[]
  preparation_hints: string[]
  prompt_version?: string
  schema_version?: string
}

export interface RejectionAnalysis {
  id: string
  application_id: string
  payload: RejectionAnalysisPayload
  cause_category: string
  summary: string
  rejection_note: string
  generated_at: string | null
  created_at: string | null
  updated_at: string | null
}

export interface RejectionInsightCause {
  category: string
  label: string
  count: number
}

export interface RejectionInsightItem {
  application_id: string
  job_id: string
  job_title: string
  company: string
  cause_category: string
  cause_label: string
  primary_cause_label: string
  confidence: number | null
  summary: string
  first_hint: string
  has_message: boolean
  generated_at: string | null
}

export interface RejectionInsights {
  rejected_total: number
  analyzed_total: number
  top_causes: RejectionInsightCause[]
  recent: RejectionInsightItem[]
}

export interface ApplicationFollowUp {
  id: string
  application_id: string
  scheduled_at: string | null
  note: string
  completed_at: string | null
  created_at: string | null
  updated_at: string | null
}

export interface ApplicationStatusEvent {
  id: string
  application_id: string
  status: ApplicationStatus
  changed_at: string | null
  created_at: string | null
  updated_at: string | null
}

export interface ApplicationNote {
  id: string
  application_id: string
  content: string
  created_at: string | null
  updated_at: string | null
}

export interface ApplicationDocument {
  id: string
  application_id: string
  document_type: ApplicationDocumentType
  version: number
  content: string
  created_at: string | null
  updated_at: string | null
}

export interface ApplicationDetail {
  id: string
  job_id: string
  status: ApplicationStatus
  applied_at: string | null
  rejection_note: string | null
  created_at: string | null
  updated_at: string | null
  status_timeline: ApplicationStatusEvent[]
  follow_ups: ApplicationFollowUp[]
  notes: ApplicationNote[]
  documents: ApplicationDocument[]
  rejection_analysis: RejectionAnalysis | null
}

export interface ApplicationStatusDistributionItem {
  status: ApplicationStatus
  count: number
}

export interface ApplicationStatusDistribution {
  items: ApplicationStatusDistributionItem[]
  total: number
}

export interface GenerateResponse {
  execution_id: string
  status: string
  artifact: ApplicationArtifactType
}

export interface DeleteResponse {
  status: string
}

export interface UpdateApplicationInput {
  status?: ApplicationStatus
  applied_at?: string | null
  timeline_at?: string | null
  rejection_note?: string | null
}

export interface CreateFollowUpInput {
  scheduled_at?: string | null
  note?: string
}

export interface UpdateFollowUpInput {
  scheduled_at?: string | null
  note?: string
  completed?: boolean
}

export interface CreateNoteInput {
  content: string
}
