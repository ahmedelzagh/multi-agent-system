"""Planner Agent - Understands requirements and creates task breakdown

The Planner takes a user request and existing codebase, then produces
a task graph (DAG) with discrete, atomic tasks that other agents can execute.
"""

import json
import asyncio
from typing import Any, Dict, List, Optional
from datetime import datetime
from loguru import logger

from src.agents.base_agent import BaseAgent, AgentTask, AgentOutput
from src.project_context.codebase_scanner import CodebaseScanner


class Task:
    """Represents a task in the task graph"""

    def __init__(
        self,
        task_id: str,
        title: str,
        description: str,
        task_type: str,
        depends_on: List[str] = None,
        acceptance_criteria: str = "",
        context: Dict[str, Any] = None,
    ):
        self.task_id = task_id
        self.title = title
        self.description = description
        self.task_type = task_type  # "backend", "frontend", "test", etc.
        self.depends_on = depends_on or []
        self.acceptance_criteria = acceptance_criteria
        self.context = context or {}

    def to_dict(self) -> Dict:
        return {
            "id": self.task_id,
            "title": self.title,
            "description": self.description,
            "type": self.task_type,
            "depends_on": self.depends_on,
            "acceptance_criteria": self.acceptance_criteria,
            "context": self.context,
        }


class PlannerAgent(BaseAgent):
    """
    Planner Agent Implementation

    Responsibilities:
    - Parse user requirements
    - Analyze codebase structure and patterns
    - Create task breakdown (DAG)
    - Assess complexity and risks
    """

    def __init__(self, agent_id: str = "planner", model_id: str = "mistral:7b", config: Dict = None):
        if config is None:
            config = {
                "vram_mb": 5500,
                "timeout_seconds": 30,
                "max_retries": 1,
            }
        super().__init__(agent_id, model_id, config)
        self.codebase_scanner = None

    async def initialize(self):
        """Initialize planner with codebase scanner"""
        await super().initialize()
        self.codebase_scanner = CodebaseScanner()
        logger.info(f"Planner agent initialized")

    async def execute_task(self, task: AgentTask) -> AgentOutput:
        """
        Execute planning task

        Input (task.spec):
        {
            "user_request": "Build a REST API for task management",
            "project_root": "/path/to/project",
            "existing_context": {...}
        }

        Output (success):
        {
            "tasks": [
                {
                    "id": "t1_db_schema",
                    "title": "Create database schema",
                    "description": "...",
                    "type": "backend",
                    "depends_on": [],
                    "acceptance_criteria": "..."
                },
                {...}
            ],
            "estimated_hours": 4,
            "risks": ["..."]
        }

        Args:
            task: AgentTask with user request and context

        Returns:
            AgentOutput with task graph
        """
        self.log_info("Starting planning task")
        start_time = datetime.utcnow()

        try:
            # Extract inputs
            user_request = task.spec.get("user_request", "")
            project_root = task.spec.get("project_root", ".")

            self.log_debug(f"User request: {user_request}")
            self.log_info(f"Analyzing codebase at: {project_root}")

            # Step 1: Scan codebase for context
            codebase_context = await self._scan_codebase(project_root)

            # Step 2: Analyze request and generate task breakdown
            tasks = await self._generate_task_breakdown(user_request, codebase_context)

            # Step 3: Validate task graph (check for circular dependencies, etc.)
            validation_result = self._validate_task_graph(tasks)
            if not validation_result["valid"]:
                return self.create_error_output(
                    error_message=f"Invalid task graph: {validation_result['errors']}",
                    reasoning="Task graph validation failed"
                )

            # Step 4: Estimate effort and identify risks
            estimate = self._estimate_effort(tasks, codebase_context)

            # Prepare output
            output_data = {
                "tasks": [t.to_dict() for t in tasks],
                "task_count": len(tasks),
                "estimated_hours": estimate["estimated_hours"],
                "complexity_score": estimate["complexity_score"],
                "risks": estimate["risks"],
                "framework_detected": codebase_context.get("framework"),
                "technologies": codebase_context.get("languages", []),
            }

            end_time = datetime.utcnow()
            inference_time_ms = int((end_time - start_time).total_seconds() * 1000)

            self.log_info(
                f"✓ Planning complete. Generated {len(tasks)} tasks, "
                f"estimated {estimate['estimated_hours']}h"
            )

            return self.create_success_output(
                data=output_data,
                reasoning="Successfully analyzed request and created task breakdown",
                tokens_input=0,  # Would be tracked in real implementation
                tokens_output=0,
                inference_time_ms=inference_time_ms,
                cost_usd=0.0,  # Local inference is free
                model_used=self.model_id,
                source="local",
            )

        except Exception as e:
            self.log_error(f"Planning failed: {e}", error=e)
            return self.create_error_output(
                error_message=str(e),
                reasoning="Planner encountered an exception"
            )

    async def _scan_codebase(self, project_root: str) -> Dict[str, Any]:
        """Scan project directory to understand structure and patterns"""

        self.log_debug("Scanning codebase structure...")

        try:
            context = await self.codebase_scanner.scan(project_root)
            self.log_debug(f"Codebase context: {json.dumps(context, indent=2, default=str)}")
            return context
        except Exception as e:
            self.log_error(f"Failed to scan codebase: {e}", error=e)
            # Return empty context, planning can still proceed
            return {
                "framework": "unknown",
                "languages": [],
                "patterns": {},
            }

    async def _generate_task_breakdown(
        self,
        user_request: str,
        codebase_context: Dict[str, Any]
    ) -> List[Task]:
        """Generate task breakdown from user request and codebase context"""

        self.log_info("Generating task breakdown...")

        # For MVP, use a simple deterministic approach
        # In full implementation, this would call the LLM

        # Parse user request for likely tasks
        tasks = []

        # Heuristic: decompose into common patterns
        common_decompositions = {
            "api": [
                ("Database Schema", "backend", "Create database schema and migrations"),
                ("Create Endpoints", "backend", "Implement CRUD endpoints"),
                ("Tests", "test", "Write unit and integration tests"),
                ("Documentation", "docs", "Generate API documentation"),
            ],
            "ui": [
                ("Setup React", "frontend", "Initialize React application"),
                ("Components", "frontend", "Build UI components"),
                ("Integration", "frontend", "Connect to backend APIs"),
                ("Tests", "test", "Write component and integration tests"),
            ],
        }

        # Simple heuristic matching
        request_lower = user_request.lower()
        decomp = []

        if any(word in request_lower for word in ["api", "endpoint", "rest", "server"]):
            decomp = common_decompositions["api"]
        elif any(word in request_lower for word in ["ui", "component", "react", "frontend"]):
            decomp = common_decompositions["ui"]

        # Create tasks with dependencies
        for i, (title, task_type, description) in enumerate(decomp):
            task_id = f"t{i + 1}_{title.lower().replace(' ', '_')}"
            depends_on = [f"t{i}_{decomp[i - 1][0].lower().replace(' ', '_')}"] if i > 0 else []

            task = Task(
                task_id=task_id,
                title=title,
                description=description,
                task_type=task_type,
                depends_on=depends_on,
                acceptance_criteria=f"Task '{title}' completed successfully with tests passing",
                context=codebase_context,
            )
            tasks.append(task)

        self.log_info(f"Generated {len(tasks)} tasks")
        return tasks

    def _validate_task_graph(self, tasks: List[Task]) -> Dict[str, Any]:
        """Validate task graph for circular dependencies and other issues"""

        errors = []

        # Check for circular dependencies (simplified check)
        visited = set()

        def has_cycle(task_id: str, visiting: set) -> bool:
            if task_id in visiting:
                return True
            if task_id in visited:
                return False

            visiting.add(task_id)

            task = next((t for t in tasks if t.task_id == task_id), None)
            if task:
                for dep_id in task.depends_on:
                    if has_cycle(dep_id, visiting):
                        return True

            visiting.remove(task_id)
            visited.add(task_id)
            return False

        for task in tasks:
            if has_cycle(task.task_id, set()):
                errors.append(f"Circular dependency detected involving task {task.task_id}")

        # Check for missing dependencies
        all_task_ids = {t.task_id for t in tasks}
        for task in tasks:
            for dep_id in task.depends_on:
                if dep_id not in all_task_ids:
                    errors.append(f"Task {task.task_id} depends on non-existent task {dep_id}")

        return {
            "valid": len(errors) == 0,
            "errors": errors,
        }

    def _estimate_effort(self, tasks: List[Task], context: Dict) -> Dict[str, Any]:
        """Estimate effort and identify risks"""

        # Simple heuristic scoring
        base_effort = len(tasks)
        complexity_multiplier = 1.0

        # Adjust based on context
        if context.get("framework") == "unknown":
            complexity_multiplier += 0.5  # Unknown framework = higher risk

        estimated_hours = base_effort * 0.75 * complexity_multiplier

        risks = []
        if context.get("framework") == "unknown":
            risks.append("Unknown framework - may require research and learning")
        if len(tasks) > 8:
            risks.append("Large number of tasks - increased coordination complexity")

        return {
            "estimated_hours": round(estimated_hours, 1),
            "complexity_score": round(complexity_multiplier * 10),
            "risks": risks,
        }


__all__ = ["PlannerAgent", "Task"]
