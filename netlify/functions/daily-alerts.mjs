export default async () => {
  const secret = process.env.ALERT_TRIGGER_SECRET;
  const base = process.env.JOB_SCOUT_API_URL;
  if (!secret || !base) throw new Error('Daily alerts are not configured');
  const response = await fetch(`${base}/api/internal/daily-alerts`, {
    method: 'POST', headers: {Authorization: `Bearer ${secret}`}, signal: AbortSignal.timeout(25000)
  });
  if (!response.ok) throw new Error(`Alert trigger failed: ${response.status}`);
};
// Repeated calls cover cold starts; the backend prevents concurrent runs and repeat sends.
export const config = { schedule: '30-32 3 * * *' };
