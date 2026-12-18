"""Transparent resume checks; scores are guidance, not an ATS prediction."""
import re

from backend.matching import clean

# Only identifiable skills or tools: broad words such as "engineering" and
# "software" are deliberately excluded. A mention does not establish mastery.
SKILL_ALIASES = {
    'Python': ('python',), 'SQL': ('sql',), 'Java': ('java',),
    'JavaScript': ('javascript', 'java script'), 'React': ('react', 'react.js', 'reactjs'),
    'MongoDB': ('mongodb', 'mongo db'), 'Machine learning': ('machine learning', 'machine-learning', 'ml'),
    'Artificial intelligence': ('artificial intelligence', 'ai'),
    'Communication': ('effective communication', 'communication skills', 'written communication', 'verbal communication'),
    'Data visualization': ('data visualization', 'data visualisation', 'data visualizations'),
    'Data cleaning': ('data cleaning', 'data cleansing', 'cleaning data', 'clean datasets'),
    'Descriptive statistics': ('descriptive statistics',),
    'Model evaluation': ('model evaluation', 'evaluate models', 'model validation'),
    'Matplotlib': ('matplotlib',), 'Seaborn': ('seaborn',),
    'Node.js': ('node.js', 'nodejs'), 'TypeScript': ('typescript',),
    'Docker': ('docker',), 'AWS': ('aws', 'amazon web services'),
    'PostgreSQL': ('postgresql', 'postgres'), 'MySQL': ('mysql',),
    'Deep learning': ('deep learning',), 'Data science': ('data science',),
    'Data analysis': ('data analysis', 'data analytics'),
    'Computer vision': ('computer vision',), 'NLP': ('nlp', 'natural language processing'),
    'Power BI': ('power bi', 'powerbi'), 'Tableau': ('tableau',),
    'Excel': ('excel',), 'pandas': ('pandas',), 'NumPy': ('numpy',),
    'scikit-learn': ('scikit-learn', 'scikit learn', 'sklearn'),
    'Git': ('git',), 'GitHub': ('github',), 'Jupyter': ('jupyter', 'jupyter notebooks', 'jupyter notebook'),
    'BigQuery': ('bigquery', 'big query'), 'Google Cloud Platform': ('google cloud platform', 'google cloud', 'gcp'),
    'dbt': ('dbt',), 'Airflow': ('airflow', 'apache airflow'),
    'Spark': ('spark', 'apache spark', 'pyspark'), 'Databricks': ('databricks',),
    'Looker': ('looker',), 'ETL': ('etl', 'elt'), 'Data pipelines': ('data pipelines', 'data pipeline'),
    'TensorFlow': ('tensorflow',), 'PyTorch': ('pytorch',), 'YOLOv8': ('yolov8',),
    'Streamlit': ('streamlit',), 'IoT': ('iot', 'internet of things'),
    'HTML': ('html',), 'CSS': ('css',),
}


def _mentions(text, aliases):
    """Return short lines with literal or known alias matches; do not infer skill level."""
    hits = []
    for line in text.splitlines():
        line = re.sub(r'\s+', ' ', line).strip()
        lowered = re.sub(r'https?://\S+|\S+@\S+|\b[\w-]+\.ai\b', lambda m: ' ' * len(m[0]), line.casefold())
        for alias in sorted(aliases, key=len, reverse=True):
            match = re.search(r'(?<![\w])' + re.escape(alias) + r'(?![\w])', lowered)
            if not match:
                continue
            if re.match(r'\s+(?:is\s+)?(?:not required|not needed|unnecessary)\b', lowered[match.end():]):
                continue
            # Avoid treating an explicit absence of a skill as evidence of it.
            prefix = lowered[max(0, match.start() - 55):match.start()]
            if re.search(r'\b(?:no|without|lack(?:ing)?|not|never)\s+(?:(?:prior|previous|professional|working|any)\s+)*(?:experience\s+(?:with|in|of)\s+|knowledge\s+of\s+|familiarity\s+with\s+)?$', prefix):
                continue
            start, end = max(0, match.start() - 80), min(len(line), match.end() + 100)
            hits.append(('…' if start else '') + line[start:end] + ('…' if end < len(line) else ''))
            break
    return list(dict.fromkeys(hits))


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
    job_text = clean(description)
    job_skills = [skill for skill, aliases in SKILL_ALIASES.items() if _mentions(job_text, aliases)] if description.strip() else []
    evidence = {skill: _mentions(text, SKILL_ALIASES[skill]) for skill in job_skills}
    present = [skill for skill in job_skills if evidence[skill]]
    missing = [skill for skill in job_skills if not evidence[skill]]
    suggestions = []
    if 'Communication' in missing:
        suggestions.append('If you presented a project or explained findings, name the audience and what you communicated. Skip this if you did not do it.')
    if 'Descriptive statistics' in missing:
        suggestions.append('If you summarized a dataset, mention the measures you used, such as averages or percentiles, in that project.')
    for skill in present:
        if all(re.search(r'\b(?:interests?|learnt|learning about|training on)\b', line, re.I) for line in evidence[skill]):
            suggestions.append(f'{skill} appears in an interest or learning context. Keep that distinction unless you have a specific project to demonstrate it.')
    if present:
        suggestions.append('For this job, consider moving these existing mentions nearer the top: ' + ', '.join(present[:8]) + '. Keep the original context and level, including learning or training.')
    related = []
    if 'Data analysis' in missing:
        related = _mentions(text, ('analytics', 'analysis'))
        if related:
            suggestions.append('Data analysis is not named exactly; review your related analytics or analysis wording. Describe what you actually did if it supports the job requirement.')
    if missing:
        suggestions.append('Review terms not found in your resume: ' + ', '.join(missing[:12]) + '. Add a term only if you can truthfully support it; absence from the text is not proof you lack it.')
    if job_skills:
        suggestions.append('Review the full job description for eligibility, required versus preferred qualifications, and requirements outside this limited skill list.')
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
            'compatibility': round(100 * len(present) / len(job_skills)) if job_skills else None,
            'word_count': word_count, 'job_supplied': bool(description.strip()),
            'matched_terms': present, 'missing_terms': missing,
            'skill_evidence': [{'skill': skill, 'resume_evidence': evidence[skill][:2]} for skill in present],
            'related_evidence': related[:2], 'suggestions': suggestions,
            'formatted_resume': '\n'.join(formatted).strip()}
