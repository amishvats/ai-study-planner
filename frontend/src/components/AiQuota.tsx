import { useAiUsage } from '../api/hooks'

/** "7 of 10 AI requests left today". Renders nothing until loaded or when AI isn't set up. */
export function AiQuota() {
  const { data } = useAiUsage()
  if (!data || !data.enabled) return null
  const low = data.remaining <= 2
  const text = data.app_full
    ? "The app's free AI allowance is used up for today."
    : data.remaining === 0
      ? `You've used all ${data.limit} AI requests for today. They reset at midnight.`
      : `${data.remaining} of ${data.limit} AI requests left today.`
  return <small className={low ? 'ai-quota ai-quota-low' : 'ai-quota muted'}>{text}</small>
}
