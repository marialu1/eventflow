"""
Event Validation Service - Automatic checking of event readiness and completion conditions.
"""
from sqlalchemy.orm import Session
from typing import Dict, List
from datetime import datetime
from backend.models import Event, Task, Guest
from sqlalchemy import func


class EventValidator:
    """Service to validate event readiness based on completion conditions."""

    def __init__(self, db: Session):
        self.db = db

    def validate_event(self, event_id: int) -> Dict:
        """
        Validate an event against all completion conditions.

        Returns:
            Dict with validation results including:
            - is_ready: bool
            - status: str
            - checks: list of check results
            - blockers: list of issues preventing readiness
            - warnings: list of non-blocking issues
        """
        event = self.db.query(Event).filter(Event.id == event_id).first()
        if not event:
            return {"error": "Event not found"}

        if not event.validation_enabled:
            return {
                "is_ready": True,
                "status": event.status,
                "validation_enabled": False,
                "message": "Validation is disabled for this event"
            }

        checks = []
        blockers = []
        warnings = []

        # Check 1: Task Completion
        task_check = self._check_task_completion(event)
        checks.append(task_check)
        if not task_check["passed"]:
            if task_check["severity"] == "blocker":
                blockers.append(task_check["message"])
            else:
                warnings.append(task_check["message"])

        # Check 2: Critical Tasks
        critical_check = self._check_critical_tasks(event)
        checks.append(critical_check)
        if not critical_check["passed"]:
            blockers.append(critical_check["message"])

        # Check 3: RSVP Responses
        rsvp_check = self._check_rsvp_responses(event)
        checks.append(rsvp_check)
        if not rsvp_check["passed"]:
            warnings.append(rsvp_check["message"])

        # Check 4: Vendor Confirmations
        vendor_check = self._check_vendor_confirmations(event)
        checks.append(vendor_check)
        if not vendor_check["passed"] and event.require_all_vendors_confirmed:
            blockers.append(vendor_check["message"])
        elif not vendor_check["passed"]:
            warnings.append(vendor_check["message"])

        # Check 5: Task Dependencies
        dependency_check = self._check_task_dependencies(event)
        checks.append(dependency_check)
        if not dependency_check["passed"]:
            blockers.append(dependency_check["message"])

        # Determine overall readiness
        is_ready = len(blockers) == 0

        # Update event last_validated timestamp
        event.last_validated_at = datetime.utcnow()
        self.db.commit()

        return {
            "event_id": event_id,
            "event_name": event.name,
            "is_ready": is_ready,
            "current_status": event.status,
            "suggested_status": "ready" if is_ready else "planning",
            "validation_timestamp": event.last_validated_at.isoformat(),
            "checks": checks,
            "blockers": blockers,
            "warnings": warnings,
            "summary": self._generate_summary(checks, blockers, warnings)
        }

    def _check_task_completion(self, event: Event) -> Dict:
        """Check if minimum task completion percentage is met."""
        total_tasks = self.db.query(func.count(Task.id)).filter(Task.event_id == event.id).scalar()

        if total_tasks == 0:
            return {
                "check": "task_completion",
                "passed": True,
                "severity": "info",
                "message": "No tasks defined yet",
                "details": {"total": 0, "completed": 0, "percentage": 0}
            }

        completed_tasks = self.db.query(func.count(Task.id)).filter(
            Task.event_id == event.id,
            Task.status == "completed"
        ).scalar()

        completion_pct = (completed_tasks / total_tasks) * 100
        passed = completion_pct >= event.min_task_completion_pct

        return {
            "check": "task_completion",
            "passed": passed,
            "severity": "warning" if not passed else "success",
            "message": f"Task completion: {completion_pct:.1f}% (required: {event.min_task_completion_pct}%)",
            "details": {
                "total": total_tasks,
                "completed": completed_tasks,
                "percentage": round(completion_pct, 1),
                "required": event.min_task_completion_pct
            }
        }

    def _check_critical_tasks(self, event: Event) -> Dict:
        """Check if all critical priority tasks are completed."""
        critical_tasks = self.db.query(func.count(Task.id)).filter(
            Task.event_id == event.id,
            Task.priority == "critical"
        ).scalar()

        if critical_tasks == 0:
            return {
                "check": "critical_tasks",
                "passed": True,
                "severity": "info",
                "message": "No critical tasks defined",
                "details": {"total": 0, "completed": 0, "percentage": 100}
            }

        completed_critical = self.db.query(func.count(Task.id)).filter(
            Task.event_id == event.id,
            Task.priority == "critical",
            Task.status == "completed"
        ).scalar()

        completion_pct = (completed_critical / critical_tasks) * 100
        passed = completion_pct >= event.min_critical_tasks_pct

        pending_critical = self.db.query(Task).filter(
            Task.event_id == event.id,
            Task.priority == "critical",
            Task.status != "completed"
        ).all()

        return {
            "check": "critical_tasks",
            "passed": passed,
            "severity": "blocker" if not passed else "success",
            "message": f"Critical tasks: {completion_pct:.1f}% completed (required: {event.min_critical_tasks_pct}%)",
            "details": {
                "total": critical_tasks,
                "completed": completed_critical,
                "pending": [{"id": t.id, "title": t.title} for t in pending_critical],
                "percentage": round(completion_pct, 1),
                "required": event.min_critical_tasks_pct
            }
        }

    def _check_rsvp_responses(self, event: Event) -> Dict:
        """Check if minimum RSVP response rate is met."""
        total_guests = self.db.query(func.count(Guest.id)).filter(Guest.event_id == event.id).scalar()

        if total_guests == 0:
            return {
                "check": "rsvp_responses",
                "passed": True,
                "severity": "info",
                "message": "No guests invited yet",
                "details": {"total": 0, "responded": 0, "percentage": 0}
            }

        responded_guests = self.db.query(func.count(Guest.id)).filter(
            Guest.event_id == event.id,
            Guest.rsvp_status.in_(["confirmed", "declined"])
        ).scalar()

        response_pct = (responded_guests / total_guests) * 100
        passed = response_pct >= event.min_rsvp_response_pct

        pending_count = total_guests - responded_guests

        return {
            "check": "rsvp_responses",
            "passed": passed,
            "severity": "warning" if not passed else "success",
            "message": f"RSVP responses: {response_pct:.1f}% (required: {event.min_rsvp_response_pct}%)",
            "details": {
                "total": total_guests,
                "responded": responded_guests,
                "pending": pending_count,
                "percentage": round(response_pct, 1),
                "required": event.min_rsvp_response_pct
            }
        }

    def _check_vendor_confirmations(self, event: Event) -> Dict:
        """Check vendor booking confirmations."""
        from models import EventVendor

        total_vendors = self.db.query(func.count(EventVendor.id)).filter(
            EventVendor.event_id == event.id
        ).scalar()

        if total_vendors == 0:
            return {
                "check": "vendor_confirmations",
                "passed": not event.require_all_vendors_confirmed,
                "severity": "info",
                "message": "No vendors booked yet",
                "details": {"total": 0, "confirmed": 0, "percentage": 0}
            }

        confirmed_vendors = self.db.query(func.count(EventVendor.id)).filter(
            EventVendor.event_id == event.id,
            EventVendor.status.in_(["confirmed", "booked"])
        ).scalar()

        confirmation_pct = (confirmed_vendors / total_vendors) * 100
        passed = confirmation_pct == 100 if event.require_all_vendors_confirmed else confirmation_pct >= 50

        pending_vendors = self.db.query(EventVendor).filter(
            EventVendor.event_id == event.id,
            EventVendor.status.not_in(["confirmed", "booked"])
        ).all()

        return {
            "check": "vendor_confirmations",
            "passed": passed,
            "severity": "blocker" if event.require_all_vendors_confirmed and not passed else "warning",
            "message": f"Vendor confirmations: {confirmation_pct:.1f}%",
            "details": {
                "total": total_vendors,
                "confirmed": confirmed_vendors,
                "pending": [{"id": v.id, "vendor_id": v.vendor_id, "service": v.service_type} for v in pending_vendors],
                "percentage": round(confirmation_pct, 1)
            }
        }

    def _check_task_dependencies(self, event: Event) -> Dict:
        """Check if all task dependencies are satisfied."""
        tasks_with_deps = self.db.query(Task).filter(
            Task.event_id == event.id,
            Task.depends_on_task_id.isnot(None)
        ).all()

        if not tasks_with_deps:
            return {
                "check": "task_dependencies",
                "passed": True,
                "severity": "success",
                "message": "No task dependencies to check",
                "details": {"tasks_with_dependencies": 0, "blocked_tasks": 0}
            }

        blocked_tasks = []
        for task in tasks_with_deps:
            if task.status != "completed":
                dependency = self.db.query(Task).filter(Task.id == task.depends_on_task_id).first()
                if dependency and dependency.status != "completed":
                    blocked_tasks.append({
                        "id": task.id,
                        "title": task.title,
                        "blocked_by": {
                            "id": dependency.id,
                            "title": dependency.title,
                            "status": dependency.status
                        }
                    })

        passed = len(blocked_tasks) == 0

        return {
            "check": "task_dependencies",
            "passed": passed,
            "severity": "blocker" if not passed else "success",
            "message": f"{len(blocked_tasks)} task(s) blocked by uncompleted dependencies",
            "details": {
                "tasks_with_dependencies": len(tasks_with_deps),
                "blocked_tasks": blocked_tasks
            }
        }

    def _generate_summary(self, checks: List[Dict], blockers: List[str], warnings: List[str]) -> str:
        """Generate human-readable summary of validation results."""
        total_checks = len(checks)
        passed_checks = sum(1 for check in checks if check["passed"])

        if len(blockers) == 0 and len(warnings) == 0:
            return f" Event is ready! All {total_checks} validation checks passed."
        elif len(blockers) > 0:
            return f" Event not ready. {len(blockers)} blocker(s) found: {', '.join(blockers[:2])}"
        else:
            return f" Event has {len(warnings)} warning(s) but no blockers. {passed_checks}/{total_checks} checks passed."


def get_event_validator(db: Session) -> EventValidator:
    """Factory function to create EventValidator instance."""
    return EventValidator(db)
