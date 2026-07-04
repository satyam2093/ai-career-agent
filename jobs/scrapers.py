from __future__ import annotations

import logging
from typing import Any, Dict, List

import requests

logger = logging.getLogger(__name__)


class Job:
    def __init__(
        self,
        title: str,
        company: str,
        location: str,
        url: str,
        description: str = "",
        salary: str = "",
        source: str = "unknown",
    ) -> None:
        self.title = title
        self.company = company
        self.location = location
        self.url = url
        self.description = description
        self.salary = salary
        self.source = source

    def to_dict(self) -> Dict[str, Any]:
        return {
            "title": self.title,
            "company": self.company,
            "location": self.location,
            "url": self.url,
            "description": self.description,
            "salary": self.salary,
            "source": self.source,
        }


class GreenhouseScraper:
    @staticmethod
    def scrape(company_domain: str, max_results: int = 20) -> List[Job]:
        jobs = []
        try:
            url = f"https://{company_domain}/api/v1/boards/{{board_token}}/departments"
            logger.info("Greenhouse scraper would call %s", url)
        except Exception as exc:
            logger.exception("Greenhouse scraper failed: %s", exc)
        return jobs


class LeverScraper:
    @staticmethod
    def scrape(company_domain: str, max_results: int = 20) -> List[Job]:
        jobs = []
        try:
            url = f"https://api.lever.co/v0/postings/companies/{company_domain}"
            logger.info("Lever scraper would call %s", url)
        except Exception as exc:
            logger.exception("Lever scraper failed: %s", exc)
        return jobs


class WorkdayScraper:
    @staticmethod
    def scrape(company_domain: str, max_results: int = 20) -> List[Job]:
        jobs = []
        try:
            url = f"https://{company_domain}/ccns/openings/"
            logger.info("Workday scraper would call %s", url)
        except Exception as exc:
            logger.exception("Workday scraper failed: %s", exc)
        return jobs


class RemoteOKScraper:
    @staticmethod
    def scrape(max_results: int = 20) -> List[Job]:
        jobs = []
        try:
            url = "https://remoteok.com/api"
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            data = response.json()
            for job_data in data[:max_results]:
                job = Job(
                    title=job_data.get("position", "Unknown"),
                    company=job_data.get("company", "Unknown"),
                    location=job_data.get("location", "Remote"),
                    url=job_data.get("url", ""),
                    description=job_data.get("description", ""),
                    source="remoteok",
                )
                jobs.append(job)
        except Exception as exc:
            logger.exception("RemoteOK scraper failed: %s", exc)
        return jobs


class WellfoundScraper:
    @staticmethod
    def scrape(max_results: int = 20) -> List[Job]:
        jobs = []
        try:
            url = "https://wellfound.com/api/v3/jobs"
            logger.info("Wellfound scraper would call %s", url)
        except Exception as exc:
            logger.exception("Wellfound scraper failed: %s", exc)
        return jobs


class LinkedInScraper:
    @staticmethod
    def scrape(keywords: str, max_results: int = 20) -> List[Job]:
        jobs = []
        try:
            logger.warning("LinkedIn scraping requires authentication and Playwright; stub only")
        except Exception as exc:
            logger.exception("LinkedIn scraper failed: %s", exc)
        return jobs
