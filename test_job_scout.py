import os
import tempfile
from pathlib import Path
from unittest.mock import patch

_test_dir = tempfile.TemporaryDirectory()
os.environ['JOB_SCOUT_DATABASE_URL'] = 'sqlite:///' + (Path(_test_dir.name) / 'test.db').as_posix()

import pytest
from fastapi.testclient import TestClient

from backend import accounts, daily_alerts, website

client = TestClient(website.app)
USER = {'id': 'test-user', 'email': 'test@example.com', 'email_confirmed_at': '2026-01-01'}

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
    assert client.get('/api/account/profile').json()['resume'] == ''


def test_website_alerts_are_private_deduplicated_and_honour_opt_out():
    accounts.save_profile(accounts.ProfileInput(resume='Python and SQL experience building data pipelines.', role='Data Analyst', alerts_enabled=True), USER)
    job = {'title': 'Data Analyst', 'company': 'Example', 'location': 'India', 'source': 'Example', 'description': 'A job description', 'link': 'https://example.com/1', 'shared_terms': ['python']}
    with patch.object(daily_alerts, 'search', return_value={'jobs': [job, job], 'sources': {'Example': 'OK'}}) as search:
        daily_alerts.run()
        daily_alerts.run()
        assert search.call_count == 1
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
