from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any, Dict

from database.db import SessionLocal
from database.crud import log_event
from database.models import User

logger = logging.getLogger(__name__)


class AnalyticsService:
    @staticmethod
    def track_event(user_id: int, event_type: str, payload: Any = None) -> None:
        """Track an analytics event."""
        db = SessionLocal()
        try:
            log_event(db, user_id, event_type, payload or {})
            logger.info("Event tracked: %s for user %d", event_type, user_id)
        except Exception as exc:
            logger.exception("Failed to track event: %s", exc)
        finally:
            db.close()

    @staticmethod
    def get_user_stats(user_id: int) -> Dict[str, Any]:
        """Get user statistics."""
        db = SessionLocal()
        try:
            user = db.query(User).filter(User.id == user_id).first()
            if not user:
                return {}
            
            return {
                "user_id": user.id,
                "name": user.name,
                "role": user.role or "Not set",
                "skills_count": len([s for s in user.skills.split(",") if s.strip()]) if user.skills else 0,
                "has_resume": bool(user.resume),
                "created_at": user.created_at.isoformat() if user.created_at else None,
                "updated_at": user.updated_at.isoformat() if user.updated_at else None,
            }
        except Exception as exc:
            logger.exception("Failed to get user stats: %s", exc)
            return {}
        finally:
            db.close()

    @staticmethod
    def export_user_data(user_id: int) -> Dict[str, Any]:
        """Export user data as JSON."""
        db = SessionLocal()
        try:
            user = db.query(User).filter(User.id == user_id).first()
            if not user:
                return {"error": "User not found"}
            
            return {
                "id": user.id,
                "name": user.name,
                "role": user.role,
                "skills": user.skills,
                "location": user.location,
                "has_resume": bool(user.resume),
                "created_at": user.created_at.isoformat() if user.created_at else None,
                "updated_at": user.updated_at.isoformat() if user.updated_at else None,
            }
        except Exception as exc:
            logger.exception("Failed to export user data: %s", exc)
            return {"error": str(exc)}
        finally:
            db.close()
