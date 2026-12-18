"""Task Management API - Comprehensive checklist and planning system."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_, func
from typing import List, Optional
from datetime import datetime, timedelta

from backend import models, schemas
from backend.database import get_db
from backend.telegram_service import get_event_notifier

router = APIRouter(prefix="/tasks", tags=["Task Management"])


# ============================================================================
# TASK CRUD OPERATIONS
# ============================================================================

@router.post("/events/{event_id}/tasks", response_model=schemas.TaskResponse, status_code=201)
def create_task(
    event_id: int,
    task_data: schemas.TaskCreate,
    db: Session = Depends(get_db)
):
    """
    Create a new task for an event.

    Tasks help organize event planning with priorities, deadlines, and dependencies.
    """
    # Verify event exists
    event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    # Verify dependency exists if specified
    if task_data.depends_on_task_id:
        dependency = db.query(models.Task).filter(
            models.Task.id == task_data.depends_on_task_id,
            models.Task.event_id == event_id
        ).first()
        if not dependency:
            raise HTTPException(status_code=404, detail="Dependency task not found")

    # Create task
    new_task = models.Task(
        event_id=event_id,
        **task_data.dict()
    )

    db.add(new_task)
    db.commit()
    db.refresh(new_task)

    # Send Telegram notification
    try:
        notifier = get_event_notifier()
        notifier.notify_task_created(new_task, event)
    except Exception as e:
        print(f"Failed to send Telegram notification: {e}")

    return new_task


@router.get("/events/{event_id}/tasks", response_model=List[schemas.TaskResponse])
def list_tasks(
    event_id: int,
    status: Optional[str] = None,
    category: Optional[str] = None,
    priority: Optional[str] = None,
    assigned_to: Optional[str] = None,
    overdue_only: bool = False,
    db: Session = Depends(get_db)
):
    """
    List all tasks for an event with optional filters.

    Supports filtering by status, category, priority, assignee, and overdue tasks.
    """
    # Verify event exists
    event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    # Build query
    query = db.query(models.Task).filter(models.Task.event_id == event_id)

    # Apply filters
    if status:
        query = query.filter(models.Task.status == status)
    if category:
        query = query.filter(models.Task.category == category)
    if priority:
        query = query.filter(models.Task.priority == priority)
    if assigned_to:
        query = query.filter(models.Task.assigned_to == assigned_to)

    # Filter overdue tasks
    if overdue_only:
        today = datetime.utcnow().date().isoformat()
        query = query.filter(
            and_(
                models.Task.due_date < today,
                models.Task.status != "completed"
            )
        )

    # Order by priority and due date
    priority_order = {"critical": 1, "high": 2, "medium": 3, "low": 4}
    tasks = query.all()
    tasks.sort(key=lambda t: (
        priority_order.get(t.priority, 5),
        t.due_date if t.due_date else "9999-12-31"
    ))

    return tasks


@router.get("/tasks/{task_id}", response_model=schemas.TaskResponse)
def get_task(task_id: int, db: Session = Depends(get_db)):
    """Get task details."""
    task = db.query(models.Task).filter(models.Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@router.put("/tasks/{task_id}", response_model=schemas.TaskResponse)
def update_task(
    task_id: int,
    task_data: schemas.TaskUpdate,
    db: Session = Depends(get_db)
):
    """
    Update task details.

    Automatically sets completed_at timestamp when status changes to completed.
    """
    task = db.query(models.Task).filter(models.Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    # Track if task was just completed
    was_completed = False

    # Update fields
    update_dict = task_data.dict(exclude_unset=True)

    # Handle status change to completed
    if update_dict.get('status') == 'completed' and task.status != 'completed':
        update_dict['completed_at'] = datetime.utcnow()
        was_completed = True

    for field, value in update_dict.items():
        setattr(task, field, value)

    db.commit()
    db.refresh(task)

    # Send Telegram notification if task was completed
    if was_completed:
        try:
            event = db.query(models.Event).filter(models.Event.id == task.event_id).first()
            if event:
                notifier = get_event_notifier()
                notifier.notify_task_completed(task, event)
        except Exception as e:
            print(f"Failed to send Telegram notification: {e}")

    return task


@router.delete("/tasks/{task_id}")
def delete_task(task_id: int, db: Session = Depends(get_db)):
    """Delete a task."""
    task = db.query(models.Task).filter(models.Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    db.delete(task)
    db.commit()

    return {"message": "Task deleted successfully"}


# ============================================================================
# TASK STATISTICS & PROGRESS
# ============================================================================

@router.get("/events/{event_id}/tasks/stats")
def get_task_stats(event_id: int, db: Session = Depends(get_db)):
    """
    Get task statistics for an event.

    Returns counts by status, priority, category, completion rate, and overdue count.
    """
    # Verify event exists
    event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    tasks = db.query(models.Task).filter(models.Task.event_id == event_id).all()

    total = len(tasks)
    if total == 0:
        return {
            "total_tasks": 0,
            "by_status": {},
            "by_priority": {},
            "by_category": {},
            "completion_rate": 0,
            "overdue_count": 0
        }

    # Count by status
    by_status = {}
    for task in tasks:
        by_status[task.status] = by_status.get(task.status, 0) + 1

    # Count by priority
    by_priority = {}
    for task in tasks:
        by_priority[task.priority] = by_priority.get(task.priority, 0) + 1

    # Count by category
    by_category = {}
    for task in tasks:
        cat = task.category or "uncategorized"
        by_category[cat] = by_category.get(cat, 0) + 1

    # Calculate completion rate
    completed = by_status.get("completed", 0)
    completion_rate = round((completed / total) * 100, 1)

    # Count overdue tasks
    today = datetime.utcnow().date().isoformat()
    overdue_count = sum(1 for t in tasks if t.due_date and t.due_date < today and t.status != "completed")

    return {
        "total_tasks": total,
        "by_status": by_status,
        "by_priority": by_priority,
        "by_category": by_category,
        "completion_rate": completion_rate,
        "overdue_count": overdue_count
    }


# ============================================================================
# TASK TEMPLATES
# ============================================================================

@router.post("/templates", response_model=schemas.TaskTemplateResponse, status_code=201)
def create_task_template(
    template_data: schemas.TaskTemplateCreate,
    db: Session = Depends(get_db)
):
    """Create a task template for reuse across events."""
    new_template = models.TaskTemplate(**template_data.dict())
    db.add(new_template)
    db.commit()
    db.refresh(new_template)
    return new_template


@router.get("/templates", response_model=List[schemas.TaskTemplateResponse])
def list_task_templates(
    event_type: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """List all task templates, optionally filtered by event type."""
    query = db.query(models.TaskTemplate)

    if event_type:
        query = query.filter(models.TaskTemplate.event_type == event_type)

    return query.order_by(models.TaskTemplate.sort_order).all()


@router.post("/events/{event_id}/tasks/from-template")
def create_tasks_from_template(
    event_id: int,
    event_type: str,
    db: Session = Depends(get_db)
):
    """
    Create tasks for an event from templates.

    Automatically calculates due dates based on event date and template timing.
    """
    # Verify event exists
    event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    # Get templates for event type
    templates = db.query(models.TaskTemplate).filter(
        models.TaskTemplate.event_type == event_type
    ).order_by(models.TaskTemplate.sort_order).all()

    if not templates:
        raise HTTPException(
            status_code=404,
            detail=f"No task templates found for event type: {event_type}"
        )

    # Create tasks from templates
    created_tasks = []

    for template in templates:
        # Calculate due date
        due_date = None
        if template.days_before_event and event.event_date:
            try:
                event_date = datetime.fromisoformat(event.event_date).date()
                task_date = event_date - timedelta(days=template.days_before_event)
                due_date = task_date.isoformat()
            except ValueError:
                pass

        new_task = models.Task(
            event_id=event_id,
            title=template.title,
            description=template.description,
            category=template.category,
            priority=template.priority,
            due_date=due_date,
            status="todo"
        )

        db.add(new_task)
        created_tasks.append(new_task)

    db.commit()

    return {
        "message": f"Created {len(created_tasks)} tasks from templates",
        "tasks_created": len(created_tasks)
    }


# ============================================================================
# BULK OPERATIONS
# ============================================================================

@router.put("/events/{event_id}/tasks/bulk-update")
def bulk_update_tasks(
    event_id: int,
    task_ids: List[int],
    update_data: schemas.TaskUpdate,
    db: Session = Depends(get_db)
):
    """Bulk update multiple tasks at once."""
    # Verify event exists
    event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    # Get tasks
    tasks = db.query(models.Task).filter(
        and_(
            models.Task.id.in_(task_ids),
            models.Task.event_id == event_id
        )
    ).all()

    if not tasks:
        raise HTTPException(status_code=404, detail="No tasks found")

    # Update all tasks
    update_dict = update_data.dict(exclude_unset=True)
    updated_count = 0

    for task in tasks:
        for field, value in update_dict.items():
            setattr(task, field, value)
        updated_count += 1

    db.commit()

    return {
        "message": f"Updated {updated_count} tasks",
        "tasks_updated": updated_count
    }
