// Set this to the separately hosted Job Scout API URL when deploying the static site.
const API_BASE = window.JOB_SCOUT_API || '';
const $ = id => document.getElementById(id);
let jobs = [];
let token = sessionStorage.getItem('job_scout_token') || '';
async function loadProfile() {
  const response = await fetch(API_BASE + '/api/account/profile', {headers:{Authorization:'Bearer ' + token}});
  if (!response.ok) throw Error('Please sign in again.');
  const profile = await response.json();
  $('auth-form').hidden = true; $('signed-in').hidden = false; $('account-email').textContent = 'Signed in as ' + profile.email;
  $('resume').value = profile.resume; $('role').value = profile.role; $('location').value = profile.location; $('alerts').checked = profile.alerts_enabled;
  $('alerts-section').hidden = false;
  $('alerts-nav').href = '#alerts-section';
  await loadAlerts().catch(error => { $('alerts-status').textContent = error.message; });
}
$('signup').onclick = () => run($('signup'), $('account-status'), async () => { const data = await api('/api/account/signup', {email:$('email').value, password:$('password').value}); $('account-status').textContent = data.message; }, 'Creating account…');
$('login').onclick = () => run($('login'), $('account-status'), async () => { const data = await api('/api/account/login', {email:$('email').value, password:$('password').value}); token = data.access_token; sessionStorage.setItem('job_scout_token', token); await loadProfile(); $('password').value = ''; $('account-status').textContent = 'Signed in.'; }, 'Signing in…');
$('logout').onclick = () => { sessionStorage.removeItem('job_scout_token'); token = ''; $('auth-form').hidden = false; $('signed-in').hidden = true; $('alerts-section').hidden = true; $('alerts-nav').href = '#account'; $('alerts-list').replaceChildren(); $('resume').value = ''; $('role').value = ''; $('account-status').textContent = 'Signed out.'; };
$('save-profile').onclick = () => run($('save-profile'), $('account-status'), async () => { await api('/api/account/profile', {resume:$('resume').value, role:$('role').value, location:$('location').value, alerts_enabled:$('alerts').checked}); $('account-status').textContent = 'Profile and preferences saved.'; }, 'Saving profile…');
if (token) loadProfile().catch(() => { sessionStorage.removeItem('job_scout_token'); token = ''; $('account-status').textContent = 'Your session expired. Please sign in again.'; });
async function loadAlerts() {
  const response = await fetch(API_BASE + '/api/alerts', {headers:{Authorization:'Bearer ' + token}});
  if (!response.ok) throw Error('Could not load daily matches.');
  const data = await response.json();
  const container = $('alerts-list'); container.replaceChildren();
  if (!data.alerts.length) { container.className = 'empty'; container.append(el('h3','No daily matches yet.'), el('p','Enable daily matches and save your profile. Check back after the next search.')); return; }
  container.className = 'job-list';
  data.alerts.forEach(job => {
    const card = el('article', '', 'job'); card.append(el('div', job.source || 'Job source', 'source'), el('h3',job.title || 'Untitled role'), el('p',[job.company,job.location].filter(Boolean).join(' · ')), el('p',job.shared_terms.length ? 'Shared resume terms: ' + job.shared_terms.join(', ') : 'Review the listing for relevance.'));
    if (job.location_status === 'unverified') card.append(el('p', 'Location unverified — check whether applicants in India are eligible.'));
    if (/^https?:\/\//i.test(job.link)) { const link = el('a','View job ↗'); link.href = job.link; link.target = '_blank'; link.rel = 'noopener noreferrer'; card.append(link); }
    const button = el('button','Tailor resume ↗'); button.onclick = () => { jobs.push(job); tailor(jobs.length - 1, button); }; card.append(button); container.append(card);
  });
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
  await run($('analyze'), $('analysis'), async () => { const data = await api('/api/resume/extract', file, true); $('resume').value = data.text; $('analysis').textContent = 'Resume added. You can review and edit the extracted text.'; }, 'Reading resume…');
});
$('analyze').onclick = () => run($('analyze'), $('analysis'), async () => {
  const data = await api('/api/resume/analyze', {text:$('resume').value});
  $('analysis').textContent = [data.summary, data.skills?.length ? 'Skills: ' + data.skills.join(', ') : '', data.roles?.length ? 'Suggested roles: ' + data.roles.join(', ') : ''].filter(Boolean).join('\n');
  if (!$('role').value && data.roles?.length) $('role').value = data.roles[0];
}, 'Analyzing resume…');
$('search').onclick = () => run($('search'), $('status'), async () => {
  const data = await api('/api/jobs/search', {text:$('resume').value, role:$('role').value, location:$('location').value}); jobs = data.jobs;
  $('status').textContent = 'Ranking: ' + (data.ranking_method === 'AI-assisted' ? 'AI-assisted' : 'skills-based') + (data.ranking_reason ? ' (' + data.ranking_reason + ')' : '') + '. Source status: ' + Object.entries(data.sources).map(([name, status]) => name + ': ' + status).join(' · ');
  Object.entries(data.search_links || {}).forEach(([name, url]) => {
    if (data.sources[name] === 'Unavailable; search directly') {
      const link = el('a', ' Search ' + name + ' ↗'); link.href = url; link.target = '_blank'; link.rel = 'noopener noreferrer'; $('status').append(link);
    }
  });
  $('count').textContent = jobs.length + ' OPPORTUNITIES FOUND'; renderJobs();
}, 'Finding matching jobs…');
function el(tag, text, cls) { const node = document.createElement(tag); node.textContent = text; if (cls) node.className = cls; return node; }
function renderJobs() {
  const container = $('jobs'); container.replaceChildren();
  if (!jobs.length) { container.className = 'empty'; container.append(el('h3','No jobs found this time.'), el('p','Try another role or location. Some sources may be unavailable.')); return; }
  container.className = 'job-list';
  jobs.forEach((job, index) => {
    const card = el('article', '', 'job'); card.append(el('div',job.source || 'Job source','source'), el('h3',job.title || 'Untitled role'), el('p',[job.company, job.location].filter(Boolean).join(' · ')), el('p',job.shared_terms.length ? 'Shared resume terms: ' + job.shared_terms.join(', ') : 'Review the listing for relevance.'));
    card.append(el('p', 'Stipend: ' + (job.stipend || 'Not specified') + ' · Duration: ' + (job.duration || 'Not specified') + ' · Apply by: ' + (job.deadline || 'Not specified')));
    if (job.location_status === 'unverified') card.append(el('p', 'Location unverified — check whether applicants in India are eligible.'));
    if (job.location_status === 'confirmed' && /remote|work from home|wfh/i.test(job.location)) card.append(el('p', 'India location supported by the listing. Check all other eligibility requirements.'));
    if (job.location_evidence) card.append(el('p', job.location_evidence));
    if (job.eligibility_text) card.append(el('p', 'Listing’s applicant criteria: ' + job.eligibility_text));
    const link = el('a','View job ↗'); link.href = job.link; link.target = '_blank'; link.rel = 'noopener noreferrer'; card.append(link);
    const button = el('button','Tailor resume ↗'); button.onclick = () => tailor(index, button); card.append(button); container.append(card);
  });
}
function tailor(index, button) {
  const job = jobs[index];
  run(button, $('status'), async () => {
    const description = job.description && job.description.length >= 20 ? job.description : prompt('This listing did not include a full description. Open the job link and paste its description here:'); if (!description || description.length < 20) throw Error('A job description of at least 20 characters is needed.');
    const data = await api('/api/resume/tailor', {text:$('resume').value, title:job.title, company:job.company, description});
    $('tailored').value = data.resume; $('selected-job').textContent = job.title + (job.company ? ' · ' + job.company : '');
    $('tailor-info').textContent = [data.changes?.length ? 'Changes: ' + data.changes.join('; ') : '', data.highlights?.skills?.length ? 'Relevant skills from your resume: ' + data.highlights.skills.join(', ') : '', data.highlights?.projects?.length ? 'Relevant projects from your resume:\n' + data.highlights.projects.join('\n') : '', data.gaps?.length ? 'Requirements to review: ' + data.gaps.join('; ') : ''].filter(Boolean).join('\n');
    $('tailor-section').hidden = false; $('tailor-section').scrollIntoView({behavior:'smooth'});
  }, 'Tailoring resume…');
}
$('download').onclick = () => { const url = URL.createObjectURL(new Blob([$('tailored').value], {type:'text/plain;charset=utf-8'})); const a = document.createElement('a'); a.href=url; a.download='job-scout-resume.txt'; a.click(); URL.revokeObjectURL(url); };
$('download-pdf').onclick = () => run($('download-pdf'), $('pdf-status'), async () => {
  let response;
  try { response = await fetch(API_BASE + '/api/resume/pdf', {method:'POST', headers:{'Content-Type':'application/json', ...(token ? {Authorization:'Bearer ' + token} : {})}, body:JSON.stringify({text:$('tailored').value})}); }
  catch (_) { throw Error('Could not reach the Job Scout API. Please try again.'); }
  if (!response.ok) { const data = await response.json().catch(() => ({})); throw Error(typeof data.detail === 'string' ? data.detail : 'Could not create the PDF. Please try again.'); }
  const url = URL.createObjectURL(await response.blob()); const a = document.createElement('a'); a.href = url; a.download = 'job-scout-resume.pdf'; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
}, 'Preparing PDF…');





