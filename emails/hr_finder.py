from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def find_hr_email(company: str) -> list[str]:
    possible_emails = [
        f"hr@{company.lower().replace(' ', '')}.com",
        f"careers@{company.lower().replace(' ', '')}.com",
        f"jobs@{company.lower().replace(' ', '')}.com",
        f"recruiting@{company.lower().replace(' ', '')}.com",
    ]
    return possible_emails


def generate_application_email(name: str, role: str, company: str, skills: str) -> str:
    email = f"""Subject: Application for {role} Position at {company}

Dear Hiring Manager,

I am writing to express my strong interest in the {role} position at {company}.

With my expertise in {skills}, I am confident that I can make a significant contribution to your team.

Key strengths:
- Proven track record in {role} roles
- Expertise in {skills}
- Strong problem-solving and communication abilities
- Commitment to continuous learning and growth

I would welcome the opportunity to discuss how my skills and experience align with your team's needs.

Thank you for considering my application. I look forward to hearing from you.

Best regards,
{name}
"""
    return email


def generate_cover_letter(name: str, role: str, company: str, years_experience: str, achievements: str) -> str:
    letter = f"""Dear Hiring Manager,

I am excited to apply for the {role} position at {company}.

As a dedicated professional with {years_experience} years of experience in this field, I have developed a strong foundation in the key skills required for this role.

Key achievements:
{achievements}

I am particularly drawn to {company} because of your commitment to innovation and excellence. I am confident that my background, skills, and passion make me an excellent fit for your team.

I look forward to the opportunity to discuss how I can contribute to your organization's success.

Sincerely,
{name}
"""
    return letter
