"""Public employer job boards. Add verified Greenhouse board tokens here."""
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse
import requests

BOARDS = {'Razorpay': 'razorpaysoftwareprivatelimited', 'Stripe': 'stripe', 'Cloudflare': 'cloudflare'}

def fetch_company_jobs():
    def fetch(board):
        company, token = board
        try:
            response = requests.get(f'https://boards-api.greenhouse.io/v1/boards/{token}/jobs', params={'content': 'true'}, timeout=8)
            response.raise_for_status()
            items = response.json()['jobs']
            jobs = []
            for item in items:
                url = str(item.get('absolute_url') or '')
                host = urlparse(url).hostname or ''
                if not (url.startswith('https://') and (host == 'greenhouse.io' or host.endswith('.greenhouse.io'))):
                    continue
                jobs.append({'title': item.get('title', ''), 'company': company,
                    'location': (item.get('location') or {}).get('name', ''),
                    'description': item.get('content') or '', 'link': url,
                    'source': f'{company} careers'})
            return jobs, True
        except (requests.RequestException, ValueError, KeyError, TypeError):
            return [], False
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(fetch, BOARDS.items()))
    return [job for jobs, _ in results for job in jobs], 'OK' if any(ok for _, ok in results) else 'Unavailable'
