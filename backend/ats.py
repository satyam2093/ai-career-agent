"""Transparent resume checks; scores are guidance, not an ATS prediction."""
import re

from backend.matching import SKILLS, clean, contains


def review_resume(text, description=''):
    lines = [line.strip() for line in text.splitlines()]
    normalized = [re.sub(r'\s+', ' ', line).rstrip(':').casefold() for line in lines]
    section_groups = {
        'Education': {'education', 'academic background', 'qualifications'},
        'Skills': {'skills', 'technical skills', 'skills & interests', 'skills and interests'},
        'Experience or projects': {'experience', 'work experience', 'employment', 'projects', 'project experience'},
    }
    has_email = bool(re.search(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}', text))
    phones = re.findall(r'(?<!\w)\+?\d[\d ()-]{7,}\d(?!\w)', text)
    has_phone = any(10 <= len(re.sub(r'\D', '', phone)) <= 15 for phone in phones)
    found = {label: any(line in variants for line in normalized) for label, variants in section_groups.items()}
    word_count = len(re.findall(r'\b\w+\b', text))
    has_bullets = bool(re.search(r'(?m)^\s*[•◦▪‣*\-]\s*\S?', text))
    checks = [
        {'label': 'Email address', 'points': 15, 'passed': has_email, 'tip': 'Add an email address you check regularly.'},
        {'label': 'Phone number', 'points': 10, 'passed': has_phone, 'tip': 'Add a phone number if you are comfortable sharing it.'},
        *[{'label': label + ' section', 'points': 15, 'passed': passed,
           'tip': 'Use a clear ' + label.lower() + ' heading for relevant information you already have.'}
          for label, passed in found.items()],
        {'label': 'Resume length', 'points': 15, 'passed': 100 <= word_count <= 1000,
         'tip': 'Review the length: a concise resume often contains about 100–1,000 words.'},
        {'label': 'Bullet points', 'points': 15, 'passed': has_bullets,
         'tip': 'Use simple bullet points for achievements and responsibilities, where appropriate.'},
    ]
    job_skills = [skill for skill in SKILLS if contains(clean(description), skill)] if description.strip() else []
    present = [skill for skill in job_skills if contains(clean(text), skill)]
    missing = [skill for skill in job_skills if skill not in present]
    # Normalize whitespace and attach standalone bullet markers without adding claims.
    formatted = []
    for line in lines:
        line = re.sub(r'\s+', ' ', line)
        if not line:
            if formatted and formatted[-1] != '':
                formatted.append('')
        elif formatted and formatted[-1] in {'•', '◦', '▪', '‣', '*', '-'}:
            formatted[-1] += ' ' + line
        else:
            formatted.append(line)
    return {'score': sum(check['points'] for check in checks if check['passed']), 'checks': checks,
            'word_count': word_count, 'job_supplied': bool(description.strip()),
            'matched_terms': present, 'missing_terms': missing,
            'formatted_resume': '\n'.join(formatted).strip()}
