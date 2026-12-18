import {handleSchedule} from '@vercel/schedules';
import {publish} from '../lib/public-feed.js';

export const POST = handleSchedule(async () => { await publish(); });
