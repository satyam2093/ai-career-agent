# Job Scout setup and deployment

Job Scout uses a Netlify frontend, a Python API on Render, Supabase Auth and PostgreSQL. Daily matches appear in the signed-in user's website inbox; no email alert provider is needed. Job source coverage is best-effort and matches use shared terms, not a validated relevance score. Review generated resumes for accuracy.

## Local Python

Use the standalone Python runtime rather than the old Windows Store virtual environment:

```powershell
.\.job-scout-python\python.exe -m pip install -r requirements.txt -r requirements-dev.txt
.\.job-scout-python\python.exe -m uvicorn backend.website:app --host 127.0.0.1 --port 8000
```

## Deployment configuration

1. Configure Supabase email/password authentication and set the Auth Site URL to the Netlify site. Supabase's default confirmation email service is restricted; a custom sender is needed for public signups when email confirmation is enabled.
2. Set `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `JOB_SCOUT_DATABASE_URL`, and `GEMINI_API_KEY` on the Python API. The backend creates its tables and enables PostgreSQL row-level security. Resumes are stored as text and sent to Gemini for analysis and tailoring.
3. Start the API with `uvicorn backend.website:app --host 0.0.0.0 --port $PORT`. Set `ALLOWED_ORIGINS` to the exact Netlify origin.
4. Set `JOB_SCOUT_API_URL` on Netlify to the API origin. Set the same strong, private `ALERT_TRIGGER_SECRET` on both Netlify and Render. Redeploy both services after changing their settings. The scheduled Netlify function triggers searches around 09:00 India time and stores up to 10 new matches per opted-in user. Free hosting and source availability mean delivery time and results are not guaranteed.
5. Sign in, save a resume, role and location, and enable daily matches. Check the inbox after a scheduled search. Check account isolation and source availability before inviting users.

This project does not yet provide password reset, self-service account deletion, automated data retention, or production-grade abuse controls.
