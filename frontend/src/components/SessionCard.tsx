import { useState } from 'react'
import { useSetSessionStatus } from '../api/hooks'
import type { StudySessionItem } from '../api/types'
import { hhmm, subjectColor } from '../lib/time'
import { formatMinutes } from '../lib/topics'
import { TopicVideosPanel } from './TopicVideosPanel'

interface Props { session: StudySessionItem; onMove?: (direction: -1 | 1) => void; canMoveUp?: boolean; canMoveDown?: boolean; moving?: boolean }

export function SessionCard({ session, onMove, canMoveUp = false, canMoveDown = false, moving = false }: Props) {
  const set = useSetSessionStatus()
  const [showVideos, setShowVideos] = useState(false)
  const done = session.status === 'done'
  const skipped = session.status === 'skipped'

  return (
    <li className={done ? 'session done' : skipped ? 'session skipped' : 'session'}>
      <div className="session-time num-serif">
        <strong>{hhmm(session.start_time)}</strong>
        <span>{formatMinutes(session.minutes)}</span>
      </div>
      <div className="session-body" style={{ borderLeftColor: subjectColor(session.subject_id) }}>
        <input
          type="checkbox" className="session-check" checked={done} disabled={set.isPending}
          aria-label={`Mark "${session.topic_title}" as done`}
          onChange={(e) => set.mutate({ id: session.id, status: e.target.checked ? 'done' : 'planned' })}
        />
        <div className="grow">
          <div className="session-title">{session.topic_title}</div>
          <div className="session-meta">
            <span><span className="dot" style={{ background: subjectColor(session.subject_id), display: 'inline-block', width: '0.6rem', height: '0.6rem', marginRight: '0.35rem' }} />{session.subject_name}</span>
            <span>until {hhmm(session.end_time)}</span>
            <button type="button" className="link-btn" aria-expanded={showVideos} onClick={() => setShowVideos((v) => !v)}>
              {showVideos ? 'Hide videos' : 'Find videos'}
            </button>
          </div>
          {set.error && <div className="alert" role="alert">{set.error.message}</div>}
          {showVideos && <TopicVideosPanel topicId={session.topic_id} />}
        </div>
        {onMove && (
          <span className="move-btns">
            <button className="btn btn-ghost btn-sm" aria-label={`Study ${session.topic_title} earlier`} disabled={!canMoveUp || moving} onClick={() => onMove(-1)}>↑</button>
            <button className="btn btn-ghost btn-sm" aria-label={`Study ${session.topic_title} later`} disabled={!canMoveDown || moving} onClick={() => onMove(1)}>↓</button>
          </span>
        )}
        {skipped ? (
          <button className="btn btn-ghost btn-sm" disabled={set.isPending} onClick={() => set.mutate({ id: session.id, status: 'planned' })}>Undo skip</button>
        ) : !done ? (
          <button className="btn btn-ghost btn-sm" disabled={set.isPending} onClick={() => set.mutate({ id: session.id, status: 'skipped' })}>Skip</button>
        ) : null}
      </div>
    </li>
  )
}
