"""LangGraph Workflow Orchestrator - Routes tasks through agents

This module defines the workflow state machine using LangGraph,
coordinating the flow between Planner → Coder → Reviewer → Executor.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional
from loguru import logger
from datetime import datetime
import uuid

from src.agents.base_agent import AgentTask, AgentOutput


@dataclass
class WorkflowState:
    """State maintained throughout workflow execution"""

    workflow_id: str
    user_request: str
    project_root: str

    # Task graph from Planner
    task_graph: Optional[Dict[str, Any]] = None
    tasks: List[Dict] = field(default_factory=list)
    current_task_index: int = 0

    # Execution tracking
    completed_tasks: List[str] = field(default_factory=list)
    failed_tasks: List[str] = field(default_factory=list)
    iteration_count: Dict[str, int] = field(default_factory=dict)

    # Results
    final_output: Optional[Dict] = None
    errors: List[str] = field(default_factory=list)

    # Timestamps
    created_at: datetime = field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class WorkflowOrchestrator:
    """
    Coordinates workflow execution using LangGraph-style routing

    In a real implementation, this would use LangGraph's StateGraph.
    For this MVP, we implement the core routing logic explicitly.
    """

    def __init__(self):
        self.workflows: Dict[str, WorkflowState] = {}
        self.logger = logger

    async def start_workflow(self, user_request: str, project_root: str) -> str:
        """
        Start a new workflow

        Args:
            user_request: User's task description
            project_root: Root directory of project to work on

        Returns:
            Workflow ID
        """
        workflow_id = str(uuid.uuid4())
        state = WorkflowState(
            workflow_id=workflow_id,
            user_request=user_request,
            project_root=project_root,
            started_at=datetime.utcnow(),
        )
        self.workflows[workflow_id] = state

        self.logger.info(f"Started workflow {workflow_id}: {user_request}")

        return workflow_id

    def get_workflow_state(self, workflow_id: str) -> Optional[WorkflowState]:
        """Get current state of workflow"""
        return self.workflows.get(workflow_id)

    async def route_next_step(self, workflow_id: str) -> str:
        """
        Determine next step in workflow

        Returns:
            Next action: "route_planner", "route_coder", "route_reviewer",
                        "route_executor", "workflow_complete", "escalate_to_human"
        """
        state = self.get_workflow_state(workflow_id)
        if not state:
            return "workflow_complete"

        # If no task graph yet, need to plan
        if state.task_graph is None:
            return "route_planner"

        # If all tasks completed, we're done
        if len(state.completed_tasks) == len(state.tasks):
            return "workflow_complete"

        # If there are failed tasks, escalate
        if state.failed_tasks:
            # Check if we've exceeded iteration budget
            if state.iteration_count.get(state.failed_tasks[-1], 0) >= 3:
                return "escalate_to_human"

            # Otherwise, try to recover
            failed_task = state.failed_tasks[-1]
            task = next((t for t in state.tasks if t["id"] == failed_task), None)

            if task and task["type"] == "code":
                return "route_coder"  # Retry coder with feedback
            else:
                return "escalate_to_human"

        # Find next pending task
        next_task = None
        for task in state.tasks:
            if task["id"] not in state.completed_tasks and task["id"] not in state.failed_tasks:
                # Check dependencies
                deps_met = all(dep in state.completed_tasks for dep in task.get("depends_on", []))
                if deps_met:
                    next_task = task
                    break

        if not next_task:
            return "workflow_complete"

        # Route to appropriate agent based on task type
        task_type = next_task.get("type", "code")
        if task_type == "plan":
            return "route_planner"
        elif task_type == "code":
            return "route_coder"
        elif task_type == "review":
            return "route_reviewer"
        elif task_type == "execute":
            return "route_executor"
        else:
            return "route_coder"  # Default

    async def mark_task_completed(self, workflow_id: str, task_id: str, output: AgentOutput):
        """Mark task as completed"""
        state = self.get_workflow_state(workflow_id)
        if not state:
            return

        if output.success:
            if task_id not in state.completed_tasks:
                state.completed_tasks.append(task_id)
                self.logger.info(f"Task {task_id} completed successfully")
        else:
            if task_id not in state.failed_tasks:
                state.failed_tasks.append(task_id)
                state.iteration_count[task_id] = state.iteration_count.get(task_id, 0) + 1
                self.logger.warning(f"Task {task_id} failed (iteration {state.iteration_count[task_id]})")

    async def set_task_graph(self, workflow_id: str, task_graph: Dict):
        """Set task graph from Planner"""
        state = self.get_workflow_state(workflow_id)
        if not state:
            return

        state.task_graph = task_graph
        state.tasks = task_graph.get("tasks", [])
        self.logger.info(f"Task graph set with {len(state.tasks)} tasks")

    async def complete_workflow(self, workflow_id: str):
        """Mark workflow as completed"""
        state = self.get_workflow_state(workflow_id)
        if not state:
            return

        state.completed_at = datetime.utcnow()
        duration = (state.completed_at - state.started_at).total_seconds()

        self.logger.info(
            f"Workflow {workflow_id} completed in {duration:.1f}s. "
            f"Tasks: {len(state.completed_tasks)} completed, {len(state.failed_tasks)} failed"
        )

    def get_workflow_summary(self, workflow_id: str) -> Dict[str, Any]:
        """Get summary of workflow"""
        state = self.get_workflow_state(workflow_id)
        if not state:
            return {}

        return {
            "workflow_id": workflow_id,
            "request": state.user_request,
            "completed_tasks": len(state.completed_tasks),
            "failed_tasks": len(state.failed_tasks),
            "total_tasks": len(state.tasks),
            "status": "completed" if state.completed_at else "in_progress",
            "duration_seconds": (state.completed_at - state.started_at).total_seconds() if state.completed_at else None,
        }


# Global orchestrator instance
_orchestrator: Optional[WorkflowOrchestrator] = None


async def get_orchestrator() -> WorkflowOrchestrator:
    """Get or create global orchestrator"""
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = WorkflowOrchestrator()
    return _orchestrator


__all__ = ["WorkflowOrchestrator", "WorkflowState", "get_orchestrator"]
