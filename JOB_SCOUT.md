# Job Scout setup and deployment

Job Scout uses a static Netlify frontend, a separate Python API and scheduler, Supabase Auth, a persistent PostgreSQL database and an SMTP email provider. Source coverage remains best-effort: some job boards block automated access or return incomplete listings. Matches use shared terms, not a validated relevance score. Gemini-generated resumes must be reviewed for accuracy.

## Local Python

The former `venv` points to a missing Windows Store Python installation. A standalone Python 3.11.9 runtime is installed in `.job-scout-python`. Once pip and dependencies are installed, run:

```powershell
.\.job-scout-python\python.exe -m pip install -r requirements.txt -r requirements-dev.txt
.\.job-scout-python\python.exe -m uvicorn backend.website:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. Configure `.env` as described below. The runtime directory is ignored by Git. Do not rely on the old `venv`.

## Services and configuration

1. Create a Supabase project. Enable email/password sign-in and **Confirm email**; set the Auth Site URL to the final Netlify URL and configure an email provider for confirmation messages. Use the project's URL and **anon/publishable legacy JWT key**, not a service-role key, for `SUPABASE_URL` and `SUPABASE_ANON_KEY`.
2. Provision a persistent PostgreSQL database. Set `JOB_SCOUT_DATABASE_URL` to its connection string. The API creates its two tables and enables row-level security on PostgreSQL; the backend database role must own those tables and have permission to create tables and alter them. Restrict direct database credentials to the API and scheduler. Back up and encrypt the database with the hosting provider. SQLite is only a local default and is not suitable for hosted deployments.
3. Configure a transactional SMTP provider with a verified sending address. Set `SMTP_HOST`, `SMTP_PORT` (STARTTLS, normally 587), `SMTP_USERNAME`, `SMTP_PASSWORD`, and `SMTP_FROM`. The worker sends only to confirmed account emails with alerts explicitly enabled.
4. Set `GEMINI_API_KEY` on the API. Resumes are transmitted to Gemini for analysis and tailoring. The database stores resume text, target role, location, email and alert preferences; it does not store the uploaded PDF.
5. Host this repository's Python API on a persistent backend service. Install `requirements.txt`; start it with `uvicorn backend.website:app --host 0.0.0.0 --port $PORT`. Set the variables above and `ALLOWED_ORIGINS` to the exact HTTPS Netlify origin. The backend needs public HTTPS for the browser, and should have platform-level request rate limits before public use.
6. Schedule exactly **one** worker instance to run `python -m backend.daily_alerts` at `30 3 * * *` UTC (09:00 India time). It needs the same database, Supabase, and SMTP variables as the API. The worker searches for each opted-in profile, emails up to 10 new links with shared resume terms, and records links after successful SMTP acceptance. No email is sent if no matching jobs are available. It can retry failures later the same day; run no overlapping workers. A crash after SMTP accepts a message and before database commit can cause a duplicate. SMTP acceptance is not proof of final delivery.
7. Import the repository on Netlify. `netlify.toml` supplies the build command and publish directory. Set the Netlify build variable `JOB_SCOUT_API_URL` to the backend HTTPS origin, without a trailing slash, then deploy. This value is public; never put secrets in it. Configure Supabase redirect URL and backend `ALLOWED_ORIGINS` using the resulting Netlify URL, then redeploy/restart as needed.

## Verification before inviting users

Confirm email registration and sign-in; save a resume and reload it; enable alerts, run the worker once with a test account and verified sender, and confirm the email arrives; disable alerts and confirm no email is sent. Check another account cannot access the first profile. Also verify the sources and resume tailoring with live credentials. This project does not yet provide password reset, self-service account deletion, automated data retention, or production-grade abuse controls.
