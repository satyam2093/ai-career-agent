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

INDIA_PLACES = re.compile(r'\b(india|indian|bengaluru|bangalore|hyderabad|pune|mumbai|delhi|noida|gurgaon|gurugram|chennai|kolkata|kochi|cochin|ahmedabad|jaipur|patna|bhubaneswar|chandigarh|indore|coimbatore|mysore|mysuru|thiruvananthapuram|trivandrum|visakhapatnam|goa|odisha|kerala|tamil nadu|karnataka|maharashtra|telangana|uttar pradesh|west bengal|bihar)\b', re.I)

def india_eligible(job):
    """Require location evidence; do not treat a bare Remote or Hybrid as India."""
    loc = clean(job.get('location', ''))
    title = clean(job.get('title', ''))
    description = clean(job.get('description', ''))
    if INDIA_PLACES.search(loc):
        return True
    # A global remote listing must not also state a restriction to a foreign region.
    if re.search(r'\b(worldwide|anywhere in the world|global remote)\b', loc):
        restriction = r'\b(?:must|only|eligible|based|located|residing|resident|hiring)\b.{0,40}\b(?:usa|u\.s\.|united states|canada|europe|uk|united kingdom|portugal|lisbon|australia)\b'
        return not re.search(restriction, description)
    # Work arrangement labels are not locations. A country/city in a posting title
    # or description may identify a different workplace; unknown remains excluded.
    return False

def internship_tier(job, role):
    if not re.search(r'\bintern(?:ship|ships)?\b', role.lower()):
        return 0
    title = clean(job.get('title', ''))
    early = bool(re.search(r'\b(intern(?:ship)?|fresher|graduate|entry.level|trainee|junior)\b', title))
    senior = bool(re.search(r'\b(senior|lead|principal|director|staff|manager|head)\b', title))
    return 0 if senior else 2 if early else 1

def match(job, resume, role, location):
    title = clean(job['title'])
    description = clean(job['description'])
    company = clean(job.get('company', ''))
    if len(company) >= 3:
        description = re.sub(r'(?<![a-z0-9])' + re.escape(company) + r'(?![a-z0-9])', ' ', description)
    content = title + ' ' + description
    resume = clean(resume)
    terms = [skill for skill in SKILLS if contains(resume, skill) and contains(content, skill)]
    role_words = set(re.findall(r'[a-z0-9]+', role.lower())) - GENERIC
    title_words = set(re.findall(r'[a-z0-9]+', title))
    wants_intern = bool(re.search(r'\bintern(?:ship|ships)?\b', role.lower()))
    role_hits = role_words.intersection(title_words)
    if not role_hits and not terms:
        return None
    if wants_intern:
        if re.search(r'\b(senior|lead|principal|director|staff|manager|head)\b', title):
            return None
        if not role_words and re.search(r'\b(finance|accounting|sales|marketing|recruitment|banking)\b', title):
            return None
        # Generic terms alone often occur in company boilerplate, not job duties.
        substantive = set(terms) - {'engineering', 'developer', 'software', 'analytics', 'excel', 'html', 'css'}
        if not role_hits and not substantive:
            return None
    loc = clean(job['location'])
    if location.strip().lower() == 'india' and not india_eligible(job):
        return None
    score = 10 * len(role_hits) + 3 * sum(contains(title, term) for term in terms) + len(terms)
    if wants_intern:
        if re.search(r'\b(intern(?:ship)?|fresher|graduate|entry.level|trainee|junior)\b', title):
            score += 12
        if re.search(r'\b(senior|lead|principal|director|staff|manager)\b', title):
            score -= 15
    return score, terms[:8]
