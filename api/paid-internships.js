import {readPublic} from '../lib/public-feed.js';

// No user context and no calls to Render on the visitor's request path.
export async function GET() {
  const feed = await readPublic();
  return Response.json(feed, {headers: {
    'Cache-Control': 'public, max-age=60',
    'Vercel-CDN-Cache-Control': 's-maxage=600, stale-while-revalidate=3600'
  }});
}
