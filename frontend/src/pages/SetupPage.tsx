import { useState } from 'react'
import { useNavigate } from 'react-router'
import { useAvailability, useSaveAvailability, useSubjects } from '../api/hooks'
import type { Availability, TimeBlock } from '../api/types'
import { SubjectsStep } from '../components/SubjectsStep'
import { TimeBlockEditor } from '../components/TimeBlockEditor'
import { normalizeBlocks } from '../lib/time'

const STEPS = ['Study hours', 'College hours', 'Subjects']

export function SetupPage() {
  const availability = useAvailability()
  if (availability.isPending) return <p className="muted">Loading…</p>
  if (availability.error) return <div className="alert">{availability.error.message}</div>
  return <Wizard initial={availability.data} />
}

function Wizard({ initial }: { initial: Availability }) {
  const navigate = useNavigate()
  const save = useSaveAvailability()
  const subjects = useSubjects()
  const [step, setStep] = useState(0)
  const [study, setStudy] = useState<TimeBlock[]>(() => normalizeBlocks(initial.availability))
  const [college, setCollege] = useState<TimeBlock[]>(() => normalizeBlocks(initial.college_hours))
  const [error, setError] = useState<string | null>(null)

  // Both lists are saved together, because the API stores them in one call.
  async function saveAndGo(nextStep: number) {
    setError(null)
    if (step === 0 && study.length === 0) return setError('Add at least one study window so we have time to plan with.')
    try {
      await save.mutateAsync({ availability: study, college_hours: college })
      setStep(nextStep)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not save')
    }
  }

  return (
    <div className="stack page-narrow">
      <header>
        <span className="eyebrow">Step {step + 1} of {STEPS.length}</span>
        <h1>Set up your planner</h1>
      </header>
      <ol className="stepper">
        {STEPS.map((label, i) => (
          <li key={label} className={i === step ? 'step current' : i < step ? 'step done' : 'step'}>
            <span className="step-num num-serif">{i < step ? '✓' : i + 1}</span> <span className="step-label">{label}</span>
          </li>
        ))}
      </ol>

      <div className="card stack">
        {step === 0 && (
          <>
            <div>
              <h2>When can you study?</h2>
              <p className="muted">Add the times you're free for studying, outside lectures. We'll only ever schedule inside these windows.</p>
            </div>
            <TimeBlockEditor blocks={study} onChange={setStudy} defaultStart="18:00" defaultEnd="22:00" addLabel="Add study window" />
          </>
        )}
        {step === 1 && (
          <>
            <div>
              <h2>When are your lectures?</h2>
              <p className="muted">We'll keep these times free, even if they fall inside a study window. Skip this if your study windows already avoid lectures.</p>
            </div>
            <TimeBlockEditor blocks={college} onChange={setCollege} defaultStart="09:00" defaultEnd="16:00" addLabel="Add college hours" />
          </>
        )}
        {step === 2 && (
          <>
            <div>
              <h2>What are you studying?</h2>
              <p className="muted">Add each subject with its credits.</p>
            </div>
            <SubjectsStep />
          </>
        )}

        {error && <div className="alert" role="alert">{error}</div>}

        <div className="row between">
          <button className="btn btn-ghost" disabled={step === 0} onClick={() => setStep(step - 1)}>Back</button>
          {step < 2 ? (
            <button className="btn btn-primary" disabled={save.isPending} onClick={() => saveAndGo(step + 1)}>
              {save.isPending ? 'Saving…' : 'Next'}
            </button>
          ) : (
            <button className="btn btn-primary" disabled={!subjects.data?.length} onClick={() => navigate('/')}>
              Finish
            </button>
          )}
        </div>
      </div>
    </div>
  )
}
