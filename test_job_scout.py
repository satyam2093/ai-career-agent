import os
import tempfile
from pathlib import Path
from unittest.mock import patch

_test_dir = tempfile.TemporaryDirectory()
os.environ['JOB_SCOUT_DATABASE_URL'] = 'sqlite:///' + (Path(_test_dir.name) / 'test.db').as_posix()

import pytest
from fastapi.testclient import TestClient

from backend import accounts, daily_alerts, website
from backend.matching import match
from jobs.scout_scraper import ScoutScraper

client = TestClient(website.app)
USER = {'id': 'test-user', 'email': 'test@example.com', 'email_confirmed_at': '2026-01-01'}

def test_gemini_json_accepts_literal_newlines_and_does_not_log_private_output(caplog):
    from agent.llm.gemini_client import GeminiClient
    llm = GeminiClient()
    with patch.object(llm, 'ask', return_value='{"summary":"first line\nsecond line","skills":[],"roles":[]}'):
        assert llm.ask_json('test')['summary'] == 'first line\nsecond line'
    with patch.object(llm, 'ask', return_value='invalid private-resume-detail'):
        assert llm.ask_json('test') is None
    assert 'private-resume-detail' not in caplog.text

def test_tailoring_reorders_original_sections_without_accepting_invented_claims():
    original = ('Candidate Name\nContact details\n\nEducation\nBCA graduate\n\n'
                'Experience\nIntern: Learnt HTML, CSS, JavaScript, React and MongoDB.\n\n'
                'Projects\nPython data science project\n\nSkills & Interests\nPython (Advanced), SQL (Advanced)')
    payload = website.Tailor(text=original, title='Data Science Intern', company='Example',
                             description='Python data science internship for a graduate candidate.')
    class LLM:
        model = True
        def __init__(self, order): self.order = order
        def ask_json(self, prompt):
            return {'section_order': self.order, 'resume': 'Strong expertise; applied React at work',
                    'changes': ['Invented change'], 'gaps': ['Review experience requirements.']}
    with patch.object(website, 'GeminiClient', return_value=LLM([2, 0, 1, 3])):
        result = website.tailor(payload, user=USER)
    assert result['resume'].index('Projects') < result['resume'].index('Education')
    assert 'Learnt HTML, CSS, JavaScript, React and MongoDB.' in result['resume']
    assert 'Strong expertise' not in result['resume'] and 'applied React' not in result['resume']
    assert result['resume'].count('Python (Advanced), SQL (Advanced)') == 1
    assert result['gaps'] == ['Review experience requirements.']
    with patch.object(website, 'GeminiClient', return_value=LLM([2, 2, 1, 3])):
        assert website.tailor(payload, user=USER)['resume'] == original

def test_tailoring_highlights_only_matching_original_skills_and_projects():
    original = ('Candidate\n\nProjects\n'
                'Road Health — Python, Computer Vision\n'
                'Sales Analysis — SQL, Excel\n'
                'Private project — Java\n\n'
                'Skills & Interests\nTechnical: Python (Advanced), SQL (Intermediate), Java (Beginner)\n'
                'Interests: Cooking\n')
    payload = website.Tailor(text=original, title='Python Data Intern', company='Example',
                             description='Use Python, SQL and computer vision for data projects.')
    class LLM:
        model = True
        def ask_json(self, prompt):
            return {'section_order': [1, 0], 'gaps': [], 'highlights': ['Invented expertise']}
    with patch.object(website, 'GeminiClient', return_value=LLM()):
        result = website.tailor(payload, user=USER)
    assert result['highlights']['skills'] == ['Python (Advanced)', 'SQL (Intermediate)']
    assert result['highlights']['projects'] == ['Road Health — Python, Computer Vision', 'Sales Analysis — SQL, Excel']
    assert all(excerpt in original for values in result['highlights'].values() for excerpt in values)
    assert 'Invented expertise' not in str(result)

def test_tailoring_prioritizes_complete_original_projects_and_qualified_skills():
    original = ('Candidate\n\nExperience\nLearnt React; assisted a team.\n\n'
                'Projects\nWeb app — React, HTML\nSQL study — SQL, Excel\n'
                'Vision project — Python, Computer Vision\n\n'
                'Skills & Interests\nTechnical: React (Beginner), SQL (Intermediate), Python (Advanced)\n'
                'Language: English\nInterests: Music\n')
    payload = website.Tailor(text=original, title='Python Vision Intern', company='Example',
                             description='Python computer vision and SQL internship role.')
    class LLM:
        model = True
        def ask_json(self, prompt): return {'section_order': [0, 1, 2], 'gaps': []}
    with patch.object(website, 'GeminiClient', return_value=LLM()):
        result = website.tailor(payload, user=USER)
    output = result['resume']
    assert output.index('Projects') < output.index('Experience')
    assert output.index('Skills & Interests') < output.index('Experience')
    assert output.index('Vision project — Python, Computer Vision') < output.index('Web app — React, HTML')
    assert output.index('SQL (Intermediate)') < output.index('React (Beginner)')
    assert output.index('Python (Advanced)') < output.index('React (Beginner)')
    assert 'Learnt React; assisted a team.' in output
    assert all(output.count(item) == 1 for item in ['React (Beginner)', 'SQL (Intermediate)', 'Python (Advanced)', 'Language: English', 'Interests: Music'])
    assert 'Applied React' not in output

def test_tailoring_does_not_split_ambiguous_multiline_projects_or_skill_prose():
    section = 'Projects\nWebsite — React\nHelped build it with a team\nVision — Python\n'
    skills = 'Skills & Interests\nTechnical: Python, worked with a team\nand gained practical exposure\nInterests: Music\n'
    assert website._prioritize_resume_section(section, 'python') == (section, False)
    assert website._prioritize_resume_section(skills, 'python') == (skills, False)

@pytest.fixture(scope='session', autouse=True)
def close_test_database():
    yield
    accounts.engine.dispose()
    _test_dir.cleanup()


def setup_function():
    website.app.dependency_overrides[accounts.current_user] = lambda: USER
    with accounts.Session.begin() as db:
        db.query(accounts.WebsiteAlert).delete()
        db.query(accounts.AlertedJob).delete()
        db.query(accounts.Profile).delete()


def teardown_function():
    website.app.dependency_overrides.clear()


def test_profile_is_private_and_alerts_require_profile():
    website.app.dependency_overrides.clear()
    with patch.object(accounts, 'url', 'https://example.com'), patch.object(accounts, 'key', 'test'):
        assert client.get('/api/account/profile').status_code == 401
    website.app.dependency_overrides[accounts.current_user] = lambda: USER
    assert client.post('/api/account/profile', json={'alerts_enabled': True}).status_code == 400
    data = {'resume': 'Python and SQL experience building data pipelines.', 'role': 'Data Analyst', 'location': 'India', 'alerts_enabled': True}
    assert client.post('/api/account/profile', json=data).status_code == 200
    assert client.get('/api/account/profile').json()['resume'] == data['resume']
    website.app.dependency_overrides[accounts.current_user] = lambda: {**USER, 'id': 'other-user'}
    with patch.object(website, 'prefetch_internships') as warm:
        assert client.get('/api/account/profile').json()['resume'] == ''
        warm.assert_called_once_with()

def test_pdf_download_uses_edited_text_and_handles_multiple_pages():
    import fitz
    text = 'Candidate Name\nPython \u2022 SQL \u2014 r\u00e9sum\u00e9\n' + ('A project built with Python and SQL.\n' * 80) + 'Final edited line'
    response = client.post('/api/resume/pdf', json={'text': text})
    assert response.status_code == 200
    assert response.headers['content-type'] == 'application/pdf'
    assert response.headers['cache-control'] == 'no-store'
    with fitz.open(stream=response.content, filetype='pdf') as document:
        extracted = ' '.join(page.get_text() for page in document).replace('\u00a0', ' ')
        assert len(document) >= 2
        assert 'Python \u2022 SQL \u2014 r\u00e9sum\u00e9' in extracted
        assert 'Final edited line' in extracted
    website.app.dependency_overrides.clear()
    with patch.object(accounts, 'url', 'https://example.com'), patch.object(accounts, 'key', 'test'):
        assert client.post('/api/resume/pdf', json={'text': text}).status_code == 401


def test_pdf_keeps_bullets_and_headings_with_their_content():
    import fitz
    website.app.dependency_overrides[accounts.current_user] = lambda: USER
    # Place a section near a page boundary and include an extracted standalone bullet.
    text = 'Candidate Name\n' + ('A complete resume line.\n' * 50) + '\nProjects\n•\nA project with a clear description.\n'
    response = client.post('/api/resume/pdf', json={'text': text})
    assert response.status_code == 200
    with fitz.open(stream=response.content, filetype='pdf') as document:
        pages = [page.get_text() for page in document]
        project_page = next(page for page in pages if 'Projects' in page).replace('\u00a0', ' ')
        assert 'A project with a clear description.' in project_page
        assert '• A project with a clear description.' in project_page


def test_ats_review_is_explainable_and_preserves_resume_facts():
    website.app.dependency_overrides[accounts.current_user] = lambda: USER
    resume = ('Candidate Name\ncandidate@example.com\n+91 9876543210\n\nEducation\nBCA\n\n'
              'Projects\n•\nBuilt a Python application.\n\nSkills\nPython, SQL')
    response = client.post('/api/resume/ats', json={'text': resume, 'description': 'Python, SQL and Java experience'})
    assert response.status_code == 200
    data = response.json()
    assert data['score'] == sum(c['points'] for c in data['checks'] if c['passed'])
    assert 'Python' in data['matched_terms'] and 'Java' in data['missing_terms']
    assert '• Built a Python application.' in data['formatted_resume']
    assert 'Java' not in data['formatted_resume']
    assert 'Built a Python application.' in data['formatted_resume']
    website.app.dependency_overrides.clear()
    with patch.object(accounts, 'url', 'https://example.com'), patch.object(accounts, 'key', 'test'):
        assert client.post('/api/resume/ats', json={'text': resume}).status_code == 401


def test_ats_job_matching_distinguishes_mentions_from_unrelated_words():
    from backend.ats import review_resume
    resume = ('Candidate\nSkills\nPython, SQL, Git, Jupyter, pandas\n'
              'Projects\nBMW Sales Analytics — SQL, Excel, Jupyter\n'
              'Experience\nLearnt React in training.\n'
              'No experience with BigQuery.\nInterests\nPrompt Engineering')
    description = ('SQL, Python, Git, Jupyter, React, BigQuery, dbt, Airflow, data analysis, '
                   'software engineering and prompt engineering')
    result = review_resume(resume, description)
    assert {'Python', 'SQL', 'Git', 'Jupyter', 'React'} <= set(result['matched_terms'])
    assert {'BigQuery', 'dbt', 'Airflow', 'Data analysis'} <= set(result['missing_terms'])
    assert 'engineering' not in [s.lower() for s in result['matched_terms']]
    assert 'software' not in [s.lower() for s in result['missing_terms']]
    assert any('Sales Analytics' in line for line in result['related_evidence'])
    react = next(item for item in result['skill_evidence'] if item['skill'] == 'React')
    assert 'Learnt React' in react['resume_evidence'][0]
    assert any('only if' in suggestion for suggestion in result['suggestions'])
    assert result['formatted_resume'].find('No experience with BigQuery.') >= 0


def test_ats_aliases_do_not_confuse_github_with_git_or_javascript_with_java():
    from backend.ats import review_resume
    result = review_resume('Candidate has GitHub and JavaScript experience only.', 'Git, Java, GitHub, JavaScript')
    assert set(result['matched_terms']) == {'GitHub', 'JavaScript'}
    assert set(result['missing_terms']) == {'Git', 'Java'}


def test_website_alerts_are_private_deduplicated_and_honour_opt_out():
    accounts.save_profile(accounts.ProfileInput(resume='Python and SQL experience building data pipelines.', role='Data Analyst', alerts_enabled=True), USER)
    job = {'title': 'Data Analyst', 'company': 'Example', 'location': 'India', 'source': 'Example', 'description': 'A job description', 'link': 'https://example.com/1', 'shared_terms': ['python']}
    job.update(stipend='INR 10000', duration='6 months', deadline='11 Jan 2027')
    with patch.object(daily_alerts, 'search', return_value={'jobs': [job, job], 'sources': {'Example': 'OK'}}) as search:
        daily_alerts.run()
        daily_alerts.run()
        assert search.call_count == 1
        from datetime import datetime
        from zoneinfo import ZoneInfo
        assert client.get('/api/alerts').json()['last_run'] == datetime.now(ZoneInfo('Asia/Kolkata')).date().isoformat()
        saved = client.get('/api/alerts').json()['alerts'][0]
        for key in ('shared_terms', 'stipend', 'duration', 'deadline'):
            assert saved[key] == job[key]
        assert len(client.get('/api/alerts').json()['alerts']) == 1
        website.app.dependency_overrides[accounts.current_user] = lambda: {**USER, 'id': 'other-user'}
        assert client.get('/api/alerts').json()['alerts'] == []
        website.app.dependency_overrides[accounts.current_user] = lambda: USER
        with accounts.Session.begin() as db:
            db.get(accounts.Profile, USER['id']).last_alert_date = ''
        daily_alerts.run()
        assert len(client.get('/api/alerts').json()['alerts']) == 1
        accounts.save_profile(accounts.ProfileInput(resume='Python and SQL experience building data pipelines.', role='Data Analyst', alerts_enabled=False), USER)
        with accounts.Session.begin() as db:
            db.get(accounts.Profile, USER['id']).last_alert_date = ''
        daily_alerts.run()
        assert search.call_count == 2





def test_database_password_is_not_parsed_as_part_of_host():
    url = accounts.connection_url('postgresql://user@db.example:5432/postgres?sslmode=require', 'p@ss:#/word')
    assert url.host == 'db.example'
    assert url.password == 'p@ss:#/word'


def test_alert_trigger_requires_secret_and_prevents_overlap():
    with patch.dict(os.environ, {'ALERT_TRIGGER_SECRET': 'test-secret'}):
        assert client.post('/api/internal/daily-alerts').status_code == 401
        with patch.object(daily_alerts, 'run') as run:
            response = client.post('/api/internal/daily-alerts', headers={'Authorization': 'Bearer test-secret'})
            assert response.status_code == 202
            run.assert_called_once()


def test_failed_sources_are_retried():
    accounts.save_profile(accounts.ProfileInput(resume='Python and SQL experience building data pipelines.', role='Data Analyst', alerts_enabled=True), USER)
    with patch.object(daily_alerts, 'search', return_value={'jobs': [], 'sources': {'Example': 'Unavailable'}}) as search:
        daily_alerts.run()
        daily_alerts.run()
        assert search.call_count == 2


def test_match_filters_unrelated_roles_and_geographic_restrictions():
    resume = 'Python SQL machine learning and React experience'
    job = {'title': 'Python Developer Intern', 'description': 'Python and SQL', 'location': 'Remote (Worldwide)'}
    assert match(job, resume, 'Intern', 'India')[1] == ['python', 'sql']
    assert match({**job, 'title': 'Sales Intern', 'description': 'Sales and marketing'}, resume, 'Intern', 'India') is None
    assert match({**job, 'title': 'Senior Python Developer'}, resume, 'Intern', 'India') is None
    assert match({**job, 'location': 'Remote (USA)'}, resume, 'Intern', 'India') is None
    assert match(job, resume, 'Data Analyst', 'India') is not None


@pytest.mark.parametrize('location,description,expected', [
    ('In-Office', 'Available locations: Lisbon, Portugal', False),
    ('In-Office', 'Location not specified', True),
    ('Remote', 'Python role', True),
    ('Austin, TX', 'Python role', False),
    ('Bengaluru, India', 'Python role', True),
    ('Remote (Worldwide)', 'Work from anywhere', True),
    ('Remote (Worldwide)', 'Applicants must be located in the United States', False),
])
def test_india_location_requires_evidence(location, description, expected):
    from backend.matching import india_eligible
    assert india_eligible({'title': 'Python Intern', 'location': location, 'description': description}) is expected


def test_location_classification_distinguishes_remote_unknown_and_foreign():
    from backend.matching import india_location
    job = {'title': 'Python Intern', 'location': 'Remote', 'description': 'Python'}
    assert india_location(job) == 'unverified'
    assert india_location({**job, 'location': 'India (Remote)'}) == 'confirmed'
    assert india_location({**job, 'description': '&lt;h3&gt;Available Locations&lt;/h3&gt; Lisbon, Portugal'}) == 'outside'
    assert india_location({**job, 'title': 'Python Intern - London, UK'}) == 'outside'
    assert india_location({**job, 'location': 'Worldwide', 'description': 'Applicants must be located in the United States'}) == 'outside'
    assert india_location({**job, 'company': 'Pledge India Foundation', 'description': 'Join Pledge India Foundation. Candidates can apply today.'}) == 'unverified'
    assert india_location({**job, 'description': 'Applicants from India can apply.'}) == 'confirmed'
    assert india_location({**job, 'description': 'Applicants from India can apply.', 'location': 'Remote (USA)'}) == 'outside'


def test_unverified_alerts_are_shown_with_location_warning():
    accounts.save_profile(accounts.ProfileInput(resume='Python and SQL experience building data pipelines.', role='Data Analyst', location='India', alerts_enabled=True), USER)
    with accounts.Session.begin() as db:
        db.add(accounts.WebsiteAlert(user_id=USER['id'], title='Python Intern', company='Example', location='Remote', source='Example', description='Python', link='https://example.com/remote', shared_terms='["python"]'))
    data = client.get('/api/alerts').json()['alerts']
    assert len(data) == 1 and data[0]['location_status'] == 'unverified'


def test_company_name_is_not_counted_as_a_resume_skill():
    job = {'title': 'Finance & Accounting Internship', 'company': 'Optimus Analytics', 'description': 'Finance internship at Optimus Analytics', 'location': 'Kolkata, India'}
    assert match(job, 'Python, analytics and SQL experience in software development', 'Intern', 'India') is None


def test_broad_intern_search_does_not_include_unrelated_or_senior_jobs():
    resume = 'Python, SQL, Excel and software engineering experience'
    job = {'company': 'Example', 'location': 'Bengaluru, India', 'description': 'Requires Excel and engineering'}
    assert match({**job, 'title': 'Finance Executive'}, resume, 'Intern', 'India') is None
    assert match({**job, 'title': 'Senior Engineer', 'description': 'Python SQL'}, resume, 'Intern', 'India') is None
    assert match({**job, 'title': 'IoT Intern', 'description': 'Uses Python'}, resume, 'Intern', 'India') is not None
    assert match({**job, 'title': 'Python Graduate Trainee', 'description': 'Python SQL'}, resume, 'Intern', 'India') is None
    assert match({**job, 'title': 'Internet of Things', 'description': 'Uses Python', 'link': 'https://internshala.com/internship/detail/iot'}, resume, 'Intern', 'India') is not None


def test_remote_india_verification_uses_posting_content_and_fails_closed():
    from backend.matching import india_location
    job = {'title': 'Python Intern', 'location': 'Work from home', 'description': 'Python',
           'link': 'https://internshala.com/internship/detail/python-example'}
    class Response:
        status_code = 200
        def iter_content(self, _):
            yield b'<div class="internship_details"><div class="who_can_apply">Candidates based in India are eligible.</div></div><footer>Only applicants in USA</footer>'
    with patch.object(website.requests, 'get', return_value=Response()) as get:
        enriched = website._verify_remote_india(job)
        assert india_location(enriched) == 'confirmed'
        assert 'Candidates based in India' in enriched['eligibility_text']
        assert 'USA' not in enriched['description']
        assert get.call_args.kwargs['allow_redirects'] is False
        assert website._verify_remote_india({**job, 'link': 'https://internshala.com.evil.example/internship/detail/example'})['description'] == 'Python'
        assert get.call_count == 1
    with patch.object(website.requests, 'get', side_effect=website.requests.RequestException):
        assert india_location(website._verify_remote_india(job)) == 'unverified'
    assert india_location({**job, 'description': 'Applicants in India are not eligible'}) == 'outside'


def test_internship_detail_fields_are_scoped_to_posting_card():
    job = {'title': 'Data Science', 'location': 'Work from home', 'description': 'Python',
           'link': 'https://internshala.com/internship/detail/data-science-example'}
    class Response:
        status_code = 200
        def iter_content(self, _):
            yield b'''<div id="details_container"><div class="detail_view"><div class="individual_internship">
              <div class="other_detail_item"><div class="item_heading">Duration</div><div class="item_body">1 Month</div></div>
              <div class="other_detail_item"><div class="item_heading">Stipend</div><div class="item_body"><span class="stipend">Unpaid</span></div></div>
              <div class="other_detail_item"><div class="item_heading">
                 <i></i>  APPLY    BY
              </div><div class="item_body">   <span>16 Jan 2027</span> </div></div>
              </div></div><div class="internship_details">Python</div></div>
              <div class="individual_internship"><span class="stipend">5000</span></div>'''
    with patch.object(website.requests, 'get', return_value=Response()):
        enriched = website._verify_remote_india(job)
    assert [enriched[k] for k in ('stipend', 'duration', 'deadline')] == ['Unpaid', '1 Month', '16 Jan 2027']
    with patch.object(website.requests, 'get', side_effect=website.requests.RequestException):
        assert not website._verify_remote_india(job).get('deadline')


def test_structured_remote_applicant_location_is_scoped_and_conflicts_win():
    import json
    from backend.matching import india_location
    job = {'title': 'Data Science', 'location': 'Work from home', 'description': 'Data Science',
           'link': 'https://internshala.com/internship/detail/data-science-example'}
    class Response:
        status_code = 200
        def __init__(self, posting, criteria='Candidates available to work remotely.'):
            self.posting, self.criteria = posting, criteria
        def iter_content(self, _):
            data = json.dumps(self.posting)
            yield (f'<script type="application/ld+json">{data}</script><div class="internship_details"><div class="who_can_apply">{self.criteria}</div></div>').encode()
    posting = {'@type': 'JobPosting', 'title': 'Data Science Internship',
               'applicantLocationRequirements': [{'@type': 'Country', 'name': 'IN'}, {'@type': 'Country', 'name': 'Canada'}]}
    with patch.object(website.requests, 'get', return_value=Response(posting)):
        result = website._verify_remote_india(job)
    assert india_location(result) == 'confirmed'
    assert 'structured applicant-location' in result['location_evidence']
    with patch.object(website.requests, 'get', return_value=Response(posting, 'Applicants in India are not eligible.')):
        assert india_location(website._verify_remote_india(job)) == 'outside'
    for wrong in ({**posting, 'title': 'Marketing Internship'},
                  {'@type': 'JobPosting', 'title': 'Data Science Internship', 'jobLocation': {'addressCountry': 'IN'}},
                  {**posting, 'applicantLocationRequirements': {'@type': 'Country', 'name': 'Canada'}}):
        with patch.object(website.requests, 'get', return_value=Response(wrong)):
            assert india_location(website._verify_remote_india(job)) == 'unverified'


def test_internship_tier_remains_ahead_of_senior_roles():
    from backend.matching import internship_tier
    assert internship_tier({'title': 'Software Engineer Intern'}, 'Intern') > internship_tier({'title': 'Senior Python Engineer'}, 'Intern')
    assert internship_tier({'title': 'Graduate Engineer Trainee'}, 'Intern') > internship_tier({'title': 'Python Developer'}, 'Intern')
    assert internship_tier({'title': 'Internet of Things', 'link': 'https://internshala.com/internship/detail/iot'}, 'Intern') == internship_tier({'title': 'Graduate Engineer Trainee'}, 'Intern')


def test_unstop_rejects_mismatched_or_missing_links():
    class Response:
        status_code = 200
        def json(self):
            return {'data': {'data': [
                {'title': 'Full Stack Developer Intern', 'public_url': 'jobs/uiux-designer-example-123'},
                {'title': 'Python Developer Intern', 'public_url': 'jobs/python-developer-example-456'},
                {'title': 'Data Analyst Intern', 'public_url': ''},
            ]}}
    with patch('jobs.scout_scraper.requests.get', return_value=Response()):
        jobs, status = ScoutScraper()._scrape_unstop('intern', 'India')
    assert status == 'OK'
    assert [job['link'] for job in jobs] == ['https://unstop.com/jobs/python-developer-example-456']


def test_ai_ranking_uses_skills_only_and_falls_back_on_invalid_output():
    resume = 'Python SQL machine learning experience, private-email@example.com'
    postings = [
        {'title': 'Python Intern', 'company': 'A', 'location': 'India', 'description': 'Python', 'link': 'https://example.com/a', 'source': 'test'},
        {'title': 'SQL Intern', 'company': 'B', 'location': 'India', 'description': 'SQL', 'link': 'https://example.com/b', 'source': 'test'},
    ]
    class LLM:
        model = True
        def __init__(self, result): self.result = result
        def ask_json(self, prompt, timeout):
            assert 'private-email@example.com' not in prompt
            assert 0 < timeout <= 10
            return self.result
    with patch.object(website.ScoutScraper, '_scrape_remoteok', return_value=(postings, 'OK')), \
         patch.object(website.ScoutScraper, '_scrape_remotive', return_value=([], 'OK')), \
         patch.object(website.ScoutScraper, '_scrape_linkedin', return_value=([], 'OK')), \
         patch.object(website.ScoutScraper, '_scrape_internshala', return_value=([], 'OK')), \
         patch.object(website.ScoutScraper, '_scrape_unstop', return_value=([], 'OK')), \
         patch.object(website.ScoutScraper, '_scrape_indeed', return_value=([], 'OK')), \
         patch.object(website, 'fetch_company_jobs', return_value=([], 'OK')):
        payload = website.Search(text=resume, role='Intern', location='India')
        with patch.object(website, 'GeminiClient', return_value=LLM({'scores': [{'id': 0, 'score': 1}, {'id': 1, 'score': 99}]})):
            result = website.search(payload, user=USER)
            assert result['ranking_method'] == 'AI-assisted'
            assert result['jobs'][0]['link'] == 'https://example.com/b'
        with patch.object(website, 'GeminiClient', return_value=LLM({'scores': [{'id': 999, 'score': 100}]})):
            assert website.search(payload, user=USER)['ranking_method'] == 'skills'


def test_company_feed_uses_posting_urls_and_reports_failures():
    from jobs import company_boards
    class Response:
        def raise_for_status(self): pass
        def json(self): return {'jobs': [{'title': 'Junior Engineer', 'absolute_url': 'https://job-boards.greenhouse.io/example/jobs/123', 'location': {'name': 'India'}}, {'title': 'Fake', 'absolute_url': 'https://bad.example/job'}]}
    with patch.dict(company_boards.BOARDS, {'Example': 'example'}, clear=True), patch.object(company_boards.requests, 'get', return_value=Response()):
        jobs, status = company_boards.fetch_company_jobs()
    assert status == 'OK' and len(jobs) == 1
    assert jobs[0]['link'] == 'https://job-boards.greenhouse.io/example/jobs/123'


def test_search_expands_skills_and_marks_unverified_locations():
    jobs = [
        {'title': 'Python Intern', 'company': 'A', 'location': 'Remote', 'description': 'Python', 'link': 'https://example.com/remote', 'source': 'internshala'},
        {'title': 'Python Intern', 'company': 'B', 'location': 'Bengaluru', 'description': 'Python', 'link': 'https://example.com/india', 'source': 'internshala', 'stipend': 'Unpaid', 'duration': '1 Month', 'deadline': '16 Jan 2027'},
        {'title': 'Python Intern - London, UK', 'company': 'C', 'location': 'Remote', 'description': 'Python', 'link': 'https://example.com/uk', 'source': 'internshala'},
    ]
    with patch.object(website.ScoutScraper, '_scrape_remoteok', return_value=([], 'OK')), \
         patch.object(website.ScoutScraper, '_scrape_remotive', return_value=([], 'OK')), \
         patch.object(website.ScoutScraper, '_scrape_linkedin', return_value=([], 'OK')), \
         patch.object(website.ScoutScraper, '_scrape_internshala', return_value=(jobs, 'OK')) as source, \
         patch.object(website.ScoutScraper, '_scrape_unstop', return_value=([], 'OK')), \
         patch.object(website.ScoutScraper, '_scrape_indeed', return_value=([], 'OK')), \
         patch.object(website, 'fetch_company_jobs', return_value=([], 'OK')), \
         patch.object(website, 'GeminiClient') as llm:
        llm.return_value.model = None
        result = website.search(website.Search(text='Python and SQL experience with data science projects.', role='Intern', location='India'), user=USER)
    assert {call.args[0] for call in source.call_args_list} == {'Intern', 'python', 'data science'}
    assert [(job['link'], job['location_status']) for job in result['jobs']] == [('https://example.com/india', 'confirmed'), ('https://example.com/remote', 'unverified')]
    assert [result['jobs'][0][field] for field in ('stipend', 'duration', 'deadline')] == ['Unpaid', '1 Month', '16 Jan 2027']
    assert not result['jobs'][1]['stipend']


def test_compatibility_discounts_interests_and_requires_applied_evidence():
    from backend.ats import review_resume
    resume = 'Skills\nPython, SQL\nInterests: Artificial Intelligence'
    result = review_resume(resume, 'Python, AI, effective communication and descriptive statistics')
    assert result['coverage'] == 25
    assert result['experience'] == 0
    assert result['compatibility'] == 15
    assert result['score'] == review_resume(resume)['score']
    assert 'Communication' in result['missing_terms']
    assert review_resume(resume, 'Join Reducate.ai today')['compatibility'] is None
    assert review_resume(resume, 'Docker')['compatibility'] == 0
    assert review_resume(resume, 'Docker not required')['compatibility'] is None


def test_hardware_scoring_and_eligibility_are_independent():
    from backend.ats import review_resume
    jd = ('Hybrid position. Firmware development and PCB design.\nSkill(s) required\n'
          'Arduino\nESP32\nEmbedded Systems\nInternet of Things (IoT)\nWho can apply\n'
          'Are from Bangalore only. Can start the internship between March and April.\n'
          'Available for duration of 6 months. Must have own bike.')
    resume = 'Location - Pune, India\nExperience\nTraining in IoT\nBuilt an ESP32-CAM dashboard.'
    data = review_resume(resume, jd)
    assert len(data['requirements']) == 6
    assert sum(r['required'] for r in data['requirements']) == 4
    assert data['compatibility'] == data['technical'] == data['experience'] == 20
    checks = {item['label']: item['status'] for item in data['eligibility']}
    assert checks['Location'] == 'Possible mismatch'
    assert checks['Transport'] == checks['Start window'] == checks['Duration'] == 'Confirm'
    local = review_resume(resume.replace('Pune', 'Bengaluru'), jd)
    assert local['eligibility'][0]['status'] == 'Matches'
    assert local['compatibility'] == data['compatibility']
    assert review_resume('No experience with Arduino', jd)['eligibility'][0]['status'] == 'Confirm'


def test_empty_sections_and_unreadable_characters():
    from backend.ats import review_resume
    result = review_resume('Candidate\nEducation\nSkills\nProjects\n\ufffd')
    failed = [c['label'] for c in result['checks'] if not c['passed']]
    assert {'Skills section', 'Education section', 'Readable extracted text'} <= set(failed)
    assert result['technical'] is None


def test_resume_hardware_and_remote_deadline():
    from backend.ats import review_resume
    resume = 'Projects\nAIoT device — Python\nExperience\nCreated a dashboard using an ESP32-CAM.'
    job = ('Microcontrollers and firmware.\nSkill(s) required\nIoT\nESP32\nWho can apply\n'
           'Can start the work from home job/internship between 1 Jan and 5 Feb.')
    review = review_resume(resume, job)
    assert review['missing_terms'] == ['Firmware']
    assert review['experience'] == 83
    assert review['eligibility'][-1]['label'] == 'Start window'
    assert review_resume('Skills\nMicrocontrollers', 'ESP32')['missing_terms'] == ['ESP32']
    assert review_resume('Projects\nAIoT device — Python', 'AI')['experience'] == 100


def test_paid_first_and_india_exclusions():
    from backend.matching import pay_priority, india_location
    assert pay_priority({'stipend': '₹ 10,000/month'}) > pay_priority({}) > pay_priority({'stipend': 'Unpaid'})
    assert pay_priority({'stipend': 'INR 0'}) == 0
    job = {'location': 'Remote', 'description': 'Open to applicants from India'}
    assert india_location(job) == 'confirmed'
    assert india_location(dict(job, eligibility_text='US only')) == 'outside'


def test_cache_is_public_and_does_not_mutate_results():
    job = {'link': 'https://internshala.com/internship/detail/cache', 'title': 'Python Intern'}
    with patch.object(website, '_verify_remote_india', return_value={'stipend': 'INR 8000', 'description': 'Python'}) as verify:
        first = website.enrich(job)
        first['shared_terms'] = ['sql']
        assert 'shared_terms' not in website.enrich(job)
        assert verify.call_count == 1


def test_deadlines_ignore_unknown_and_include_closing_day():
    from datetime import date
    from backend.matching import expired
    today = date(2026, 12, 18)
    for value in ("17 Dec' 26", '17 Dec 2026', '2022-04-15'):
        assert expired({'deadline': value}, today)
    for value in ("18 Dec' 26", "1 Jan' 27", 'Not specified', ''):
        assert not expired({'deadline': value}, today)


def test_stream_paid_before_slow_source_and_ranking():
    from threading import Event
    release = Event()
    def slow(*args):
        release.wait(5)
        return [], 'OK'
    paid = dict(title='Python Intern', company='Example', location='India',
                link='https://example.com/paid', stipend='INR 9000', description='Python')
    unpaid = dict(paid, link='https://example.com/unpaid', stipend='Unpaid')
    payload = website.Search(role='Python Intern', location='India', text='Python SQL developer with training in data analysis.')
    with patch.object(website.ScoutScraper, '_scrape_remoteok', side_effect=slow), \
         patch.object(website.ScoutScraper, '_scrape_remotive', return_value=([unpaid, paid, paid], 'OK')), \
         patch.object(website.ScoutScraper, '_scrape_linkedin', return_value=([], 'OK')), \
         patch.object(website.ScoutScraper, '_scrape_internshala', return_value=([], 'OK')), \
         patch.object(website.ScoutScraper, '_scrape_unstop', return_value=([], 'OK')), \
         patch.object(website.ScoutScraper, '_scrape_indeed', side_effect=RuntimeError), \
         patch.object(website, 'fetch_company_jobs', return_value=([], 'OK')), \
         patch.object(website, 'GeminiClient') as llm:
        llm.return_value.model = None
        events = website.search_events(payload)
        try:
            first = next(event for event in events if event['type'] == 'match')
            assert first['job']['link'] == paid['link']
            llm.assert_not_called()
        finally:
            release.set()
        rest = list(events)
        assert not any(event['type'] == 'match' for event in rest)
        assert [e['type'] for e in rest[-2:]] == ['ranking', 'complete']
        result = rest[-1]['result']
        assert [j['link'] for j in result['jobs']] == [paid['link'], unpaid['link']]
        assert result['sources']['Indeed'] == 'Unavailable'


def test_stream_endpoint_uses_private_newline_delimited_json():
    import json
    events = [{'type': 'progress', 'checked': 1}, {'type': 'complete', 'result': {'jobs': []}}]
    with patch.object(website, 'search_events', return_value=events):
        response = client.post('/api/jobs/search/stream', json={'role':'Intern', 'text':'Python SQL developer with data analysis projects.'})
        assert response.status_code == 200
        assert 'no-store' in response.headers['cache-control']
        assert [json.loads(line) for line in response.iter_lines()] == events


def test_prefetch_public_paid_only_and_reuse():
    from backend.public_cache import PublicCache
    base = 'https://internshala.com/internship/detail/'
    paid = dict(title='Python Intern', link=base+'paid', stipend='INR 12000')
    rows = [dict(paid, link=base+'unpaid', stipend='Unpaid'),
            dict(paid, link=base+'expired', deadline='2020-01-01'),
            dict(paid, link='https://example.com/other'), paid]
    with patch.object(website, '_feeds', PublicCache(8, 300)), \
         patch.object(website, '_postings', PublicCache(256, 600)), \
         patch.object(website.ScoutScraper, '_scrape_internshala', return_value=(rows, 'OK')) as scrape, \
         patch.object(website, '_verify_remote_india', return_value={'description': 'Python required'}) as verify:
        website.prefetch_internships()
        assert {call.args[0] for call in scrape.call_args_list} == {'intern', 'python', 'data science'}
        assert website._internship_feed('python')[0] == rows
        assert scrape.call_count == 3
        result = website.enrich(dict(paid, shared_terms=['python']))
        assert result['description'] == 'Python required'
        assert 'shared_terms' not in website.enrich(paid)
        verify.assert_called_once_with(dict(link=paid['link'], title=paid['title'], description=''))


def test_public_cache_expires_evicts_and_retries():
    from backend.public_cache import PublicCache
    cache = PublicCache(1, 30)
    with patch('backend.public_cache.monotonic', return_value=10) as clock:
        assert not cache.get('a', lambda: [], bool)
        assert cache.peek('a') is None
        assert cache.get('a', lambda: [1], bool) == [1]
        clock.return_value = 39
        assert cache.peek('a') == [1]
        clock.return_value = 40
        assert cache.peek('a') is None
        cache.get('a', lambda: [1], bool)
        cache.get('b', lambda: [2], bool)
        assert cache.peek('a') is None
        with pytest.raises(ValueError):
            cache.get('c', lambda: int('bad'), bool)
        assert cache.get('c', lambda: [3], bool) == [3]


def test_prefetch_extracts_public_pay_and_link():
    markup = """<div class="individual_internship">
      <a class="job-title-href" href="/internship/detail/python">Python</a>
      <p class="company-name">Example</p><div class="locations">India</div>
      <span class="stipend">₹ 12,000/month</span></div>"""
    with patch('jobs.scout_scraper.requests.get') as get:
        get.return_value.status_code = 200
        get.return_value.text = markup
        jobs, status = ScoutScraper()._scrape_internshala('python', 'India', internships_only=True)
    assert status == 'OK'
    assert jobs[0]['link'] == 'https://internshala.com/internship/detail/python'
    assert jobs[0]['stipend'] == '₹ 12,000/month'
    assert jobs[0]['location'] == 'India'


def test_inflight_cache_shares_one_fetch():
    from backend.public_cache import PublicCache
    from threading import Event
    from concurrent.futures import ThreadPoolExecutor
    started, release = Event(), Event()
    cache = PublicCache(2, 10)
    def fetch():
        started.set()
        release.wait(3)
        return 'paid'
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(cache.get, 'job', fetch, bool)
        assert started.wait(2)
        second = pool.submit(cache.get, 'job', lambda: 'duplicate', bool)
        release.set()
        assert first.result() == second.result() == 'paid'


def test_dashboard_no_ai_private_profile_and_public_fields_only():
    profile = dict(role='Intern', location='India', resume='Python SQL data science private-email@example.org')
    paid = dict(title='Python', company='Example', location='India', description='Python internship',
                stipend='INR 8000', duration='3 months', deadline='10 Jan 2099',
                link='https://internshala.com/internship/detail/python')
    jobs = [paid, dict(paid, stipend='Unpaid', link=paid['link']+'-free'),
            dict(paid, location='Remote', link=paid['link']+'-unknown'),
            dict(paid, deadline='10 Jan 2020', link=paid['link']+'-expired')]
    with patch.object(website, 'read_profile', return_value=profile), \
         patch.object(website, '_internship_feed', return_value=(jobs, 'OK')), \
         patch.object(website, 'enrich', side_effect=lambda job: job), \
         patch.object(website, 'GeminiClient') as llm:
        result = client.get('/api/jobs/dashboard')
        assert result.status_code == 200
        assert 'no-store' in result.headers['cache-control']
        assert 'private-email' not in result.text
        assert result.json()['jobs'] == [{k:v for k,v in paid.items() if k != 'description'}]
        llm.assert_not_called()
    assert website.dashboard_matches(dict(profile, resume=''))['state'] == 'setup'


def test_public_refresh_requires_scheduler_and_never_reads_an_account():
    with patch.dict(os.environ, {'ALERT_TRIGGER_SECRET': 'test-only'}), \
         patch.object(website, 'read_profile', side_effect=AssertionError), \
         patch.object(website, 'dashboard_matches', return_value={'jobs': []}) as match:
        path = '/api/internal/paid-internships'
        assert client.post(path).status_code == 401
        match.assert_not_called()
        assert client.post(path, headers={'Authorization':'Bearer test-only'}).json() == {'jobs': []}
        assert set(match.call_args.args[0]) == {'role','location','resume'}

def test_recent_education_preserves_grouping_and_ambiguous_dates():
    old = 'First College\nCity\nBSc 2020 - 2023'
    new = 'Second University\nMSc 2024 - 2026'
    original = 'Education\n' + old + '\n' + new
    assert website._education_recent_first(original) == 'Education\n' + new + '\n\n' + old
    unclear = original + '\nAdditional coursework'
    assert website._education_recent_first(unclear) == unclear


def test_proofreading_preserves_scope_and_qualifications():
    original = 'Experience\nAssisted with a model that predict trends.\nLearnt Javascript and Mongodb.'
    revised = website._proofread_experience(original)
    assert revised == 'Experience\nAssisted with a model that predicts trends.\nLearnt JavaScript and MongoDB.'
    assert website._proofread_experience(revised) == revised


def test_pdf_project_title_and_hierarchy():
    import fitz
    text = 'Example Name\nProjects\nDemand Forecast — Python, SQL\nEducation\nExample University — 2024'
    pdf = website.resume_pdf(website.Resume(text=text), user=USER)
    with fitz.open(stream=pdf.body, filetype='pdf') as doc:
        spans = [s for b in doc[0].get_text('dict')['blocks'] for line in b['lines'] for s in line['spans']]
        assert spans[0]['size'] > spans[1]['size'] > spans[2]['size']
        assert all('bold' in s['font'].lower() for s in spans[:3])
        assert 'bold' not in spans[3]['font'].lower()
        assert 'Demand Forecast — Python, SQL' in doc[0].get_text().replace('\xa0', ' ')


def test_tailor_uses_project_context_and_keeps_skills_separate():
    from backend.ats import review_resume
    text = ('Candidate Name\nProjects\nSales prediction — Python, scikit-learn\n'
            'Skills & Interests\nTechnical: SQL, Deep Learning, Seaborn, Tableau \n(Beginner)\nInterests: AI')
    job = 'Data science internship with data visualization, descriptive statistics and communication skills'
    payload = website.Tailor(text=text, title='Data Science', description=job)
    with patch.object(website, 'GeminiClient') as llm:
        llm.return_value.model = None
        result = website.tailor(payload, user=USER)
    updated = result['resume']
    assert 'Data science project using Python, scikit-learn' in updated
    assert 'Data visualization tools: Seaborn, Tableau (Beginner)' in updated
    assert 'SQL, Deep Learning' in updated
    assert 'Interests: AI' in updated and 'statistics' not in updated
    scores = result['comparison']
    assert scores['tailored']['compatibility'] > scores['original']['compatibility']
    assert scores['tailored']['compatibility'] == review_resume(updated, job)['compatibility']
    assert {r['skill']: r['level'] for r in scores['tailored']['requirements']}['Data visualization'] == 'Listed'


def test_tailor_keeps_hardware_scope_and_never_promotes_learning():
    from backend.tailoring import clarify_evidence
    sections = ['Experience\n• Assisted with a dashboard that connects to an ESP32.\nLearnt Arduino.']
    reqs = [{'skill': s, 'level': 'Missing'} for s in ['Embedded systems', 'Firmware', 'PCB design', 'Data science', 'Data visualization']]
    updated, notes = clarify_evidence(sections, reqs)
    assert updated[0] == sections[0].replace('• Assisted', '• Embedded systems project: Assisted')
    assert len(notes) == 1
    ambiguous = ['Experience\nLearnt how to connect to an ESP32.',
                 'Projects\nPlanned prediction — Python, scikit-learn',
                 'Skills\nTechnical: Learning Python, Tableau',
                 'Projects\nForecast — Python\nSeparate project — scikit-learn']
    assert clarify_evidence(ambiguous, reqs) == (ambiguous, [])


def test_search_filters_before_streaming_and_keeps_paid_compatibility_order():
    from backend.ats import review_resume
    text = 'Location - Patna, Bihar\nProjects\nBuilt a Python app.\nSkills\nSQL'
    base = dict(title='Python Intern', location='India', stipend='INR 8500')
    jobs = [dict(base, link='https://example.com/' + str(i), description=d)
            for i, d in enumerate(['Python, Docker, AWS', 'Python', 'Python. Are from Bangalore only.',
                                   'Python. Must reside in Pune.', 'Python and SQL', 'Python'])]
    jobs[1]['location'] = 'Remote'
    jobs[-1]['stipend'] = 'Unpaid'
    with patch.object(website.ScoutScraper, '_scrape_remoteok', return_value=(jobs, 'OK')), \
         patch.object(website.ScoutScraper, '_scrape_remotive', return_value=([], 'OK')), \
         patch.object(website.ScoutScraper, '_scrape_linkedin', return_value=([], 'OK')), \
         patch.object(website.ScoutScraper, '_scrape_internshala', return_value=([], 'OK')), \
         patch.object(website.ScoutScraper, '_scrape_unstop', return_value=([], 'OK')), \
         patch.object(website.ScoutScraper, '_scrape_indeed', return_value=([], 'OK')), \
         patch.object(website, 'fetch_company_jobs', return_value=([], 'OK')), \
         patch.object(website, 'GeminiClient') as llm:
        llm.return_value.ask_json.return_value = {'scores': [{'id': i, 'score': i} for i in range(4)]}
        events = list(website.search_events(website.Search(text=text, role='Intern', location='India')))
    assert {e['job']['link'][-1] for e in events if e['type'] == 'match'} == {'1','4','0'}
    result = events[-1]['result']
    assert result['excluded'] == 2
    assert [job['link'][-1] for job in result['jobs']] == ['1','4','0','5']
    assert all(j['compatibility'] == review_resume(text, j['description'])['compatibility'] for j in result['jobs'])


def test_uncertain_eligibility_stays_visible_and_past_start_window_is_hidden():
    review = website.listing_reviewer('Location - Patna, Bihar\nSkills\nPython')
    for text in ['Work in Bangalore', 'Bangalore preferred', 'Are from India only', 'Must have own bike',
                 'Must live in Pune or be willing to relocate', 'Are from Patna only']:
        assert website._screen(dict(description=text), review)
    assert not website._screen(dict(description="Can start the internship between 1st Jan'20 and 2nd Feb'20"), review)
    assert not website._screen(dict(description='Python', eligibility_text='Are from Bangalore only'), review)
    assert website._screen(dict(description='Are from Bangalore only'), website.listing_reviewer('Skills\nPython'))
    assert not website._screen(dict(description='4. are from Nagercoil only'), review)
    assert not website._screen(dict(description='Are from Coimbatore, Erode, Madurai, Salem only'), review)
    assert website._screen(dict(description='Are from Bangalore, Patna, Pune only'), review)
    assert website._screen(dict(description='Are from Bihar only'), review)


def test_remote_stipend_floor_and_compatibility_cutoff():
    from backend.matching import remote_monthly_floor
    base = dict(title='Python Intern', location='Work from home', location_status='confirmed',
                stipend='₹ 15,000 - 27,000 /month', compatibility=76, pay_rank=2)
    assert remote_monthly_floor(base) == 15000
    for change in [dict(compatibility=69), dict(location='Hybrid / Remote'),
                   dict(location_status='unverified'), dict(stipend='₹ 50,000 lump sum'),
                   dict(stipend='Up to ₹ 50,000 /month'), dict(stipend='₹ 30,000 /month + incentives')]:
        assert remote_monthly_floor({**base, **change}) == 0
    jobs = [dict(base, location='Delhi', compatibility=100), base,
            dict(base, stipend='INR 25,000 per month', compatibility=70)]
    for job in jobs:
        job['remote_priority'] = remote_monthly_floor(job)
    assert [j['compatibility'] for j in sorted(jobs, key=website._order, reverse=True)] == [70, 76, 100]


def test_start_date_appears_once_with_separate_criteria():
    start = "can start the internship between 12th Dec'39 and 16th Jan'40"
    job = dict(description='Python internship\n2. ' + start + '\n3. available for 6 months',
               eligibility_text='Who can apply 2. ' + start + ' 3. duration of 6 months')
    assert website._screen(job, website.listing_reviewer('Skills\nPython'))
    assert job['confirm'] == [start, '6 months']
    assert website.review_resume('Skills\nPython', job['eligibility_text'])['eligibility'][0]['detail'] == start
    part_time = start.replace('the internship', 'the part time job/internship')
    assert website.review_resume('Skills\nPython', part_time + ' 3. duration of 6 months')['eligibility'][0]['detail'] == part_time
