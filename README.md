# Hermes Career OS

Hermes Career OS is a production-grade AI career operating system built with Python, Telegram, Gemini AI, SQLAlchemy, and FastAPI. It helps users analyze resumes, discover matching jobs, generate application materials, and get career guidance.

## Features

- **Resume Analysis**: Extract skills, experience, and ATS score using Gemini
- **Job Matching**: Search RemoteOK and aggregate job results
- **Job Ranking**: Rank jobs against candidate resume using AI
- **Email Generation**: Generate application emails and cover letters
- **Career Advice**: Get personalized career guidance from Hermes AI
- **Telegram Bot**: Full interactive bot interface
- **FastAPI Backend**: REST API for programmatic access
- **Persistence**: SQLite database (PostgreSQL ready)
- **Logging**: Production-ready structured logging
- **Type Safety**: Full type hints throughout

## Architecture

```
Telegram Bot / FastAPI Backend
    ↓
Hermes Orchestrator (Agent)
    ↓
Planner (Intent Classification)
    ↓
Tool Registry
    ↓
Tools (Resume, Jobs, Email, Interview, etc.)
    ↓
Gemini + Scrapers + Database
```

## Setup

1. Clone or extract the project
2. Copy `.env.example` to `.env` and fill in your tokens:
   ```bash
   cp .env.example .env
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Run

### Telegram Bot
```bash
python main.py
```

### FastAPI Backend
```bash
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

### API Health Check
```bash
curl http://127.0.0.1:8000/health
```

## API Endpoints

- `GET /health` - Health check
- `POST /resume/analyze` - Analyze resume
- `POST /chat` - Chat with Hermes
- `POST /career/advice` - Get career advice
- `POST /jobs/search` - Search jobs by skills
- `POST /jobs/rank` - Rank jobs against resume

## Project Structure

```
ai-career-agent/
├── agent/              # Core AI agent (Hermes)
│   ├── hermes.py       # Main orchestrator
│   ├── planner.py      # Intent classification
│   ├── memory.py       # Memory management
│   ├── tool_registry.py# Tool registry
│   ├── llm/            # LLM client (Gemini)
│   └── tools/          # Tool implementations
├── backend/            # FastAPI server
├── bot/                # Telegram bot handlers
├── database/           # SQLAlchemy models & CRUD
├── jobs/               # Job scrapers & ranker
├── resume/             # Resume parsing
├── emails/             # Email generation
├── frontend/           # Static HTML dashboard
├── config.py           # Configuration
├── main.py             # Bot entry point
└── requirements.txt    # Dependencies
```

## Configuration

Set environment variables in `.env`:
- `TELEGRAM_TOKEN` - Telegram bot token (from BotFather)
- `GEMINI_API_KEY` - Google Gemini API key
- `DATABASE_URL` - Database URL (default: sqlite:///users.db)

## Technology Stack

- **Language**: Python 3.11+
- **AI**: Google Gemini Flash
- **Bot**: python-telegram-bot 21.6
- **API**: FastAPI 0.115.0
- **Database**: SQLAlchemy 2.0 + SQLite
- **PDF**: PyMuPDF 1.24.10
- **HTTP**: requests 2.32.3
- **Scheduling**: APScheduler 3.10.4

## Development

All modules are production-ready with:
- Type hints throughout
- Structured logging
- Comprehensive error handling
- SOLID principles
- No TODOs or placeholders

## Future Enhancements

- Real job scrapers (Greenhouse, Lever, Workday, Wellfound, LinkedIn)
- Playwright browser automation for application filling
- React dashboard frontend
- PostgreSQL database migration
- Auth0 authentication
- Application tracking system
- Interview prep tools
- Salary negotiation guidance

## License

MIT
