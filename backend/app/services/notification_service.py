"""
Persistent In-App Notification service for Engineers and Department Administrators.

Transactional creation methods take an active SQLAlchemy Session so assignment
mutations and notifications commit or roll back atomically.
"""

import logging
import uuid
from datetime import datetime
from typing import Callable, Dict, List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..database import Database
from ..models import Administrator, Notification
from .id_generation_service import IST

logger = logging.getLogger("srams.notifications")

RECIPIENT_ENGINEER = "ENGINEER"
RECIPIENT_ADMIN = "ADMIN"


class NotificationError(Exception):
    status = 500
    code = "NOTIFICATION_ERROR"
    message = "Unable to process notifications right now. Please try again."

    def __init__(self, message: Optional[str] = None):
        super().__init__(message or self.message)
        self.message = message or self.message


class NotificationUnauthorizedError(NotificationError):
    status = 401
    code = "UNAUTHORIZED"
    message = "Your session has expired. Please sign in again."


class NotificationNotFoundError(NotificationError):
    status = 404
    code = "NOT_FOUND"
    message = "Notification was not found."


class NotificationUnavailableError(NotificationError):
    status = 503
    code = "SERVICE_UNAVAILABLE"
    message = "Unable to load notifications right now. Please try again."


class NotificationService:
    def __init__(
        self,
        database: Database,
        clock: Optional[Callable[[], datetime]] = None,
    ):
        self._db = database
        self._clock = clock or (lambda: datetime.now(IST))

    def _now_ist_naive(self) -> datetime:
        current = self._clock()
        aware = current.replace(tzinfo=IST) if current.tzinfo is None else current.astimezone(IST)
        return aware.replace(tzinfo=None)

    def _format_iso(self, dt: Optional[datetime]) -> Optional[str]:
        if dt is None:
            return None
        aware = dt.replace(tzinfo=IST) if dt.tzinfo is None else dt.astimezone(IST)
        return aware.isoformat()

    def _format_display_time(self, dt: Optional[datetime]) -> str:
        if dt is None:
            return ""
        aware = dt.replace(tzinfo=IST) if dt.tzinfo is None else dt.astimezone(IST)
        return aware.strftime("%d %b %Y, %I:%M %p")

    def serialize(self, row: Notification) -> Dict[str, object]:
        return {
            "id": row.notification_id,
            "notification_id": row.notification_id,
            "department_id": row.department_id,
            "recipient_type": row.recipient_type,
            "recipient_id": row.recipient_id,
            "assignment_id": row.assignment_id,
            "related_inspection_id": row.related_inspection_id,
            "notification_type": row.notification_type,
            "title": row.title,
            "message": row.message,
            "action_url": row.action_url,
            "is_read": bool(row.is_read),
            "unread": not bool(row.is_read),
            "created_at": self._format_iso(row.created_at),
            "read_at": self._format_iso(row.read_at),
            "timestamp": self._format_display_time(row.created_at),
        }

    def add_notification(
        self,
        session: Session,
        *,
        department_id: str,
        recipient_type: str,
        recipient_id: str,
        notification_type: str,
        title: str,
        message: str,
        assignment_id: Optional[str] = None,
        related_inspection_id: Optional[str] = None,
        action_url: Optional[str] = None,
    ) -> Notification:
        now_naive = self._now_ist_naive()
        note = Notification(
            notification_id=str(uuid.uuid4()),
            department_id=department_id,
            recipient_type=recipient_type,
            recipient_id=recipient_id,
            assignment_id=assignment_id,
            related_inspection_id=related_inspection_id,
            notification_type=notification_type,
            title=title[:160],
            message=message,
            action_url=action_url,
            is_read=False,
            created_at=now_naive,
        )
        session.add(note)
        return note

    def notify_department_admins_completed(
        self,
        session: Session,
        *,
        department_id: str,
        assignment_id: str,
        inspection_id: str,
        road_id: str,
        road_name: str,
        engineer_name: str,
        deadline_status: str,
    ) -> None:
        admin_ids = session.execute(
            select(Administrator.administration_id).where(
                Administrator.department_id == department_id,
                Administrator.status == "ACTIVE",
            )
        ).scalars().all()
        for admin_id in admin_ids:
            self.add_notification(
                session,
                department_id=department_id,
                recipient_type=RECIPIENT_ADMIN,
                recipient_id=admin_id,
                assignment_id=assignment_id,
                related_inspection_id=inspection_id,
                notification_type="ASSIGNMENT_COMPLETED",
                title="Scheduled Inspection Completed",
                message=(
                    f"{engineer_name} submitted report {inspection_id} for Road ID: {road_id} "
                    f"({road_name}). Status: Completed ({deadline_status})."
                ),
                action_url=f"/admin/inspections?assignment={assignment_id}",
            )

    def _resolve_recipient(
        self, actor_type: str, auth_context: Optional[Dict[str, object]]
    ) -> Tuple[str, str, str]:
        if not isinstance(auth_context, dict):
            raise NotificationUnauthorizedError()
        dept_id = str(auth_context.get("department_id") or "").strip()
        if actor_type == RECIPIENT_ENGINEER:
            rec_id = str(auth_context.get("engineer_id") or "").strip()
        else:
            rec_id = str(auth_context.get("administration_id") or "").strip()
        if not dept_id or not rec_id:
            raise NotificationUnauthorizedError()
        return actor_type, rec_id, dept_id

    def list_notifications(
        self, actor_type: str, auth_context: Optional[Dict[str, object]]
    ) -> Dict[str, object]:
        r_type, rec_id, dept_id = self._resolve_recipient(actor_type, auth_context)
        try:
            with self._db.session() as session:
                rows = session.execute(
                    select(Notification)
                    .where(
                        Notification.recipient_type == r_type,
                        Notification.recipient_id == rec_id,
                        Notification.department_id == dept_id,
                    )
                    .order_by(Notification.created_at.desc(), Notification.id.desc())
                    .limit(100)
                ).scalars().all()
                unread_count = session.execute(
                    select(func.count(Notification.id)).where(
                        Notification.recipient_type == r_type,
                        Notification.recipient_id == rec_id,
                        Notification.department_id == dept_id,
                        Notification.is_read.is_(False),
                    )
                ).scalar_one()
                return {
                    "notifications": [self.serialize(r) for r in rows],
                    "unread_count": int(unread_count or 0),
                }
        except NotificationError:
            raise
        except SQLAlchemyError as exc:
            logger.exception("Failed to list notifications (%s:%s)", r_type, rec_id)
            raise NotificationUnavailableError() from exc

    def mark_read(
        self,
        actor_type: str,
        auth_context: Optional[Dict[str, object]],
        notification_id: str,
    ) -> Dict[str, object]:
        r_type, rec_id, dept_id = self._resolve_recipient(actor_type, auth_context)
        clean_id = (notification_id or "").strip()
        now_naive = self._now_ist_naive()
        try:
            with self._db.session() as session, session.begin():
                row = session.execute(
                    select(Notification).where(
                        Notification.notification_id == clean_id,
                        Notification.recipient_type == r_type,
                        Notification.recipient_id == rec_id,
                        Notification.department_id == dept_id,
                    )
                ).scalar_one_or_none()
                if row is None:
                    raise NotificationNotFoundError()
                if not row.is_read:
                    row.is_read = True
                    row.read_at = now_naive
                    session.flush()
                return self.serialize(row)
        except NotificationError:
            raise
        except SQLAlchemyError as exc:
            logger.exception("Failed to mark notification read (%s)", clean_id)
            raise NotificationUnavailableError() from exc

    def mark_all_read(
        self, actor_type: str, auth_context: Optional[Dict[str, object]]
    ) -> int:
        r_type, rec_id, dept_id = self._resolve_recipient(actor_type, auth_context)
        now_naive = self._now_ist_naive()
        try:
            with self._db.session() as session, session.begin():
                rows = session.execute(
                    select(Notification).where(
                        Notification.recipient_type == r_type,
                        Notification.recipient_id == rec_id,
                        Notification.department_id == dept_id,
                        Notification.is_read.is_(False),
                    )
                ).scalars().all()
                for row in rows:
                    row.is_read = True
                    row.read_at = now_naive
                session.flush()
                return len(rows)
        except NotificationError:
            raise
        except SQLAlchemyError as exc:
            logger.exception("Failed to mark all notifications read (%s:%s)", r_type, rec_id)
            raise NotificationUnavailableError() from exc
