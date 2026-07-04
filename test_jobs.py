from __future__ import annotations

import pytest
from jobs.scrapers import RemoteOKScraper, Job


def test_job_to_dict():
    job = Job(
        title="Senior Engineer",
        company="Tech Corp",
        location="Remote",
        url="https://example.com/job1",
    )
    job_dict = job.to_dict()
    assert job_dict["title"] == "Senior Engineer"
    assert job_dict["company"] == "Tech Corp"
    assert job_dict["location"] == "Remote"


def test_remoteok_scraper():
    scraper = RemoteOKScraper()
    jobs = scraper.scrape(max_results=5)
    assert isinstance(jobs, list)
    # Note: actual jobs depend on API availability
