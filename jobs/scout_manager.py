from __future__ import annotations

import os
import json
import logging
import re
from pathlib import Path
from typing import List, Dict, Any

from agent.llm.gemini_client import GeminiClient
from jobs.scout_scraper import ScoutScraper
from config import PROJECT_ROOT

logger = logging.getLogger(__name__)

CONFIG_PATH = PROJECT_ROOT / "config" / "scout_config.json"
HISTORY_PATH = PROJECT_ROOT / "data" / "scout_history.json"

class ScoutManager:
    def __init__(self):
        self.llm = GeminiClient()
        self.scraper = ScoutScraper()
        self.config = self._load_config()
        self.history = self._load_history()

    def _load_config(self) -> Dict[str, Any]:
        if not CONFIG_PATH.exists():
            logger.error("Scout config not found at %s", CONFIG_PATH)
            return {}
        try:
            with CONFIG_PATH.open("r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.exception("Failed to load scout config: %s", e)
            return {}

    def _load_history(self) -> List[str]:
        if not HISTORY_PATH.exists():
            return []
        try:
            with HISTORY_PATH.open("r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.warning("Failed to load search history: %s", e)
            return []

    def _save_history(self, new_links: List[str]) -> None:
        self.history.extend(new_links)
        # Keep history capped at 1000 items to avoid infinite growth
        self.history = self.history[-1000:]
        try:
            HISTORY_PATH.parent.mkdir(exist_ok=True)
            with HISTORY_PATH.open("w", encoding="utf-8") as f:
                json.dump(self.history, f, indent=2)
        except Exception as e:
            logger.exception("Failed to save search history: %s", e)

    def run_scout_job(self) -> Dict[str, Any]:
        """
        Runs the daily job-scout task.
        Returns:
            Dict containing:
                "summary": str (e.g. "Found X new matching jobs today across Y sites")
                "grouped_jobs": Dict[site_name, List[Dict]]
                "site_statuses": Dict[site_name, str]
        """
        if not self.config:
            return {"error": "Scout config is empty or not found."}

        roles = self.config.get("roles", [])
        raw_locations = self.config.get("locations", [])
        resume = self.config.get("resume", "")
        sites = [
            "unstop",
            "linkedin",
            "wellfound",
            "internshala",
            "naukri",
            "indeed",
            "glassdoor"
        ]

        # Normalize and filter target locations to Patna, India, Remote
        locations = []
        for loc in raw_locations:
            loc_clean = loc.strip().lower()
            if loc_clean in ["remote", "global remote"]:
                if "Remote" not in locations:
                    locations.append("Remote")
            elif loc_clean == "patna":
                if "Patna" not in locations:
                    locations.append("Patna")
            elif loc_clean == "india":
                if "India" not in locations:
                    locations.append("India")
            else:
                loc_title = loc.strip().title()
                if loc_title not in locations:
                    locations.append(loc_title)

        site_statuses = {}
        scraped_jobs = []

        # Step 1: Scrape all sites for all keywords/roles, using normalized location search to reduce redundant HTTP requests
        for site in sites:
            site_jobs = []
            status_list = []
            seen_queries = set()
            
            for role in roles:
                for loc in locations:
                    loc_norm = loc.lower().strip()
                    
                    # Deduplicate queries for sites that ignore locations or treat India/Patna identically
                    query_loc = loc_norm
                    if site in ["unstop", "wellfound"]:
                        query_loc = "any"
                    elif site == "internshala":
                        query_loc = "remote" if loc_norm == "remote" else "any"
                    
                    query_key = (role.lower(), query_loc)
                    if query_key in seen_queries:
                        continue
                    seen_queries.add(query_key)

                    logger.info("Scouting %s for role: '%s' in location: '%s'", site, role, loc)
                    # Scrape
                    jobs, status = self.scraper.scrape_site(site, role, loc)
                    if jobs:
                        site_jobs.extend(jobs)
                    status_list.append(status)
            
            # De-duplicate raw results within this run by link
            seen_links = set()
            unique_site_jobs = []
            for j in site_jobs:
                link = j.get("link", "")
                if link not in seen_links:
                    seen_links.add(link)
                    unique_site_jobs.append(j)

            scraped_jobs.extend(unique_site_jobs)
            
            # Resolve overall site status (if any search succeeded, it's OK)
            if any(st == "OK" for st in status_list):
                site_statuses[site] = "OK"
            elif any("Fallback" in st for st in status_list):
                # Fetch first fallback message
                fallback_msg = next((st for st in status_list if "Fallback" in st), "Fallback")
                site_statuses[site] = fallback_msg
            else:
                # Store the most common status message
                site_statuses[site] = status_list[0] if status_list else "Unknown"

        logger.info("Total scraped jobs before filtering/scoring: %d", len(scraped_jobs))

        # Step 2: Filter by deduplication against history
        new_jobs = []
        for job in scraped_jobs:
            link = job.get("link", "")
            if link and link not in self.history:
                new_jobs.append(job)

        logger.info("Total new unique jobs to score: %d", len(new_jobs))

        # Step 3: Score each new job against the resume using Gemini in batches of 10
        scored_jobs = []
        new_history_links = []

        batch_size = 10
        for i in range(0, len(new_jobs), batch_size):
            batch = new_jobs[i:i + batch_size]
            logger.info("Scoring batch of %d jobs using Gemini...", len(batch))
            scored_batch = self._score_jobs_batch_with_gemini(batch, resume)
            
            for job in scored_batch:
                score = job.get("score", 0)
                if score >= 60:
                    scored_jobs.append(job)
                
                # Track as seen so we don't send it again, even if it scored < 60
                if job.get("link"):
                    new_history_links.append(job["link"])

        # Save history
        if new_history_links:
            self._save_history(new_history_links)

        # Step 4: Group, sort, and cap results (max 5 per site, max 15 total)
        grouped_jobs = {}
        for job in scored_jobs:
            site = job.get("source", "unknown").lower()
            if site not in grouped_jobs:
                grouped_jobs[site] = []
            grouped_jobs[site].append(job)

        capped_scored_jobs = []
        for site in grouped_jobs:
            # Sort jobs in site group by score descending
            grouped_jobs[site].sort(key=lambda x: x.get("score", 0), reverse=True)
            # Take top 5 for this site
            capped_site_jobs = grouped_jobs[site][:5]
            capped_scored_jobs.extend(capped_site_jobs)
            grouped_jobs[site] = capped_site_jobs

        # Sort all capped jobs by score descending and take top 15 total
        capped_scored_jobs.sort(key=lambda x: x.get("score", 0), reverse=True)
        final_jobs = capped_scored_jobs[:15]

        # Re-group the final top 15 jobs by site for display
        final_grouped_jobs = {}
        for job in final_jobs:
            site = job.get("source", "unknown").lower()
            if site not in final_grouped_jobs:
                final_grouped_jobs[site] = []
            final_grouped_jobs[site].append(job)

        total_matching = len(final_jobs)
        total_sites = len(final_grouped_jobs)
        summary = f"Found {total_matching} new matching jobs today across {total_sites} sites."

        return {
            "summary": summary,
            "grouped_jobs": final_grouped_jobs,
            "site_statuses": site_statuses
        }

    def _score_jobs_batch_with_gemini(self, batch: List[Dict[str, Any]], resume: str) -> List[Dict[str, Any]]:
        """
        Uses Gemini to score a batch of jobs in a single request.
        """
        jobs_input = []
        for idx, job in enumerate(batch):
            jobs_input.append({
                "index": idx,
                "title": job.get("title"),
                "company": job.get("company"),
                "location": job.get("location"),
                "salary": job.get("salary"),
                "description": job.get("description", "")[:300]  # truncate to save tokens
            })

        prompt = f"""
You are a senior technical recruiter. Score each of these {len(batch)} job postings (0 to 100) against the candidate's resume and constraints.

CANDIDATE RESUME:
{resume}

CANDIDATE TARGET CRITERIA:
- Target Locations: India, Remote, Global Remote, Patna
- Target Roles: Data Analyst, Data Scientist, ML Engineer, Developer
- Target Experience: Fresher, 0-2 years (up to 3 years for Analyst roles)

SPECIFIC MATCHING RULES:
1. Analyst Roles: If it is an Analyst role (e.g. Data Analyst, Business Analyst, etc.), experience required must be 0-3 years, and it must require at least one key programming/analytical language from: Python, Java, SQL, Pandas, NumPy, Matplotlib, Linear Regression, Decision Tree, MongoDB.
2. Other Roles: For other target roles, the job must match at least 2 out of 3 core boxes:
   a. Target Role Match (Data Scientist, ML Engineer, Developer)
   b. Target Location Match (Patna, India, Remote)
   c. Target Experience Match (0-2 years / Fresher)

JOB POSTINGS TO EVALUATE:
{json.dumps(jobs_input, indent=2)}

Based on the rules:
- Determine which matching rule applies to each job.
- Score each job strictly from 0 to 100.
- Provide a brief, one-line explanation summarizing the match for each job.

Return ONLY a valid JSON array of objects. Do not include markdown formatting or code blocks.
Format:
[
  {{
    "index": <integer index of job>,
    "score": <integer from 0 to 100>,
    "explanation": "<short one-line reason>"
  }},
  ...
]
"""
        try:
            results = self.llm.ask_json(prompt)
            if isinstance(results, list):
                # Map back to the original jobs
                scored_batch = []
                # Create a map for index lookup
                results_map = {res.get("index"): res for res in results if isinstance(res, dict) and "index" in res}
                for idx, job in enumerate(batch):
                    job_copy = dict(job)
                    res = results_map.get(idx)
                    if res:
                        job_copy["score"] = res.get("score", 0)
                        job_copy["why_matches"] = res.get("explanation", "Evaluated in batch.")
                    else:
                        job_copy["score"] = 0
                        job_copy["why_matches"] = "No batch scoring response returned."
                    scored_batch.append(job_copy)
                return scored_batch
        except Exception as e:
            logger.exception("Batch scoring failed: %s. Falling back to local python scoring.", e)

        # Fallback to local Python heuristics instead of individual Gemini calls to prevent loop/rate limits
        return self._score_jobs_locally(batch)

    def _score_jobs_locally(self, batch: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Fallback scoring heuristic when Gemini API is rate-limited or exhausted.
        """
        scored_batch = []
        target_roles = [r.lower() for r in self.config.get("roles", [])]
        target_locations = [l.lower() for l in self.config.get("locations", [])]
        skills = [s.lower() for s in self.config.get("skills", [])]
        
        senior_title_keywords = [
            "senior", "sr.", "sr ", "lead", "principal", "manager", "head", "architect", 
            "vp", "president", "director", "expert", "specialist"
        ]
        
        for job in batch:
            job_copy = dict(job)
            title = job.get("title", "").lower()
            loc = job.get("location", "").lower()
            desc = job.get("description", "").lower()
            
            # Check experience requirements by parsing text patterns like "3+ years", "3-5 years" in description/title
            experience_match = re.search(r'(\d+)\s*(?:-|to|\+)\s*(?:\d*)\s*years?', desc + " " + title)
            required_experience_years = 0
            if experience_match:
                try:
                    required_experience_years = int(experience_match.group(1))
                except ValueError:
                    pass
            
            is_senior_title = any(kw in title for kw in senior_title_keywords)
            # Senior if required experience is > 2 years (or title says senior)
            is_senior = is_senior_title or (required_experience_years > 2)
            
            # Check skill matches
            matching_skills = [skill for skill in skills if skill in title or skill in desc]
            has_matching_skill = len(matching_skills) > 0
            
            # 1. Analyst Roles Rule
            is_analyst_role = "analyst" in title or "analyst" in desc
            
            score = 0
            explanation = ""
            
            if is_analyst_role:
                # Analyst roles can have up to 3 years experience
                is_analyst_senior = is_senior_title or (required_experience_years > 3)
                if is_analyst_senior:
                    score = 40
                    explanation = f"[Filtered] Analyst role requiring too much experience ({required_experience_years} years)."
                elif has_matching_skill:
                    # Give bonus score based on number of matching skills
                    skill_bonus = min(15, len(matching_skills) * 3)
                    score = 80 + skill_bonus
                    explanation = f"[Local Match] Analyst role matching skills: {', '.join(matching_skills[:3])}."
                else:
                    score = 50
                    explanation = "[Filtered] Analyst role but no matching programming/analytical languages or skills found."
            else:
                # 2. Other Roles Rule: Matches at least 2 out of 3 boxes
                # Box A: Target Role Match
                role_match = any(role in title for role in target_roles)
                # Box B: Location Match
                loc_match = any(loc_val in loc or loc_val in desc for loc_val in target_locations)
                # Box C: Experience Match
                exp_match = not is_senior
                
                boxes_matched = sum([role_match, loc_match, exp_match])
                if boxes_matched >= 2:
                    # Give extra score if they have matching skills
                    if role_match and loc_match and exp_match:
                        score = 80 + (10 if has_matching_skill else 0)
                        explanation = f"[Local Match] Matches all 3/3 criteria (Role, Loc, Exp). Skills: {', '.join(matching_skills[:3]) or 'None'}."
                    else:
                        score = 70
                        explanation = f"[Local Match] Matches {boxes_matched}/3 criteria (Role={role_match}, Loc={loc_match}, Exp={exp_match})."
                else:
                    score = 40
                    explanation = f"[Filtered] Matches only {boxes_matched}/3 criteria."
            
            job_copy["score"] = score
            job_copy["why_matches"] = explanation
            scored_batch.append(job_copy)
            
        return scored_batch

    def _score_job_with_gemini(self, job: Dict[str, Any], resume: str) -> Dict[str, Any]:
        """
        Uses Gemini to score a single job posting 0-100 against resume and criteria.
        """
        prompt = f"""
You are a senior technical recruiter. Score this job posting (0 to 100) against the candidate's resume and constraints.

CANDIDATE RESUME:
{resume}

CANDIDATE TARGET CRITERIA:
- Target Locations: India, Remote, Global Remote, Patna
- Target Roles: Data Analyst, Data Scientist, ML Engineer, Developer
- Target Experience: Fresher, 0-2 years (up to 3 years for Analyst roles)

SPECIFIC MATCHING RULES:
1. Analyst Roles: If it is an Analyst role (e.g. Data Analyst, Business Analyst, etc.), experience required must be 0-3 years, and it must require at least one key programming/analytical language from: Python, Java, SQL, Pandas, NumPy, Matplotlib, Linear Regression, Decision Tree, MongoDB.
2. Other Roles: For other target roles, the job must match at least 2 out of 3 core boxes:
   a. Target Role Match (Data Scientist, ML Engineer, Developer)
   b. Target Location Match (Patna, India, Remote)
   c. Target Experience Match (0-2 years / Fresher)

JOB POSTING:
Title: {job.get('title')}
Company: {job.get('company')}
Location: {job.get('location')}
Salary: {job.get('salary')}
Description: {job.get('description')}

Based on the rules:
- First determine which matching rule applies (Analyst rule vs. Other Roles rule).
- Evaluate alignment strictly. Give a high score (80-100) if it is a strong match. Give moderate (60-79) if acceptable/partial. Give low (<60) if it violates rules or is a poor match.
- Provide a brief, one-line explanation summarizing the match, noting experience/skills/location overlap.

Return ONLY a valid JSON object. Do not include markdown formatting or code blocks.
Format:
{{
  "score": <integer from 0 to 100>,
  "explanation": "<short one-line reason>"
}}
"""
        try:
            result = self.llm.ask_json(prompt)
            if isinstance(result, dict) and "score" in result:
                return result
        except Exception as e:
            logger.exception("Failed to score job using Gemini: %s", e)

        return {"score": 0, "explanation": "Failed to evaluate."}
