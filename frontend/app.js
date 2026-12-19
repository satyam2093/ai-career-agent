import {paidDashboard} from './dashboard.js';
import initial from './initial-listings.js';
const API_BASE = window.JOB_SCOUT_API || '';
const $ = id => document.getElementById(id);
let searchController;
let token = sessionStorage.getItem('job_scout_token') || '';
function handleVerification() {
  const fragment = new URLSearchParams(location.hash.slice(1));
  const query = new URLSearchParams(location.search);
  const failed = fragment.has('error') || query.has('error') || fragment.has('error_code') || query.has('error_code');
  if (!failed && !fragment.has('access_token') && !query.has('code')) return;
  // Discard callback credentials. Login still goes through the normal verified session flow.
  history.replaceState(null, '', location.pathname + '#account');
  $('account-status').textContent = failed
    ? 'This link may have expired or already been used. Try signing in. If your email is unconfirmed, request a new link.'
    : token ? 'Verification link opened. You are already signed in.' : 'Verification link opened. Sign in with the email and password you used to register.';
  $('account').scrollIntoView();
}
handleVerification();
const dashboard = paidDashboard(API_BASE, () => token, initial);
async function loadProfile() {
  const response = await fetch(API_BASE + '/api/account/profile', {headers:{Authorization:'Bearer ' + token}});
  if (response.status === 401) {
    sessionStorage.removeItem('job_scout_token');
    token = '';
    dashboard.unavailable();
    throw Error('Your session expired. Please sign in again.');
  }
  if (!response.ok) throw Error('Profile unavailable. Please retry shortly.');
  const profile = await response.json();
  $('auth-form').hidden = true; $('signed-in').hidden = false; $('account-email').textContent = 'Signed in as ' + profile.email;
  $('resume').value = profile.resume; $('role').value = profile.role; $('location').value = profile.location; $('alerts').checked = profile.alerts_enabled;
  $('ats-results').hidden = true; $('ats-editor').hidden = true;
  $('alerts-section').hidden = false;
  $('alerts-nav').href = '#alerts-section';
  dashboard.refresh();
  await loadAlerts().catch(error => { $('alerts-status').textContent = error.message; });
}
$('signup').onclick = () => run($('signup'), $('account-status'), async () => { const data = await api('/api/account/signup', {email:$('email').value, password:$('password').value}); $('account-status').textContent = data.message; }, 'Creating account…');
$('login').onclick = () => run($('login'), $('account-status'), async () => { const data = await api('/api/account/login', {email:$('email').value, password:$('password').value}); dashboard.reset(); token = data.access_token; sessionStorage.setItem('job_scout_token', token); await loadProfile(); $('password').value = ''; $('account-status').textContent = 'Signed in.'; }, 'Signing in…');
$('logout').onclick = () => { dashboard.reset(); searchController?.abort(); $('jobs').replaceChildren(); $('count').textContent = ''; $('status').textContent = ''; sessionStorage.removeItem('job_scout_token'); token = ''; $('auth-form').hidden = false; $('signed-in').hidden = true; $('alerts-section').hidden = true; $('alerts-nav').href = '#account'; $('alerts-list').replaceChildren(); $('resume').value = ''; $('role').value = ''; $('ats-results').hidden = true; $('ats-editor').hidden = true; $('ats-resume').value = ''; $('account-status').textContent = 'Signed out.'; };
$('save-profile').onclick = () => run($('save-profile'), $('account-status'), async () => { await api('/api/account/profile', {resume:$('resume').value, role:$('role').value, location:$('location').value, alerts_enabled:$('alerts').checked}); dashboard.reset(); dashboard.refresh(); $('account-status').textContent = 'Profile and preferences saved.'; }, 'Saving profile…');
if (token) loadProfile().catch(error => {
  dashboard.unavailable();
  $('account-status').textContent = error.message;
});
async function loadAlerts() {
  const response = await fetch(API_BASE + '/api/alerts', {headers:{Authorization:'Bearer ' + token}});
  if (!response.ok) throw Error('Could not load daily matches.');
  const data = await response.json();
  const container = $('alerts-list'); container.replaceChildren();
  $('alerts-status').textContent = data.excluded ? data.excluded + ' hidden due to location or start dates.' : '';
  const history = $('alert-history') || el('p', '', 'hint');
  history.id = 'alert-history';
  history.textContent = data.last_run ? 'Last successful daily search · ' + data.last_run + ' (IST)' : 'No completed daily search yet.';
  container.before(history);
  if (!data.alerts.length) { container.className = 'empty'; container.append(el('h3','No daily matches yet.'), el('p','Enable daily matches and save your profile. Check back after the next search.')); return; }
  container.className = 'job-list';
  data.alerts.forEach(job => container.append(jobCard(job)));
}
$('refresh-alerts').onclick = () => run($('refresh-alerts'), $('alerts-status'), loadAlerts, 'Refreshing matches…');
async function api(path, body, raw = false) {
  let response;
  try { response = await fetch(API_BASE + path, {method:'POST', headers:{'Content-Type':raw ? 'application/pdf' : 'application/json', ...(token ? {Authorization:'Bearer ' + token} : {})}, body:raw ? body : JSON.stringify(body)}); }
  catch (_) { throw Error('Could not reach the Job Scout API. Check the backend connection.'); }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw Error(typeof data.detail === 'string' ? data.detail : 'Please check your input and try again.');
  return data;
}
async function run(button, output, action, progress) {
  const label = [...button.childNodes];
  button.disabled = true; button.setAttribute('aria-busy', 'true'); button.textContent = progress; output.textContent = '';
  try { await action(); } catch (error) { output.textContent = error.message; } finally { button.replaceChildren(...label); button.disabled = false; button.removeAttribute('aria-busy'); }
}
$('pdf').addEventListener('change', async e => {
  const file = e.target.files[0]; if (!file) return;
  await run($('analyze'), $('analysis'), async () => { const data = await api('/api/resume/extract', file, true); $('resume').value = data.text; $('ats-results').hidden = true; $('ats-editor').hidden = true; $('analysis').textContent = 'Resume added. You can review and edit the extracted text.'; }, 'Reading resume…');
});
$('analyze').onclick = () => run($('analyze'), $('analysis'), async () => {
  const data = await api('/api/resume/analyze', {text:$('resume').value});
  $('analysis').textContent = [data.summary, data.skills?.length ? 'Skills: ' + data.skills.join(', ') : '', data.roles?.length ? 'Suggested roles: ' + data.roles.join(', ') : ''].filter(Boolean).join('\n');
  if (!$('role').value && data.roles?.length) $('role').value = data.roles[0];
}, 'Analyzing resume…');
let atsDraft = '', comparisonSource = null;
const comparison = el('div', '', 'fit-review');
comparison.hidden = true;
$('tailored').closest('.resume-editor').before(comparison);
const pct = n => n == null ? '—' : n + '%';
function renderFit(root, data, original) {
  if (!data.requirements) return;
  const panel = el('div', '', 'fit-panel');
  const table = el('table', '', 'fit-table');
  function row(label, values, header=false) {
    const tr = el('tr');
    tr.append(el('th', label), ...values.map(value => el(header ? 'th' : 'td', value)));
    table.append(tr);
  }
  const versions = original ? [original, data] : [data];
  row('Measure', original ? ['Original', 'Tailored'] : ['Score'], true);
  for (const [key, label] of [['score','ATS structure'], ['compatibility','Job compatibility'],
      ['technical','Technical skills'], ['coverage','All skills'], ['experience','Applied evidence']]) {
    if (!original && ['score','compatibility'].includes(key)) continue;
    row(label, versions.map(d => key === 'score' ? d.score + '/100' : pct(d[key])));
  }
  if (original) panel.append(el('h3','Before and after tailoring'));
  panel.append(table);
  if (original && ['score','compatibility','technical','coverage','experience'].every(k=>data[k]===original[k]))
    panel.append(el('p','Scores are unchanged. Reordering the same evidence earns no extra points.'));
  panel.append(el('p','Compatibility combines 60% skill coverage and 40% applied evidence. Explicitly required skills count twice. Learning and interests earn no points. Technical coverage excludes communication.'));
  if (data.requirements.length) {
    const detail = el('details');
    detail.append(el('summary', 'Review ' + data.requirements.length + ' recognized skills'));
    const list = el('ul');
    data.requirements.forEach((item,i) => {
      const prior = original?.requirements[i]?.level;
      list.append(el('li', item.skill + (item.required ? ' (required)' : '') + ' · ' +
        (prior && prior !== item.level ? prior + ' → ' : '') + item.level));
    });
    detail.append(list,el('p','Applied means a skill appears in a project or work example. A mention alone cannot establish proficiency.'));
    panel.append(detail);
  } else panel.append(el('p','No recognized job skills. Review the listing directly.'));
  panel.append(el('h4','Eligibility checks'));
  const list = el('ul');
  for (const check of data.eligibility) {
    const li = el('li',check.label + ' · ' + check.detail + ' — ' + check.status);
    if(check.status === 'Possible mismatch') li.className = 'fit-warning';
    list.append(li);
  }
  panel.append(list, el('p', 'Eligibility is separate from your scores. Verify current location, availability and any additional requirements with the employer.'));
  root.append(panel);
}
function showComparison(data, notes = []) {
  comparison.replaceChildren();
  renderFit(comparison, data, comparisonSource.original);
  if (notes.length) {
    const evidence = el('div', '', 'fit-panel');
    evidence.append(el('h4', 'Wording to review'));
    const list = el('ul');
    for (const [label, source] of notes) list.append(el('li', label + ' — based on ' + source));
    evidence.append(list, el('p','These labels describe existing work or tools. Edit any wording that goes beyond what you did, then recheck the draft.'));
    comparison.append(evidence);
  }
  comparison.hidden = false;
}
$('tailored').addEventListener('input', () => {
  if (!comparisonSource) return;
  const update = el('button', 'Recheck edited resume', 'secondary');
  const note = el('p','Your draft changed. Recheck it to update the comparison.');
  comparison.replaceChildren(note, update);
  update.onclick = () => run(update, note, async () => {
    const data = await api('/api/resume/ats', {text:$('tailored').value, description:comparisonSource.description});
    if (comparison.contains(update)) showComparison(data);
  }, 'Checking draft…');
});
$('logout').addEventListener('click', () => {
  comparisonSource = null;
  comparison.replaceChildren();
  $('tailored').value = '';
  $('tailor-section').hidden = true;
  $('tailor-info').replaceChildren();
});
$('ats-check').onclick = () => run($('ats-check'), $('ats-status'), async () => {
  $('ats-results').hidden = true; $('ats-editor').hidden = true;
  const data = await api('/api/resume/ats', {text:$('resume').value, description:$('ats-description').value});
  atsDraft = data.formatted_resume;
  $('ats-score').textContent = data.score;
  $('ats-score').nextElementSibling.textContent = 'ATS structure / 100';
  const total = data.matched_terms.length + data.missing_terms.length;
  $('compat-score').textContent = data.compatibility == null ? '—' : data.compatibility + '%';
  $('compat-note').textContent = !data.job_supplied ? 'Add a job description to compare skills.' :
    !total ? 'No recognized skills to compare.' :
    data.matched_terms.length + ' of ' + total + ' recognized skills mentioned, including learning and interests.';
  const list = $('ats-checklist'); list.replaceChildren();
  data.checks.forEach(check => list.append(el('li', (check.passed ? '✓ ' : '○ ') + check.label + ' · ' + (check.passed ? check.points : 0) + '/' + check.points + ' points' + (check.passed ? '' : ' — ' + check.tip))));
  const keywords = $('ats-keywords'); keywords.replaceChildren();
  if (data.job_supplied) {
    renderFit(keywords, data);
    keywords.append(el('strong', 'Job-description skill comparison'));
    if (!data.matched_terms.length && !data.missing_terms.length) keywords.append(el('p', 'No supported skill terms were recognized. Review the job requirements yourself.'));
    else {
      keywords.append(el('p', 'Mentioned in both: ' + (data.matched_terms.join(', ') || 'none identified')));
      keywords.append(el('p', 'Not found in your resume text: ' + (data.missing_terms.join(', ') || 'none identified')));
      if (data.skill_evidence?.length) {
        const details = el('details'); details.append(el('summary', 'See resume evidence for matches'));
        const list = el('ul'); data.skill_evidence.forEach(item => list.append(el('li', item.skill + ': ' + item.resume_evidence.join(' / ')))); details.append(list); keywords.append(details);
      }
      if (data.related_evidence?.length) keywords.append(el('p', 'Related wording to review: ' + data.related_evidence.join(' / ')));
      if (data.suggestions?.length) { const list = el('ul'); data.suggestions.forEach(suggestion => list.append(el('li', suggestion))); keywords.append(el('strong', 'Suggestions for this job'), list); }
      keywords.append(el('p', 'Mentions do not establish proficiency. This checks a limited set of terms; it does not evaluate all requirements.'));
    }
  }
  $('ats-results').hidden = false;
}, 'Checking resume…');
$('ats-create').onclick = () => { $('ats-resume').value = atsDraft; $('ats-editor').hidden = false; $('ats-editor').scrollIntoView({behavior:'smooth', block:'nearest'}); };
for (const id of ['resume', 'ats-description']) $(id).addEventListener('input', () => { $('ats-results').hidden = true; $('ats-editor').hidden = true; });
const jumpToMatches = el('a', '');
jumpToMatches.href = '#opportunities';
jumpToMatches.hidden = true;
$('search').after(jumpToMatches);
function showMatchCount(count) {
  jumpToMatches.hidden = !count;
  jumpToMatches.textContent = 'View ' + count + (count === 1 ? ' match' : ' matches') + ' ↓';
}
$('logout').addEventListener('click', () => showMatchCount(0));
$('search').onclick = () => run($('search'), $('status'), async () => {
  showMatchCount(0);
  const payload = {text:$('resume').value, role:$('role').value, location:$('location').value};
  const cards = new Map();
  const controller = new AbortController();
  searchController = controller;
  $('jobs').replaceChildren(el('p', 'Looking for relevant opportunities...'));
  $('count').textContent = 'SEARCHING';
  $('status').textContent = 'Checking job sources...';
  let data;
  try {
    data = await searchLive(payload, cards, controller.signal);
  } catch (error) {
    if (controller.signal.aborted) return;
    $('count').textContent = cards.size + ' MATCHES - SEARCH INTERRUPTED';
    if (!cards.size) $('jobs').replaceChildren(el('p', 'Search interrupted. Please try again.'));
    throw error;
  } finally {
    searchController = null;
  }
  $('status').textContent = (/\bintern(?:ship|ships)?\b/i.test(payload.role) ? 'Remote matches at 70% or above lead by minimum monthly stipend in INR. Other paid internships follow by compatibility. ' : '') +
    (data.excluded ? data.excluded + ' hidden due to location or start dates. ' : '') +
    (data.ranking_method === 'AI-assisted' ? 'AI helped break ties. ' : '') +
    'Sources checked: ' + Object.keys(data.sources).length + '.';
  Object.entries(data.search_links || {}).forEach(([name, url]) => {
    if (data.sources[name] === 'Unavailable; search directly') {
      const link = el('a', ' Search ' + name + ' ↗'); link.href = url; link.target = '_blank'; link.rel = 'noopener noreferrer'; $('status').append(link);
    }
  });
  if (controller.signal.aborted) return;
  if (payload.location.trim().toLowerCase() === 'india' && /\bintern(?:ship|ships)?\b/i.test(payload.role)) {
    dashboard.updateFromSearch(data.jobs);
  }
  $('count').textContent = data.jobs.length + ' OPPORTUNITIES FOUND'; renderJobs(data.jobs, cards);
}, 'Finding matching jobs…');
function el(tag, text, cls) { const node = document.createElement(tag); node.textContent = text; if (cls) node.className = cls; return node; }
function listingDetails(card, job) {
  const facts = el('dl', '', 'job-facts');
  for (const [label, value] of [['Stipend / pay', job.stipend], ['Apply by', job.deadline], ['Duration', job.duration]]) {
    const row = el('div', '');
    row.append(el('dt', label), el('dd', value || 'Not specified'));
    facts.append(row);
  }
  card.append(facts);
  if (job.description?.length >= 20) {
    const details = el('details', '', 'job-description');
    details.append(el('summary', 'Job description'), el('p', job.description));
    card.append(details);
  }
}
function jobActions(job) {
  const actions = el('div', '', 'job-actions');
  if (job.description?.length >= 20) {
    const check = el('button', 'Check compatibility');
    check.onclick = () => {
      $('ats-description').value = job.description;
      $('ats-description').dispatchEvent(new Event('input'));
      $('ats-check').click();
      $('ats').scrollIntoView({behavior:'smooth', block:'start'});
    };
    actions.append(check);
  }
  if (/^https?:\/\//i.test(job.link)) {
    const link = el('a', 'View job ↗');
    link.href = job.link;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    actions.append(link);
  }
  const button = el('button', 'Tailor resume ↗', 'job-tailor');
  button.onclick = () => tailor(job, button);
  actions.append(button);
  return actions;
}
async function searchLive(payload, cards, signal) {
  const response = await fetch(API_BASE + '/api/jobs/search/stream', {
    method:'POST', headers:{'Content-Type':'application/json', Authorization:'Bearer ' + token},
    body:JSON.stringify(payload), signal
  });
  if (response.status === 404 || !response.body) return api('/api/jobs/search', payload);
  if (!response.ok) {
    const {detail} = await response.json().catch(() => ({}));
    throw Error(typeof detail === 'string' ? detail : 'Check your resume, role and location.');
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  try {
    while (true) {
      const {value, done} = await reader.read();
      buffer += decoder.decode(value, {stream:!done});
      const lines = buffer.split('\n');
      buffer = lines.pop();
      for (const line of lines) {
        if (!line.trim()) continue;
        const event = JSON.parse(line);
        if (event.type === 'complete') return event.result;
        if (event.type === 'progress') {
          $('status').textContent = event.checked + ' of ' + event.total + ' searches finished. Checking listing details...';
        } else if (event.type === 'match' && !cards.has(event.job.link)) {
          if (!cards.size) {
            $('jobs').replaceChildren();
            $('jobs').className = 'job-list';
          }
          const card = jobCard(event.job);
          cards.set(event.job.link, card);
          const next = Array.from($('jobs').children).find(node =>
            Number(node.dataset.priority) < Number(card.dataset.priority) ||
            (node.dataset.priority === card.dataset.priority && Number(node.dataset.fit) < Number(card.dataset.fit)));
          $('jobs').insertBefore(card, next || null);
          showMatchCount(cards.size);
          $('count').textContent = cards.size + ' FOUND SO FAR';
        } else if (event.type === 'ranking') {
          if (event.jobs.length) renderJobs(event.jobs, cards);
          $('count').textContent = event.jobs.length + ' FOUND - RANKING';
          $('status').textContent = 'Updating the order. You can open any match now.';
        }
      }
      if (done) throw Error('Search ended early. Please try again.');
    }
  } finally {
    reader.releaseLock();
  }
}

function renderJobs(jobs, cards) {
  const container = $('jobs');
  showMatchCount(jobs.length);
  if (!jobs.length) {
    container.className = 'empty';
    container.replaceChildren(el('h3','No jobs found this time.'), el('p','Try another role or location. Some sources may be unavailable.'));
    return;
  }
  container.className = 'job-list';
  // Reuse open descriptions and in-progress tailoring actions through ranking.
  const ordered = jobs.map(job => {
    if (!cards.has(job.link)) cards.set(job.link, jobCard(job));
    return cards.get(job.link);
  });
  container.replaceChildren(...ordered);
}

function jobCard(job) {
    const card = el('article', '', 'job'); card.append(el('div',job.source || 'Job source','source'), el('h3',job.title || 'Untitled role'), el('p',[job.company, job.location].filter(Boolean).join(' · ')), el('p',job.shared_terms.length ? 'Shared resume terms: ' + job.shared_terms.join(', ') : 'Review the listing for relevance.'));
    card.dataset.fit = String(job.compatibility ?? -1);
    card.dataset.priority = String(job.remote_priority || 0);
    const fit = Number.isInteger(job.compatibility) ? job.compatibility + '% compatible' : 'Compatibility unknown';
    const pay = ['Unpaid', 'Pay unconfirmed', 'Paid'][job.pay_rank];
    card.prepend(el('div', [pay, fit].filter(Boolean).join(' · '), 'job-fit'));
    listingDetails(card, job);
    if (job.confirm?.length) card.append(el('p', 'Confirm before applying — ' + job.confirm.join(' · '), 'job-confirm'));
    if (job.location_status === 'unverified') card.append(el('p', 'Location unverified — check whether applicants in India are eligible.'));
    if (job.location_status === 'confirmed' && /remote|work from home|wfh/i.test(job.location)) card.append(el('p', 'India location supported by the listing. Check all other eligibility requirements.'));
    if (job.location_evidence) card.append(el('p', job.location_evidence));
    const compact = text => (text || '').replace(/\s+/g, ' ').trim().toLowerCase();
    if (job.eligibility_text && !compact(job.description).includes(compact(job.eligibility_text))) {
      const criteria = el('details', '', 'job-description');
      criteria.append(el('summary', 'Applicant criteria'), el('p', job.eligibility_text));
      card.append(criteria);
    }
    card.append(jobActions(job));
    return card;
}
function tailor(job, button) {
  run(button, $('status'), async () => {
    const description = job.description && job.description.length >= 20 ? job.description : prompt('This listing did not include a full description. Open the job link and paste its description here:'); if (!description || description.length < 20) throw Error('A job description of at least 20 characters is needed.');
    const data = await api('/api/resume/tailor', {text:$('resume').value, title:job.title, company:job.company, description});
    $('tailored').value = data.resume; $('selected-job').textContent = [job.title, job.company, 'Stipend / pay: ' + (job.stipend || 'Not specified'), 'Apply by: ' + (job.deadline || 'Not specified')].filter(Boolean).join(' · ');
    $('tailor-info').textContent = [data.changes?.length ? 'Changes: ' + data.changes.join('; ') : '', data.highlights?.skills?.length ? 'Relevant skills from your resume: ' + data.highlights.skills.join(', ') : '', data.highlights?.projects?.length ? 'Relevant projects from your resume:\n' + data.highlights.projects.join('\n') : '', data.gaps?.length ? 'Requirements to review: ' + data.gaps.join('; ') : ''].filter(Boolean).join('\n');
    comparisonSource = data.comparison ? {original:data.comparison.original, description} : null;
    comparison.hidden = true;
    if (comparisonSource) showComparison(data.comparison.tailored, data.comparison.notes);
    $('tailor-section').hidden = false; $('tailor-section').scrollIntoView({behavior:'smooth'});
  }, 'Tailoring resume…');
}
$('download').onclick = () => { const url = URL.createObjectURL(new Blob([$('tailored').value], {type:'text/plain;charset=utf-8'})); const a = document.createElement('a'); a.href=url; a.download='job-scout-resume.txt'; a.click(); URL.revokeObjectURL(url); };
async function downloadPdf(text) {
  let response;
  try { response = await fetch(API_BASE + '/api/resume/pdf', {method:'POST', headers:{'Content-Type':'application/json', ...(token ? {Authorization:'Bearer ' + token} : {})}, body:JSON.stringify({text})}); }
  catch (_) { throw Error('Could not reach the Job Scout API. Please try again.'); }
  if (!response.ok) { const data = await response.json().catch(() => ({})); throw Error(typeof data.detail === 'string' ? data.detail : 'Could not create the PDF. Please try again.'); }
  const url = URL.createObjectURL(await response.blob()); const a = document.createElement('a'); a.href = url; a.download = 'job-scout-resume.pdf'; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
}
$('download-pdf').onclick = () => run($('download-pdf'), $('pdf-status'), () => downloadPdf($('tailored').value), 'Preparing PDF…');
$('ats-download').onclick = () => run($('ats-download'), $('ats-download-status'), () => downloadPdf($('ats-resume').value), 'Preparing PDF…');





