// The shapes the backend returns. Kept by hand for now; they mirror the Pydantic schemas.

export interface User {
  id: number
  email: string
  name: string
  current_streak: number
  longest_streak: number
  created_at: string
}

export interface TokenResponse {
  access_token: string
  token_type: string
}

// day: 0 = Monday ... 6 = Sunday. start/end are "HH:MM" (the API may answer "HH:MM:SS").
export interface TimeBlock {
  day: number
  start: string
  end: string
}

export interface Availability {
  availability: TimeBlock[]
  college_hours: TimeBlock[]
}

export interface Subject {
  id: number
  name: string
  code: string | null
  credits: number
  exam_date: string | null
  created_at: string
}

export interface SubjectInput {
  name: string
  code?: string | null
  credits: number
  exam_date?: string | null
}

/** PATCH: only the fields that changed. */
export type SubjectPatch = Partial<SubjectInput>

export interface Topic {
  id: number
  unit_id: number
  title: string
  description: string | null
  estimated_minutes: number
  difficulty: number // 1 easy, 2 medium, 3 hard
  pyq_score: number
  order: number
}

export interface Unit {
  id: number
  subject_id: number
  number: number
  title: string
  order: number
  topics: Topic[]
}

export interface TopicInput {
  title: string
  estimated_minutes?: number
  difficulty?: number
}

export interface TopicPatch {
  title?: string
  estimated_minutes?: number
  difficulty?: number
  pyq_score?: number
}

export interface UnitInput {
  title: string
  topics?: TopicInput[]
}

// ---- schedule ---------------------------------------------------------------------------------

export type Mode = 'normal' | 'crash'
export type SessionStatus = 'planned' | 'done' | 'missed' | 'skipped'

export interface PlanSettings {
  mode: Mode
  study_until?: string | null // Normal mode: finish by this date
  coverage_percent?: number // Crash mode: share of past marks to cover
  time_budget_minutes?: number | null
  // Crash mode, "I only have this long": hours start now, days use today + the next days' free hours
  crash_limit_unit?: 'hours' | 'days' | null
  crash_limit_amount?: number | null
}

export interface PlanWarning {
  code: string
  message: string
  subject_id: number | null
  minutes_short: number
}

export interface PlanSummary {
  mode: Mode
  plan_version: number
  sessions_created: number
  days_needed: number
  warnings: PlanWarning[]
  finish_dates: Record<string, string | null> // subject id -> date (null = doesn't fit)
  unscheduled_topics: { id: number; title: string; subject_id: number }[]
}

export interface StudySessionItem {
  id: number
  date: string
  start_time: string
  end_time: string
  minutes: number
  mode: Mode
  status: SessionStatus
  completed_at: string | null
  subject_id: number
  subject_name: string
  topic_id: number
  topic_title: string
}

export interface TodayData {
  date: string
  sessions: StudySessionItem[]
  done_today: number
  total_today: number
  current_streak: number
  longest_streak: number
}

export interface CrashTopic {
  topic_id: number
  title: string
  subject_id: number
  subject_name: string
  minutes: number
  share: number
  cumulative_share: number
  selected: boolean
}

export interface CrashPreview {
  topics: CrashTopic[]
  subjects_without_data: number[]
  selected_minutes: number
  available_minutes: number | null // study time the chosen window offers (time-limit mode only)
}

// ---- AI syllabus import ------------------------------------------------------------------------

export interface ExtractedTopic {
  title: string
  estimated_minutes: number
  difficulty: number
}

export interface ExtractedUnit {
  title: string
  topics: ExtractedTopic[]
}

export interface SyllabusPreview {
  units: ExtractedUnit[]
}

// ---- past papers --------------------------------------------------------------------------------

export interface PyqPreviewQuestion {
  question: string
  marks: number
  topic_id: number // 0 = no topic matched
  topic_title: string | null
  unit_title: string | null
}

export interface PyqPreview {
  questions: PyqPreviewQuestion[]
  unmatched: number
}

export interface PyqImportQuestion {
  question: string
  marks: number | null
  topic_id: number
}

export interface PyqDocument {
  id: number
  filename: string
  year: number | null
  questions: number
  created_at: string
}

// ---- videos --------------------------------------------------------------------------------------

export interface VideoItem {
  video_id: string
  title: string
  channel: string
  thumbnail: string
  url: string
}

export interface TopicVideos {
  videos: VideoItem[]
  search_url: string
  configured: boolean
  message: string | null
}

export interface CrashLimit {
  unit: 'hours' | 'days'
  amount: number
}

export interface AiUsage {
  enabled: boolean
  used: number
  limit: number
  remaining: number
  app_full: boolean
}
