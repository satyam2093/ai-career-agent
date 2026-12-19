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
    'Data visualization': ('data visualization', 'data visualisation', 'data visualizations', 'visualizations', 'visualisations'),
    'Data cleaning': ('data cleaning', 'data cleansing', 'cleaning data', 'clean datasets', 'clean, and organize datasets'),
    'Descriptive statistics': ('descriptive statistics',),
    'Model evaluation': ('model evaluation', 'evaluate models', 'model validation', 'compare model or experiment results', 'evaluation of machine learning'),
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
    'Arduino': ('arduino',), 'ESP32': ('esp32', 'esp-32', 'esp 32'),
    'Embedded systems': ('embedded systems', 'embedded system'),
    'Firmware': ('firmware',), 'Microcontrollers': ('microcontrollers', 'microcontroller', 'mcu'),
    'Sensor integration': ('sensor integration', 'interface sensors', 'interface various sensors'),
    'Hardware testing': ('hardware testing', 'testing hardware'),
    'PCB design': ('pcb design', 'pcb development', 'designing pcb', 'printed circuit board design'),
    'Gerber files': ('gerber files', 'gerber file'), 'Bill of materials': ('bill of materials', 'bom'),
    'Troubleshooting': ('troubleshooting', 'troubleshoot'),
    'C++': ('c++',), 'Raspberry Pi': ('raspberry pi',), 'MQTT': ('mqtt',),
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


_CITIES = ('bangalore|bengaluru|hyderabad|pune|mumbai|bombay|new delhi|delhi|noida|gurgaon|gurugram|'
           'chennai|kolkata|kochi|cochin|ahmedabad|jaipur|patna|bhubaneswar|chandigarh|indore|'
           'coimbatore|mysore|mysuru|thiruvananthapuram|trivandrum|visakhapatnam|lucknow|nagpur|'
           'surat|vadodara|faridabad|ghaziabad|navi mumbai|thane|ranchi|bhopal|kanpur|madurai')
_LOCAL = re.compile(
    rf'\b(?:from|based in|residents of|residing in|located in) (?P<only>{_CITIES}) (?:residents? )?only\b'
    rf'|\b(?:must (?:currently )?(?:live|reside|be based|be located|be residing) in|'
    rf'only (?:candidates|applicants|residents) (?:from|based in|living in|of)) (?P<must>{_CITIES})\b'
    rf'|\b(?P<city>{_CITIES})[- ](?:based )?(?:candidates|residents|applicants) only\b', re.I)


def _eligibility(text, description):
    """Surface stated constraints without guessing availability or personal attributes."""
    results = []
    location = re.search(rf'(?im)^[ \t]*(?:current\s+)?(?:location|city)\s*[:–-]\s*({_CITIES})\b', text)
    city = location[1].strip().casefold() if location else ''
    aliases = {'bengaluru': 'bangalore', 'gurugram': 'gurgaon', 'bombay': 'mumbai',
               'new delhi': 'delhi', 'cochin': 'kochi', 'mysuru': 'mysore', 'trivandrum': 'thiruvananthapuram'}
    def add(label, detail, status='Confirm'):
        results.append({'label': label, 'detail': detail, 'status': status})
    criteria = ' '.join(description.split())
    # Boards often supply an explicit list of towns outside the city dictionary.
    # Avoid treating a country, region, or academic requirement as a city.
    towns = re.search(r'\b(?:are from|candidates from|applicants from) ([a-z][a-z ,/-]{1,280}?) only\b', criteria, re.I)
    targets = {next(g for g in m.groups() if g).casefold() for m in _LOCAL.finditer(criteria)}
    if towns:
        choices = [part.strip().casefold() for part in re.split(r',|/|\b(?:and|or)\b', towns[1], flags=re.I) if part.strip()]
        if choices and all(re.fullmatch(r'[a-z-]+(?: [a-z-]+){0,2}', part) for part in choices):
            targets = set(choices)
    if targets:
        same = aliases.get(city, city) in {aliases.get(target, target) for target in targets}
        flexible = re.search(r'\b(?:relocat\w*|willing to move|or nearby|or surrounding)\b', criteria, re.I)
        alternative = not towns and any(re.search(rf'\b{target}\s*(?:,|/|or\b|and\b)\s*(?:{_CITIES})\b', criteria, re.I) for target in targets)
        region = re.search(r'\b(?:india|indian|state|region|ncr|district|nearby|surrounding|background|college|university|'
                           r'maharashtra|karnataka|bihar|kerala|tamil nadu|telangana|gujarat|punjab|odisha|'
                           r'pradesh|west bengal|rajasthan|haryana|assam|jharkhand|goa|uttarakhand)\b', ' '.join(targets))
        add('Location', ', '.join(sorted(targets)).title() + ' only' + (' · Resume lists ' + city.title() if city else ''),
            'Matches' if same else 'Possible mismatch' if city and not (flexible or alternative or region) else 'Confirm')
    modes = [name for name, pattern in [('Hybrid', r'\bhybrid\b'), ('In office', r'\bin[- ]office\b|\bon[- ]site\b'),
                                        ('Remote', r'\bwork from home\b|\bremote\b')] if re.search(pattern, description, re.I)]
    if modes:
        add('Work arrangement', ' / '.join(modes))
    for label, pattern in [
        ('Start window', r'\b(?:can |must )?start (?:the )?(?:(?:part[ -]time|full[ -]time|work from home) ){0,2}(?:(?:job/internship|internship|job|role) )?(?:between|by|from|on) [^\n.]{3,85}?(?=\s+\d+[.)]\s|[.\n]|$)'),
        ('Time commitment', r'\b(?:full|part)[ -]time\b'),
        ('Duration', r'\b\d+\s*(?:months?|weeks?|days?)\b'),
        ('Transport', r'\bown (?:bike|vehicle|motorcycle|two[- ]wheeler|car)\b'),
        ('Minimum experience', r'\b\d+\+?\s+years? (?:of )?(?:relevant |professional )?experience\b'),
        ('Work authorization', r'\b(?:must be (?:legally )?authorized to work|no visa sponsorship|work permit required)\b[^\n.]{0,60}'),
    ]:
        match = re.search(pattern, description, re.I)
        if match:
            add(label, match[0])
    return results


def _context(text):
    applied, listed = [], []
    section = ''
    for line in text.splitlines():
        key = line.strip().casefold().rstrip(':')
        if key in {'experience', 'employment', 'work experience', 'professional experience', 'projects',
                   'project experience', 'internships', 'personal projects', 'academic projects'}:
            section = 'work'
            continue
        if key in {'skills', 'technical skills', 'skills & interests', 'skills and interests',
                   'education', 'interests', 'certifications', 'languages', 'summary', 'profile', 'training'}:
            section = key
            continue
        if section in {'interests', 'training'} or re.search(
                r'\b(?:interests?|learnt|learned|learning about|currently learning|training (?:in|on)|studying|coursework)\b', line, re.I):
            continue
        listed.append(line)
        if section == 'work' and (re.search(r'\s[—–|]\s', line) or re.search(
                r'\b(?:built|implemented|developed|designed|assisted|created|tested|used|trained|deployed|analyzed|analysed|integrated|maintained|presented|supported|evaluated)\b', line, re.I)):
            applied.append(line)
    return '\n'.join(applied), '\n'.join(listed)


# Expand only resume evidence. A request for a specific board must not turn
# into a second requirement for its general category.
RESUME_ALIASES = {
    'IoT': ('aiot',), 'Artificial intelligence': ('aiot',),
    'Microcontrollers': ('esp32', 'esp-32', 'esp 32', 'atmega328p', 'stm32'),
}


def _resume_aliases(skill):
    return SKILL_ALIASES[skill] + RESUME_ALIASES.get(skill, ())


def _fit(text, description, skills, present, context=None):
    required = re.search(r'(?ims)^[ \t]*(?:skill\(s\) required|required skills|must[- ]have skills|mandatory skills)\s*:?(.*?)(?=^\s*(?:who can apply|other requirements|perks|preferred skills|nice to have|benefits|responsibilities|about the company)\b|\Z)', description)
    required_text = required[1] if required else ''
    applied, listed = context or _context(text)
    rows = []
    for skill in skills:
        aliases = _resume_aliases(skill)
        level = ('Missing' if skill not in present else 'Applied' if _mentions(applied, aliases)
                 else 'Listed' if _mentions(listed, aliases) else 'Learning or interest')
        rows.append({'skill': skill, 'level': level, 'required': bool(_mentions(required_text, SKILL_ALIASES[skill]))})
    def percent(rows, levels):
        total = sum(1 + row['required'] for row in rows)
        earned = sum(1 + row['required'] for row in rows if row['level'] in levels)
        return int(100 * earned / total + 0.5) if total else None
    technical = [row for row in rows if row['skill'] != 'Communication']
    coverage = percent(rows, {'Applied', 'Listed'})
    experience = percent(rows, {'Applied'})
    return {'compatibility': round(.6 * coverage + .4 * experience) if rows else None,
            'technical': percent(technical, {'Applied', 'Listed'}), 'coverage': coverage,
            'experience': experience, 'requirements': rows,
            'eligibility': _eligibility(text, description)}


def _job_skills(description):
    job_text = '\n'.join(' '.join(line.split()) for line in clean(description).splitlines())
    return [skill for skill, aliases in SKILL_ALIASES.items()
            if any(alias in job_text for alias in aliases) and _mentions(job_text, aliases)]


def listing_reviewer(text):
    """Reuse only within one search. Never put personal matches into public feed caches."""
    context = _context(text)
    mentions = {}
    def review(description):
        skills = _job_skills(description)
        for skill in skills:
            if skill not in mentions:
                mentions[skill] = bool(_mentions(text, _resume_aliases(skill)))
        return _fit(text, description, skills, [s for s in skills if mentions[s]], context)
    return review


def review_resume(text, description=''):
    lines = [line.strip() for line in text.splitlines()]
    normalized = [re.sub(r'\s+', ' ', line).rstrip(':').casefold() for line in lines]
    section_groups = {
        'Education': {'education', 'academic background', 'qualifications'},
        'Skills': {'skills', 'technical skills', 'skills & interests', 'skills and interests'},
        'Experience or projects': {'experience', 'work experience', 'professional experience', 'employment', 'projects', 'project experience', 'internships'},
    }
    has_email = bool(re.search(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}', text))
    phones = re.findall(r'(?<!\w)\+?\d[\d ()-]{7,}\d(?!\w)', text)
    has_phone = any(10 <= len(re.sub(r'\D', '', phone)) <= 15 for phone in phones)
    headings = set().union(*section_groups.values())
    nonempty = [s for s in normalized if s]
    populated = {a for a, b in zip(nonempty, nonempty[1:]) if b not in headings}
    found = {label: bool(populated & variants) for label, variants in section_groups.items()}
    word_count = len(re.findall(r'\b\w+\b', text))
    has_bullets = bool(re.search(r'(?m)^\s*[•◦▪‣*\-]\s*\w', text))
    checks = [
        {'label': 'Email address', 'points': 15, 'passed': has_email, 'tip': 'Add an email address you check regularly.'},
        {'label': 'Phone number', 'points': 10, 'passed': has_phone, 'tip': 'Add a phone number if you are comfortable sharing it.'},
        *[{'label': label + ' section', 'points': 15, 'passed': passed,
           'tip': 'Use a clear ' + label.lower() + ' heading for relevant information you already have.'}
          for label, passed in found.items()],
        {'label': 'Resume length', 'points': 10, 'passed': 100 <= word_count <= 1000,
         'tip': 'Review the length: a concise resume often contains about 100–1,000 words.'},
        {'label': 'Readable extracted text', 'points': 10, 'passed': not re.search(r'[\ufffd\x00]|\(cid:\d+\)|\S{160}', text),
         'tip': 'Check for broken characters and unusually long unbroken text in your PDF export.'},
        {'label': 'Bullet points', 'points': 10, 'passed': has_bullets,
         'tip': 'Use simple bullet points for achievements and responsibilities, where appropriate.'},
    ]
    job_skills = _job_skills(description)
    evidence = {skill: _mentions(text, _resume_aliases(skill)) for skill in job_skills}
    present = [skill for skill in job_skills if evidence[skill]]
    missing = [skill for skill in job_skills if not evidence[skill]]
    suggestions = []
    if 'Communication' in missing:
        suggestions.append('If you presented a project or explained findings, name the audience and what you communicated. Skip this if you did not do it.')
    if 'Descriptive statistics' in missing:
        suggestions.append('If you summarized a dataset, mention the measures you used, such as averages or percentiles, in that project.')
    for skill in present:
        if all(re.search(r'\b(?:interests?|learnt|learned|learning about|training (?:in|on))\b', line, re.I) for line in evidence[skill]):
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
            **_fit(text, description, job_skills, present),
            'word_count': word_count, 'job_supplied': bool(description.strip()),
            'matched_terms': present, 'missing_terms': missing,
            'skill_evidence': [{'skill': skill, 'resume_evidence': evidence[skill][:2]} for skill in present],
            'related_evidence': related[:2], 'suggestions': suggestions,
            'formatted_resume': '\n'.join(formatted).strip()}
