"""Conservative, explainable matching for job search and daily alerts."""
import re
from html import unescape

SKILLS = ('python', 'sql', 'java', 'javascript', 'react', 'mongodb', 'machine learning',
          'deep learning', 'data science', 'data analysis', 'analytics', 'computer vision',
          'nlp', 'power bi', 'tableau', 'excel', 'pandas', 'numpy', 'iot', 'yolov8',
          'html', 'css', 'streamlit', 'software', 'developer', 'engineering')
GENERIC = {'intern', 'internship', 'internships', 'junior', 'entry', 'level', 'fresher', 'remote', 'the', 'and', 'for', 'of', 'a'}

def clean(text):
    return unescape(re.sub(r'<[^>]*>', ' ', text or '')).lower()

def contains(text, phrase):
    return bool(re.search(r'(?<![a-z0-9])' + re.escape(phrase) + r'(?![a-z0-9])', text))

def match(job, resume, role, location):
    title = clean(job['title'])
    content = title + ' ' + clean(job['description'])
    resume = clean(resume)
    terms = [skill for skill in SKILLS if contains(resume, skill) and contains(content, skill)]
    role_words = set(re.findall(r'[a-z0-9]+', role.lower())) - GENERIC
    title_words = set(re.findall(r'[a-z0-9]+', title))
    wants_intern = bool(re.search(r'\bintern(?:ship|ships)?\b', role.lower()))
    role_hits = role_words.intersection(title_words)
    if not role_hits and not terms:
        return None
    loc = clean(job['location'])
    if location.strip().lower() == 'india' and re.search(r'\b(usa|united states|canada|europe|emea|germany|latam|americas)\b', loc) and not re.search(r'\b(india|worldwide|anywhere|global)\b', loc):
        return None
    score = 10 * len(role_hits) + 3 * sum(contains(title, term) for term in terms) + len(terms)
    if wants_intern:
        if re.search(r'\b(intern(?:ship)?|fresher|graduate|entry.level|trainee|junior)\b', title):
            score += 12
        if re.search(r'\b(senior|lead|principal|director|staff|manager)\b', title):
            score -= 15
    return score, terms[:8]
