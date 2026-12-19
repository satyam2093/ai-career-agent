"""Conservative, explainable matching for job search and daily alerts."""
import re
from html import unescape
from datetime import datetime
from zoneinfo import ZoneInfo

def expired(job, today=None):
    """Keep unknown dates and the entire closing day in Indian local time."""
    raw = (job.get('deadline') or '').strip().replace("'", ' ').replace('’', ' ')
    raw = ' '.join(raw.split())
    if not raw:
        return False
    for fmt in ('%Y-%m-%d', '%d %b %y', '%d %b %Y', '%d %B %Y'):
        try:
            deadline = datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
        return deadline < (today or datetime.now(ZoneInfo('Asia/Kolkata')).date())
    return False

SKILLS = ('python', 'sql', 'java', 'javascript', 'react', 'mongodb', 'machine learning',
          'deep learning', 'data science', 'data analysis', 'analytics', 'computer vision',
          'nlp', 'power bi', 'tableau', 'excel', 'pandas', 'numpy', 'iot', 'yolov8',
          'html', 'css', 'streamlit', 'software', 'developer', 'engineering')
GENERIC = {'intern', 'internship', 'internships', 'junior', 'entry', 'level', 'fresher', 'remote', 'the', 'and', 'for', 'of', 'a'}

def clean(text):
    return re.sub(r'<[^>]*>', ' ', unescape(text or '')).lower()

def contains(text, phrase):
    return bool(re.search(r'(?<![a-z0-9])' + re.escape(phrase) + r'(?![a-z0-9])', text))

INDIA_PLACES = re.compile(r'\b(india|indian|bengaluru|bangalore|hyderabad|pune|mumbai|delhi|noida|gurgaon|gurugram|chennai|kolkata|kochi|cochin|ahmedabad|jaipur|patna|bhubaneswar|chandigarh|indore|coimbatore|mysore|mysuru|thiruvananthapuram|trivandrum|visakhapatnam|goa|odisha|kerala|tamil nadu|karnataka|maharashtra|telangana|uttar pradesh|west bengal|bihar)\b', re.I)

FOREIGN_PLACES = r'(?:usa|u\.s\.|united states|canada|europe|emea|uk|united kingdom|england|london|portugal|lisbon|australia|sydney|germany|singapore|malaysia|korea|new zealand|austin|texas)'

def india_location(job):
    """Classify location as confirmed, unverified, or outside India."""
    loc = clean(job.get('location', ''))
    title = clean(job.get('title', ''))
    description = clean(job.get('description', '') + ' ' + job.get('eligibility_text', ''))
    if re.search(r'\b(?:india|indian applicants?)\s+(?:is |are )?(?:excluded|ineligible|not supported)|\b(?:cannot|can.t|unable to)\s+(?:hire|accept applications)\s+(?:in|from)\s+india\b', description):
        return 'outside'
    if re.search(r'\b(?:us|u\.s\.|usa|uk|canada|eu|emea)[ -]only\b|\b(?:must|need to) (?:live|reside|be based) in (?:the )?(?:us|uk|eu)\b', loc + ' ' + description):
        return 'outside'
    if re.search(r'\b(?:not eligible|not available|excluding|except|outside)\b.{0,35}\b(?:india|indian)\b|\b(?:india|indian applicants?)\b.{0,35}\b(?:not eligible|excluded|not available)\b', description):
        return 'outside'
    restriction = r'\b(?:must|only|eligible|based|located|residing|resident|hiring|office|locations?)\b.{0,55}\b' + FOREIGN_PLACES + r'\b'
    if re.search(restriction, description):
        return 'outside'
    if re.search(r'\b' + FOREIGN_PLACES + r'\b', loc + ' ' + title) and not INDIA_PLACES.search(loc):
        return 'outside'
    # This value is derived only from the posting's explicit applicant-location
    # field by the trusted-source parser, not from a company's office address.
    if job.get('applicant_location_scope') == 'india':
        return 'confirmed'
    eligibility = clean(job.get('eligibility_text', '')) or description
    if re.search(r'\b(?:open to|accepting|welcoming)\s+(?:applications?|applicants?|candidates?)\s+(?:based in|from|across)\s+india\b|\b(?:anywhere in india|pan[- ]india|must (?:live|reside|be based) in india)\b', eligibility):
        return 'confirmed'
    if re.search(r'\b(?:applicants?|candidates?|residents?)\s+(?:who\s+are\s+)?(?:based|located|residing)\s+in\s+india\b|\b(?:applicants?|candidates?|residents?)\s+(?:from|in)\s+india\s+(?:are\s+)?(?:eligible|may apply|can apply)\b|\b(?:open to|hiring in|eligible locations?\s*:)\s+india\b|\b(?:india|indian)\s+(?:based\s+)?(?:applicants?|candidates?|residents?)\s+(?:are\s+)?(?:eligible|may apply|can apply)\b', eligibility):
        return 'confirmed'
    if INDIA_PLACES.search(loc):
        return 'confirmed'
    if re.search(r'\b(worldwide|anywhere in the world|global remote)\b', loc):
        return 'confirmed'
    return 'unverified'

def india_eligible(job):
    return india_location(job) != 'outside'

def pay_priority(job):
    """Prefer explicit pay, then unknown amounts, then explicitly unpaid roles."""
    pay = clean(job.get('stipend') or job.get('salary') or '').strip()
    if re.search(r'\b(?:unpaid|un-paid|no stipend|voluntary|without stipend)\b|^(?:₹|\$|inr|rs\.?)?\s*0(?:\.00)?(?:\s*/.*)?$', pay):
        return 0
    if re.search(r'\bpaid\b|(?:₹|\$|€|£|\binr\b|\brs\.?|\busd\b)\s*[1-9]', pay):
        return 2
    return 1

def remote_monthly_floor(job):
    """Compare only explicit monthly INR offers for strong, fully remote internships."""
    if (not is_internship(job) or (job.get('compatibility') or 0) < 70
            or job.get('location_status') != 'confirmed'):
        return 0
    location = clean(job.get('location', ''))
    if not re.search(r'\b(?:remote|work from home|wfh)\b', location) or re.search(
            r'\b(?:hybrid|in[- ]office|on[- ]site|not remote)\b', location):
        return 0
    pay = clean(job.get('stipend', '')).replace(',', '').strip()
    if re.search(r'\b(?:up to|upto|performance|commissions?|incentives?|variable)\b', pay):
        return 0
    amount = r'(?:₹|inr\b|rs\.?)\s*'
    match = re.match(amount + r'(\d+)(?:\.00)?(?:\s*[-–—]\s*(?:' + amount +
                     r')?\d+(?:\.00)?)?\s*(?:/\s*(?:month|mo)|per month|monthly)\b', pay)
    return int(match[1]) if match and len(match[1]) <= 8 else 0


def internship_tier(job, role):
    if not re.search(r'\bintern(?:ship|ships)?\b', role.lower()):
        return 0
    title = clean(job.get('title', ''))
    early = bool(re.search(r'\b(intern(?:ship)?|fresher|graduate|entry.level|trainee|junior)\b', title)) or '/internship/' in job.get('link', '').lower()
    senior = bool(re.search(r'\b(senior|lead|principal|director|staff|manager|head)\b', title))
    return 0 if senior else 2 if early else 1

def is_internship(job):
    """Require evidence of an internship, not merely an entry-level job."""
    from urllib.parse import urlparse
    title = clean(job.get('title', ''))
    link = urlparse(job.get('link', ''))
    return bool(re.search(r'\bintern(?:ship)?s?\b', title)) or (
        link.hostname in {'internshala.com', 'www.internshala.com'}
        and link.path.startswith('/internship/detail/'))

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
        if not is_internship(job):
            return None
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
