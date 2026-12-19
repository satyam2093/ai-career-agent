// Only public posting fields go into the short-lived browser snapshot.
const PaidListings = (() => {
  const key = 'job-scout.paid.v2';
  const maxAge = 24 * 60 * 60 * 1000;
  const months = 'jan feb mar apr may jun jul aug sep oct nov dec'.split(' ');
  function closingDay(value) {
    const match = /^(\d{1,2})\s+([a-z]{3})[a-z]*['’]?\s+(\d{2}|\d{4})$/i.exec(value.trim());
    if (!match) return '';
    const month = months.indexOf(match[2].toLowerCase());
    const year = +match[3] + (match[3].length === 2 ? 2000 : 0);
    const date = new Date(Date.UTC(year, month, +match[1]));
    return month >= 0 && date.getUTCMonth() === month ? date.toISOString().slice(0,10) : '';
  }
  function select(jobs, now) {
    const today = new Date(now + 330 * 60000).toISOString().slice(0,10);
    const unique = new Map();
    for (const job of jobs) {
      if (!job || typeof job.link !== 'string' ||
          !/^https:\/\/(?:www\.)?internshala\.com\/internship\/detail\/[a-z0-9_-]+\/?$/i.test(job.link)) continue;
      const card = {};
      for (const field of ['title','company','location','stipend','deadline','duration','link']) {
        card[field] = typeof job[field] === 'string' ? job[field].trim() : '';
      }
      if (!card.title || closingDay(card.deadline) < today ||
          !/(?:₹|INR|Rs\.?)\s*[1-9]/i.test(card.stipend) || /unpaid|no stipend/i.test(card.stipend)) continue;
      unique.set(card.link, card);
      if (unique.size === 6) break;
    }
    return [...unique.values()];
  }
  function read(storage, now) {
    try {
      const saved = JSON.parse(storage.getItem(key));
      if (!saved || !Number.isFinite(saved.at) || saved.at > now || now - saved.at >= maxAge) return null;
      const jobs = select(saved.jobs, now);
      return jobs.length ? {at:saved.at, jobs} : null;
    } catch { return null; }
  }
  function publicSnapshot(data, now) {
    if (!Array.isArray(data?.jobs) || !Number.isFinite(data.at) ||
        data.at > now + 300000 || now - data.at >= 3 * maxAge) return null;
    const jobs = select(data.jobs, now);
    return jobs.length ? {at:data.at, jobs, public:true} : null;
  }
  return {key, select, read, publicSnapshot};
})();

function paidDashboard(apiBase, getToken, initial = null) {
  const byId = id => document.getElementById(id);
  const panel = byId('quick'), list = byId('quick-list'), more = byId('quick-more');
  const note = byId('quick-note'), clear = byId('quick-clear');
  let storage, snapshot, request, expanded = false, lastRefresh = 0;
  let scores = new Map();
  let featured = PaidListings.publicSnapshot(initial, Date.now());
  const publicNote = () => getToken() ? 'Public listings while we check your profile.' : 'Sign in for personalized matches.';
  try { storage = window.localStorage; } catch {}
  function element(tag, value) {
    const el = document.createElement(tag);
    el.textContent = value;
    return el;
  }
  function reset() {
    scores.clear();
    request?.abort();
    snapshot = featured;
    expanded = false;
    panel.hidden = true;
    list.replaceChildren();
    try { storage?.removeItem(PaidListings.key); } catch {}
    if (snapshot) draw(publicNote());
  }
  function draw(message) {
    const jobs = snapshot?.jobs || [];
    panel.hidden = !jobs.length && !message;
    more.hidden = jobs.length <= 3;
    more.textContent = expanded ? 'Show fewer' : 'Show all ' + jobs.length;
    more.setAttribute('aria-expanded', String(expanded));
    clear.hidden = !jobs.length || !!snapshot?.public;
    byId('quick-title').textContent = snapshot?.public ? 'Featured paid internships' :
      getToken() ? 'Paid matches for you' : 'Recent listings on this device';
    const stamp = snapshot ? new Date(snapshot.at).toLocaleString(undefined,
      {day:'numeric',month:'short',hour:'numeric',minute:'2-digit'}) : '';
    note.textContent = (stamp ? (snapshot.public ? 'Checked ' : 'Saved ') + stamp + ' · ' : '') + message;
    list.replaceChildren(...jobs.slice(0, expanded ? 6 : 3).map(job => {
      const link = element('a', '');
      link.href = job.link;
      link.rel = 'noopener noreferrer';
      link.target = '_blank';
      link.append(element('strong', job.title + ' ↗'), element('span', job.company + ' · ' + job.location),
        element('b', job.stipend), element('small', 'Apply by ' + job.deadline + (job.duration ? ' · ' + job.duration : '')));
      const score = scores.get(job.link);
      if (!snapshot.public && Number.isInteger(score)) link.append(element('b', score + '% compatible'));
      return link;
    }));
  }
  function save(jobs, values) {
    const at = Date.now();
    const picks = PaidListings.select(jobs, at);
    if (!picks.length) return false;
    scores = new Map(jobs.map((job, i) => [job.link, values?.[i] ?? job.compatibility]));
    snapshot = {at, jobs:picks};
    try { storage?.setItem(PaidListings.key, JSON.stringify(snapshot)); } catch {}
    draw('Remote matches at 70% or above lead by minimum monthly stipend in INR. Confirm eligibility before applying.');
    return true;
  }
  function unavailable() {
    if (snapshot?.public) draw(getToken() ? 'Public listings. Personalized matches unavailable.' : publicNote());
    else if (snapshot) draw(getToken() ? 'Refresh unavailable. You can still open these listings.' : 'Sign in to refresh these listings.');
    else panel.hidden = true;
  }
  async function refresh() {
    const token = getToken();
    if (!token) return;
    lastRefresh = Date.now();
    request?.abort();
    const controller = request = new AbortController();
    draw(snapshot?.public ? publicNote() : snapshot ? 'Updating matches…' : 'Finding paid internships from your saved profile…');
    try {
      const res = await fetch(apiBase + '/api/jobs/dashboard', {
        headers:{Authorization:'Bearer ' + token}, signal:controller.signal, cache:'no-store'
      });
      if (!res.ok) throw Error('Dashboard refresh unavailable');
      const data = await res.json();
      if (controller.signal.aborted || token !== getToken()) return;
      if (data.state === 'setup') return reset();
      if (!save(data.jobs, data.scores)) {
        snapshot = {at:Date.now(), jobs:[]};
        try { storage?.removeItem(PaidListings.key); } catch {}
        draw('No confirmed paid matches right now. Try a full search.');
      }
    } catch {
      if (!controller.signal.aborted && token === getToken()) unavailable();
    }
  }
  clear.onclick = reset;
  document.querySelector('a[href="#dashboard"]')?.addEventListener('click', () => {
    if (Date.now() - lastRefresh > 300000) refresh();
  });
  window.addEventListener('storage', event => {
    if (event.key === PaidListings.key && !event.newValue) reset();
  });
  more.onclick = () => {
    expanded = !expanded;
    const message = note.textContent;
    draw('');
    note.textContent = message;
  };
  snapshot = PaidListings.read(storage, Date.now());
  if (snapshot) draw(getToken() ? 'Updating matches…' : 'Sign in to refresh your matches.');
  else reset();
  if (window.publicListings) {
    window.publicListings.then(data => {
        const fresh = PaidListings.publicSnapshot(data, Date.now());
        if (!fresh || (featured && fresh.at <= featured.at)) return;
        featured = fresh;
        if (!snapshot || snapshot.public) {
          snapshot = fresh;
          draw(publicNote());
        }
      }).catch(() => {}); // Public CDN unavailable: keep the embedded or personal cards.
  }
  return {reset, refresh, unavailable, updateFromSearch(jobs) {
    const confirmed = jobs.filter(job => job.location_status === 'confirmed' && job.shared_terms?.length);
    if (save(confirmed)) request?.abort();
  }};
}
export {PaidListings, paidDashboard};
