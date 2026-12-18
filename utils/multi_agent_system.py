"""
Multi-Agent System for Caroline AI
Allows Caroline to delegate tasks to specialized sub-agents

Architecture:
- Caroline (Main Agent) - Orchestrator
- Sub-Agents - Specialized workers (vendors, researchers, etc.)
- Task Queue - Delegated tasks waiting for execution
"""
import json
import os
from datetime import datetime
from typing import Dict, List, Optional


# ============================================================================
# SUB-AGENT REGISTRY
# ============================================================================

SUB_AGENTS = {
    "vendor_researcher": {
        "name": "Vendor Research Agent",
        "description": "Specializes in finding and vetting vendors for events",
        "capabilities": [
            "Search vendors by category and location",
            "Compare vendor ratings and prices",
            "Request quotes from multiple vendors",
            "Track vendor responses"
        ],
        "status": "available"
    },

    "news_monitor": {
        "name": "News Monitoring Agent",
        "description": "Monitors event industry news and trends",
        "capabilities": [
            "Read RSS feeds from event industry sources",
            "Identify trending topics",
            "Alert on important developments",
            "Summarize weekly news"
        ],
        "status": "available"
    },

    "task_optimizer": {
        "name": "Task Optimization Agent",
        "description": "Analyzes and optimizes task workflows",
        "capabilities": [
            "Identify task dependencies",
            "Suggest timeline optimizations",
            "Detect bottlenecks",
            "Recommend task prioritization"
        ],
        "status": "available"
    },

    "guest_manager": {
        "name": "Guest Management Agent",
        "description": "Handles guest-related tasks and communications",
        "capabilities": [
            "Send RSVP reminders",
            "Track dietary restrictions",
            "Manage seating arrangements",
            "Generate guest lists and reports"
        ],
        "status": "available"
    },

    "budget_analyst": {
        "name": "Budget Analysis Agent",
        "description": "Monitors and analyzes event budgets",
        "capabilities": [
            "Track expenses vs budget",
            "Alert on budget overruns",
            "Suggest cost optimizations",
            "Generate financial reports"
        ],
        "status": "available"
    }
}


# ============================================================================
# DELEGATION SYSTEM
# ============================================================================

class DelegationQueue:
    """Manages delegated tasks for sub-agents."""

    def __init__(self, queue_file: str = "/tmp/caroline_delegation_queue.json"):
        self.queue_file = queue_file
        self._ensure_queue_exists()

    def _ensure_queue_exists(self):
        """Create queue file if it doesn't exist."""
        if not os.path.exists(self.queue_file):
            os.makedirs(os.path.dirname(self.queue_file), exist_ok=True)
            with open(self.queue_file, 'w') as f:
                json.dump({"tasks": []}, f)

    def delegate_task(
        self,
        agent_id: str,
        task_description: str,
        context: Dict = None,
        priority: str = "medium"
    ) -> Dict:
        """Delegate a task to a sub-agent."""
        if agent_id not in SUB_AGENTS:
            return {
                "success": False,
                "error": f"Unknown agent: {agent_id}",
                "available_agents": list(SUB_AGENTS.keys())
            }

        # Load current queue
        with open(self.queue_file, 'r') as f:
            queue_data = json.load(f)

        # Create new delegated task
        task = {
            "id": len(queue_data["tasks"]) + 1,
            "agent_id": agent_id,
            "agent_name": SUB_AGENTS[agent_id]["name"],
            "description": task_description,
            "context": context or {},
            "priority": priority,
            "status": "delegated",
            "created_at": datetime.utcnow().isoformat(),
            "completed_at": None,
            "result": None
        }

        # Add to queue
        queue_data["tasks"].append(task)

        # Save queue
        with open(self.queue_file, 'w') as f:
            json.dump(queue_data, f, indent=2)

        return {
            "success": True,
            "task_id": task["id"],
            "delegated_to": task["agent_name"],
            "status": "Task delegated successfully",
            "message": f"Task #{task['id']} delegated to {task['agent_name']}"
        }

    def get_delegated_tasks(
        self,
        agent_id: Optional[str] = None,
        status: Optional[str] = None
    ) -> List[Dict]:
        """Get delegated tasks, optionally filtered by agent or status."""
        with open(self.queue_file, 'r') as f:
            queue_data = json.load(f)

        tasks = queue_data["tasks"]

        # Filter by agent
        if agent_id:
            tasks = [t for t in tasks if t["agent_id"] == agent_id]

        # Filter by status
        if status:
            tasks = [t for t in tasks if t["status"] == status]

        return tasks

    def complete_delegated_task(
        self,
        task_id: int,
        result: Dict
    ) -> Dict:
        """Mark a delegated task as completed with result."""
        with open(self.queue_file, 'r') as f:
            queue_data = json.load(f)

        # Find task
        task = None
        for t in queue_data["tasks"]:
            if t["id"] == task_id:
                task = t
                break

        if not task:
            return {
                "success": False,
                "error": f"Task #{task_id} not found"
            }

        # Update task
        task["status"] = "completed"
        task["completed_at"] = datetime.utcnow().isoformat()
        task["result"] = result

        # Save
        with open(self.queue_file, 'w') as f:
            json.dump(queue_data, f, indent=2)

        return {
            "success": True,
            "task_id": task_id,
            "message": f"Task #{task_id} marked as completed"
        }

    def get_agent_workload(self) -> Dict[str, int]:
        """Get workload (pending tasks) for each agent."""
        tasks = self.get_delegated_tasks(status="delegated")
        workload = {agent_id: 0 for agent_id in SUB_AGENTS.keys()}

        for task in tasks:
            agent_id = task.get("agent_id")
            if agent_id in workload:
                workload[agent_id] += 1

        return workload


# ============================================================================
# HELPER FUNCTIONS FOR SMOLAGENTS TOOLS
# ============================================================================

def list_available_agents() -> Dict:
    """List all available sub-agents and their capabilities."""
    return {
        "success": True,
        "count": len(SUB_AGENTS),
        "agents": [
            {
                "id": agent_id,
                **agent_info
            }
            for agent_id, agent_info in SUB_AGENTS.items()
        ]
    }


def delegate_to_agent(
    agent_id: str,
    task_description: str,
    context: Dict = None,
    priority: str = "medium"
) -> Dict:
    """Delegate a task to a sub-agent."""
    queue = DelegationQueue()
    return queue.delegate_task(agent_id, task_description, context, priority)


def get_delegation_status(
    agent_id: Optional[str] = None,
    task_id: Optional[int] = None
) -> Dict:
    """Get status of delegated tasks."""
    queue = DelegationQueue()

    if task_id:
        # Get specific task
        all_tasks = queue.get_delegated_tasks()
        task = next((t for t in all_tasks if t["id"] == task_id), None)

        if not task:
            return {
                "success": False,
                "error": f"Task #{task_id} not found"
            }

        return {
            "success": True,
            "task": task
        }

    # Get all tasks for agent
    tasks = queue.get_delegated_tasks(agent_id=agent_id)
    workload = queue.get_agent_workload()

    return {
        "success": True,
        "total_delegated_tasks": len(tasks),
        "pending_tasks": len([t for t in tasks if t["status"] == "delegated"]),
        "completed_tasks": len([t for t in tasks if t["status"] == "completed"]),
        "agent_workload": workload,
        "tasks": tasks[-10:]  # Last 10 tasks
    }


def suggest_best_agent(task_description: str) -> Dict:
    """Suggest which agent is best suited for a task based on description."""
    task_lower = task_description.lower()

    # Simple keyword matching
    agent_scores = {}

    for agent_id, agent_info in SUB_AGENTS.items():
        score = 0

        # Check capabilities
        for capability in agent_info["capabilities"]:
            capability_lower = capability.lower()
            # Count keyword matches
            keywords = capability_lower.split()
            for keyword in keywords:
                if len(keyword) > 3 and keyword in task_lower:
                    score += 1

        agent_scores[agent_id] = score

    # Find best match
    if max(agent_scores.values()) == 0:
        # No good match, suggest task_optimizer as fallback
        best_agent = "task_optimizer"
        confidence = "low"
    else:
        best_agent = max(agent_scores, key=agent_scores.get)
        confidence = "high" if agent_scores[best_agent] >= 3 else "medium"

    return {
        "success": True,
        "suggested_agent": best_agent,
        "agent_name": SUB_AGENTS[best_agent]["name"],
        "confidence": confidence,
        "reasoning": f"Matched {agent_scores[best_agent]} keywords with agent capabilities",
        "all_scores": agent_scores
    }
