import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from './client'
import type {
  AiUsage, Availability, CrashLimit, CrashPreview, PlanSettings, PlanSummary, SessionStatus, StudySessionItem, Subject, SubjectInput,
  PyqDocument, PyqImportQuestion, PyqPreview, SubjectPatch, SyllabusPreview, TopicVideos, TodayData, Topic, TopicInput, TopicPatch, Unit, UnitInput, ExtractedUnit,
} from './types'

export const useAvailability = () =>
  useQuery({ queryKey: ['availability'], queryFn: () => api.get<Availability>('/me/availability') })

export function useSaveAvailability() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (value: Availability) => api.put<Availability>('/me/availability', value),
    onSuccess: (saved) => qc.setQueryData(['availability'], saved), // update the cache with what the server stored
  })
}

export const useSubjects = () => useQuery({ queryKey: ['subjects'], queryFn: () => api.get<Subject[]>('/subjects') })

export function useCreateSubject() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (input: SubjectInput) => api.post<Subject>('/subjects', input),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['subjects'] }), // refetch the list
  })
}

export function useUpdateSubject(id: number) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (patch: SubjectPatch) => api.patch<Subject>(`/subjects/${id}`, patch),
    onSuccess: (saved) => {
      qc.setQueryData(['subject', id], saved)
      return qc.invalidateQueries({ queryKey: ['subjects'] })
    },
  })
}

export function useDeleteSubject() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => api.delete(`/subjects/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['subjects'] }),
  })
}

// ---- units & topics --------------------------------------------------------------------------

export const useSubject = (id: number) =>
  useQuery({ queryKey: ['subject', id], queryFn: () => api.get<Subject>(`/subjects/${id}`), enabled: id > 0, retry: false })

export const useUnits = (subjectId: number) =>
  useQuery({ queryKey: ['units', subjectId], queryFn: () => api.get<Unit[]>(`/subjects/${subjectId}/units`), enabled: subjectId > 0 })

/** A mutation that refreshes this subject's unit list when it succeeds. */
function useUnitsMutation<TVars, TData>(subjectId: number, fn: (vars: TVars) => Promise<TData>) {
  const qc = useQueryClient()
  return useMutation({ mutationFn: fn, onSuccess: () => qc.invalidateQueries({ queryKey: ['units', subjectId] }) })
}

export const useCreateUnit = (sid: number) =>
  useUnitsMutation(sid, (v: UnitInput) => api.post<Unit>(`/subjects/${sid}/units`, v))

export const useRenameUnit = (sid: number) =>
  useUnitsMutation(sid, ({ id, title }: { id: number; title: string }) => api.patch<Unit>(`/units/${id}`, { title }))

export const useDeleteUnit = (sid: number) => useUnitsMutation(sid, (id: number) => api.delete(`/units/${id}`))

export const useCreateTopic = (sid: number) =>
  useUnitsMutation(sid, ({ unitId, ...body }: { unitId: number } & TopicInput) => api.post<Topic>(`/units/${unitId}/topics`, body))

export const useUpdateTopic = (sid: number) =>
  useUnitsMutation(sid, ({ id, ...patch }: { id: number } & TopicPatch) => api.patch<Topic>(`/topics/${id}`, patch))

/** `ids` = every topic of the unit in the new order. */
export const useReorderTopics = (sid: number) =>
  useUnitsMutation(sid, ({ unitId, ids }: { unitId: number; ids: number[] }) => api.put<Topic[]>(`/units/${unitId}/topics/order`, { ids }))

/** `ids` = every unit of the subject in the new order (the server renumbers them). */
export const useReorderUnits = (sid: number) =>
  useUnitsMutation(sid, (ids: number[]) => api.put<Unit[]>(`/subjects/${sid}/units/order`, { ids }))

export const useDeleteTopic = (sid: number) => useUnitsMutation(sid, (id: number) => api.delete(`/topics/${id}`))

// ---- schedule --------------------------------------------------------------------------------

export const useToday = () => useQuery({ queryKey: ['today'], queryFn: () => api.get<TodayData>('/schedule/today') })

/** Sessions in a date range (used to notice missed ones). */
export const useSessionsBetween = (from: string, to: string) =>
  useQuery({ queryKey: ['schedule', from, to], queryFn: () => api.get<StudySessionItem[]>(`/schedule?from=${from}&to=${to}`) })

export const useCrashPreview = (coverage: number, limit: CrashLimit | null, enabled: boolean) =>
  useQuery({
    queryKey: ['crash-preview', coverage, limit?.unit ?? null, limit?.amount ?? null],
    queryFn: () =>
      api.get<CrashPreview>(
        limit
          ? `/schedule/crash-preview?limit_unit=${limit.unit}&limit_amount=${limit.amount}`
          : `/schedule/crash-preview?coverage_percent=${coverage}`,
      ),
    enabled,
    placeholderData: keepPreviousData, // keep showing the old numbers while the new ones load (no flicker)
  })

/** After any plan or session change, everything that shows plan data is stale. */
function useRefreshPlanData() {
  const qc = useQueryClient()
  return () =>
    Promise.all(['today', 'schedule', 'crash-preview', 'me'].map((key) => qc.invalidateQueries({ queryKey: [key] })))
}

export function useGeneratePlan() {
  const refresh = useRefreshPlanData()
  return useMutation({ mutationFn: (s: PlanSettings) => api.post<PlanSummary>('/schedule/generate', s), onSuccess: refresh })
}

export function useRebalance() {
  const refresh = useRefreshPlanData()
  return useMutation({ mutationFn: () => api.post<PlanSummary>('/schedule/rebalance'), onSuccess: refresh })
}

export function useSetSessionStatus() {
  const refresh = useRefreshPlanData()
  return useMutation({
    mutationFn: ({ id, status }: { id: number; status: SessionStatus }) =>
      api.patch<StudySessionItem>(`/sessions/${id}`, { status }),
    onSuccess: refresh, // also refreshes 'me', so the streak in the header updates
  })
}

/** `ids` = every planned session of today in the new order; the server re-times them to match. */
export function useReorderToday() {
  const refresh = useRefreshPlanData()
  return useMutation({
    mutationFn: (ids: number[]) => api.put<TodayData>('/schedule/today/order', { ids }),
    onSuccess: refresh,
  })
}

// ---- AI syllabus import ---------------------------------------------------------------------

export const useExtractText = (subjectId: number) =>
  useMutation({
    mutationFn: (file: File) => {
      const form = new FormData()
      form.append('file', file)
      return api.upload<{ text: string; chars: number }>(`/subjects/${subjectId}/syllabus/extract-text`, form)
    },
  })

export const useAiUsage = () => useQuery({ queryKey: ['ai-usage'], queryFn: () => api.get<AiUsage>('/ai/usage') })

/** Every AI call (even a failed one) can use up today's allowance, so refetch the counter afterwards. */
function useAiMutation<TVars, TData>(fn: (vars: TVars) => Promise<TData>) {
  const qc = useQueryClient()
  return useMutation({ mutationFn: fn, onSettled: () => qc.invalidateQueries({ queryKey: ['ai-usage'] }) })
}

export const usePreviewSyllabus = (subjectId: number) =>
  useAiMutation((text: string) => api.post<SyllabusPreview>(`/subjects/${subjectId}/syllabus/preview`, { text }))

export const useImportSyllabus = (subjectId: number) =>
  useUnitsMutation(subjectId, (units: ExtractedUnit[]) => api.post<Unit[]>(`/subjects/${subjectId}/syllabus/import`, { units }))

// ---- past papers ----------------------------------------------------------------------------

export const usePyqPapers = (subjectId: number) =>
  useQuery({ queryKey: ['pyq', subjectId], queryFn: () => api.get<PyqDocument[]>(`/subjects/${subjectId}/pyq`), enabled: subjectId > 0 })

export const usePreviewPyq = (subjectId: number) =>
  useAiMutation((text: string) => api.post<PyqPreview>(`/subjects/${subjectId}/pyq/preview`, { text }))

/** Papers change every topic's weight, so topics and the Crash preview must refresh too. */
function usePyqMutation<TVars, TData>(subjectId: number, fn: (vars: TVars) => Promise<TData>) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: () =>
      Promise.all(
        [['pyq', subjectId], ['units', subjectId], ['crash-preview']].map((queryKey) => qc.invalidateQueries({ queryKey })),
      ),
  })
}

export const useImportPyq = (subjectId: number) =>
  usePyqMutation(subjectId, (v: { filename: string; year: number | null; questions: PyqImportQuestion[] }) =>
    api.post<PyqDocument>(`/subjects/${subjectId}/pyq/import`, v),
  )

export const useDeletePyq = (subjectId: number) =>
  usePyqMutation(subjectId, (documentId: number) => api.delete(`/subjects/${subjectId}/pyq/${documentId}`))

// ---- videos -----------------------------------------------------------------------------------

/** Only fetched once the student opens the panel (YouTube's free quota is small), then kept for a while. */
export const useTopicVideos = (topicId: number, enabled: boolean) =>
  useQuery({
    queryKey: ['videos', topicId],
    queryFn: () => api.get<TopicVideos>(`/topics/${topicId}/videos`),
    enabled,
    staleTime: 10 * 60 * 1000,
  })
