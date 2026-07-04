# Deployment Guide

## Local Development

1. **Setup Environment**
   ```bash
   python cli.py setup
   ```

2. **Run Bot**
   ```bash
   python main.py
   ```

3. **Run API**
   ```bash
   python -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
   ```

4. **Run Tests**
   ```bash
   pip install -r requirements-dev.txt
   pytest
   ```

## Docker Deployment

1. **Build Image**
   ```bash
   docker build -t hermes-career-os .
   ```

2. **Run Container**
   ```bash
   docker run -p 8000:8000 \
     -e GEMINI_API_KEY=$GEMINI_API_KEY \
     -v hermes_data:/data \
     hermes-career-os
   ```

3. **Using Docker Compose**
   ```bash
   docker-compose up -d
   ```

## Production Deployment (Linux)

1. **Install systemd service**
   ```bash
   sudo cp hermes.service /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable hermes
   sudo systemctl start hermes
   ```

2. **Check status**
   ```bash
   sudo systemctl status hermes
   sudo journalctl -u hermes -f
   ```

## Environment Variables

Create `.env` file:
```bash
TELEGRAM_TOKEN=your_token_here
GEMINI_API_KEY=your_api_key_here
DATABASE_URL=sqlite:///users.db
DEBUG=false
LOG_LEVEL=INFO
```

## Health Checks

API:
```bash
curl http://localhost:8000/health
```

## Database Backup

```bash
cp users.db users.db.backup
```

## Monitoring

View logs:
```bash
python -c "from logging_config import setup_logging; setup_logging(); import logging; logger = logging.getLogger(); logger.info('Logs configured')"
```

## Scaling

For production:
1. Use PostgreSQL instead of SQLite
2. Deploy API on Gunicorn/Uvicorn with multiple workers
3. Use nginx as reverse proxy
4. Deploy bot separately
5. Use Redis for caching
6. Use monitoring (Prometheus, Grafana)
7. Use error tracking (Sentry)
