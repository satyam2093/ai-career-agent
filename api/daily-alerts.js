import { handleSchedule } from '@vercel/schedules';

export const POST = handleSchedule(async () => {
  const secret = process.env.ALERT_TRIGGER_SECRET;
  const base = process.env.JOB_SCOUT_API_URL;
  if (!secret || !base || !/^https:\/\/[a-zA-Z0-9.-]+(?::\d+)?$/.test(base)) {
    throw new Error('Daily alerts are not configured');
  }
  const response = await fetch(`${base}/api/internal/daily-alerts`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${secret}` },
    signal: AbortSignal.timeout(55000)
  });
  if (!response.ok) throw new Error(`Alert trigger failed: ${response.status}`);
});
