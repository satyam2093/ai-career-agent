import {getCache} from '@vercel/functions';
import {PaidListings} from '../frontend/dashboard.js';
import initial from '../frontend/initial-listings.js';

const key = 'paid-india-v1';
const cache = () => getCache({namespace: 'job-scout-public'});

export async function publish(store = cache()) {
  const {JOB_SCOUT_API_URL: base, ALERT_TRIGGER_SECRET: secret} = process.env;
  if (!secret || !/^https:\/\/[a-zA-Z0-9.-]+$/.test(base || '')) throw Error('Missing public feed configuration');
  const response = await fetch(base + '/api/internal/paid-internships', {
    method: 'POST', redirect: 'error', signal: AbortSignal.timeout(55000),
    headers: {Authorization: 'Bearer ' + secret}
  });
  if (!response.ok) throw Error('Listing refresh failed: ' + response.status);
  const at = Date.now();
  const jobs = PaidListings.select((await response.json()).jobs, at);
  if (!jobs.length) throw Error('No paid listings returned. Keeping the previous snapshot.');
  await store.set(key, {at, jobs}, {ttl: 3 * 86400});
}

export async function readPublic(store = cache()) {
  let latest;
  try { latest = await store.get(key); } catch { /* deployment snapshot below */ }
  for (const source of [latest, initial]) {
    const feed = PaidListings.publicSnapshot(source, Date.now());
    if (feed) return feed;
  }
  return {at: 0, jobs: []};
}
