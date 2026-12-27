import { useTopicVideos } from '../api/hooks'

export function TopicVideosPanel({ topicId }: { topicId: number }) {
  const q = useTopicVideos(topicId, true)

  if (q.isPending) return <p className="muted">Looking for videos…</p>
  if (q.error) return <div className="alert" role="alert">{q.error.message}</div>

  const v = q.data
  return (
    <div className="stack-sm videos">
      {v.videos.length > 0 && (
        <ul className="plain-list">
          {v.videos.map((video) => (
            <li key={video.video_id}>
              <a className="video" href={video.url} target="_blank" rel="noreferrer">
                {video.thumbnail && <img src={video.thumbnail} alt="" width={120} height={68} loading="lazy" />}
                <span>
                  <strong>{video.title}</strong>
                  <span className="muted block">{video.channel}</span>
                </span>
              </a>
            </li>
          ))}
        </ul>
      )}
      {v.message && <p className="muted">{v.message}</p>}
      <a className="btn btn-sm" href={v.search_url} target="_blank" rel="noreferrer">Search YouTube for this topic ↗</a>
    </div>
  )
}
