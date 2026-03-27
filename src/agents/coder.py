"""Coder Agent - Generates code based on task specifications

The Coder takes a task from Planner and generates code implementation
following the project's patterns and conventions.
"""

import json
from typing import Any, Dict
from datetime import datetime
from loguru import logger

from src.agents.base_agent import BaseAgent, AgentTask, AgentOutput


class CoderAgent(BaseAgent):
    """
    Coder Agent Implementation

    Responsibilities:
    - Take task specification from Planner
    - Analyze existing code patterns
    - Generate implementation code
    - Handle dependency resolution
    """

    def __init__(self, agent_id: str = "coder", model_id: str = "mistral:7b-instruct", config: Dict = None):
        if config is None:
            config = {
                "vram_mb": 5500,
                "timeout_seconds": 60,
                "max_retries": 2,
            }
        super().__init__(agent_id, model_id, config)

    async def initialize(self):
        """Initialize coder agent"""
        await super().initialize()
        logger.info(f"Coder agent initialized")

    async def execute_task(self, task: AgentTask) -> AgentOutput:
        """
        Execute code generation task

        Input (task.spec):
        {
            "title": "Create database schema",
            "description": "Create Task and TaskAssignment models...",
            "acceptance_criteria": "...",
            "context": {
                "existing_patterns": {...},
                "frameworks": ["FastAPI"],
                ...
            }
        }

        Output (success):
        {
            "files": [
                {
                    "path": "app/models/task.py",
                    "action": "create",
                    "content": "... code ..."
                },
                {
                    "path": "tests/test_models.py",
                    "action": "create",
                    "content": "... test code ..."
                }
            ],
            "imports": ["sqlalchemy", "pydantic"],
            "dependencies_to_install": []
        }

        Args:
            task: AgentTask with specification

        Returns:
            AgentOutput with generated code
        """
        self.log_info(f"Starting code generation for: {task.spec.get('title', 'unknown')}")
        start_time = datetime.utcnow()

        try:
            # For MVP: Generate stub code following patterns
            generated_files = await self._generate_code(task.spec, task.context)

            # Validate generated code
            validation = await self._validate_code(generated_files)
            if not validation["valid"]:
                return self.create_error_output(
                    error_message=f"Code validation failed: {validation['errors']}",
                    reasoning="Generated code has issues"
                )

            # Extract dependencies
            dependencies = await self._extract_dependencies(generated_files)

            output_data = {
                "files": generated_files,
                "dependencies": dependencies,
                "validation": validation,
            }

            end_time = datetime.utcnow()
            inference_time_ms = int((end_time - start_time).total_seconds() * 1000)

            self.log_info(f"✓ Code generation complete. Generated {len(generated_files)} files")

            return self.create_success_output(
                data=output_data,
                reasoning="Successfully generated code following project patterns",
                tokens_input=0,
                tokens_output=0,
                inference_time_ms=inference_time_ms,
                cost_usd=0.0,
                model_used=self.model_id,
                source="local",
            )

        except Exception as e:
            self.log_error(f"Code generation failed: {e}", error=e)
            return self.create_error_output(
                error_message=str(e),
                reasoning="Coder encountered an exception"
            )

    async def _generate_code(self, spec: Dict[str, Any], context: Dict[str, Any]) -> list:
        """Generate code based on specification"""

        self.log_debug("Generating code...")

        # MVP: Generate stub code
        title = spec.get("title", "Unknown")
        description = spec.get("description", "")

        files = []

        # Heuristic: if task is about models/schema, generate models file
        if "model" in title.lower() or "schema" in title.lower():
            file_path = "app/models.py"
            content = self._generate_model_stub(title, description)
            files.append({
                "path": file_path,
                "action": "create",
                "content": content,
            })

            # Also generate test file
            test_path = "tests/test_models.py"
            test_content = self._generate_test_stub(title)
            files.append({
                "path": test_path,
                "action": "create",
                "content": test_content,
            })

        # If task is about endpoints
        elif "endpoint" in title.lower() or "route" in title.lower():
            file_path = "app/routes.py"
            content = self._generate_route_stub(title, description)
            files.append({
                "path": file_path,
                "action": "create",
                "content": content,
            })

        # Default: generic implementation file
        else:
            sanitized_name = title.lower().replace(" ", "_").replace("-", "_")
            file_path = f"app/{sanitized_name}.py"
            content = self._generate_generic_stub(title, description)
            files.append({
                "path": file_path,
                "action": "create",
                "content": content,
            })

        return files

    async def _validate_code(self, files: list) -> Dict[str, Any]:
        """Validate generated code"""

        errors = []

        for file in files:
            content = file.get("content", "")

            # Basic checks
            if not content or len(content) < 10:
                errors.append(f"File {file['path']} is empty or too short")

            # Check for basic syntax issues
            if content.count("(") != content.count(")"):
                errors.append(f"File {file['path']} has mismatched parentheses")

            if content.count("{") != content.count("}"):
                errors.append(f"File {file['path']} has mismatched braces")

        return {
            "valid": len(errors) == 0,
            "errors": errors,
        }

    async def _extract_dependencies(self, files: list) -> list:
        """Extract package dependencies from generated code"""

        dependencies = set()

        # Common Python packages to look for in imports
        known_packages = {
            "sqlalchemy": "sqlalchemy",
            "pydantic": "pydantic",
            "fastapi": "fastapi",
            "flask": "flask",
            "pytest": "pytest",
            "requests": "requests",
        }

        for file in files:
            content = file.get("content", "")

            for package_name, pip_name in known_packages.items():
                if f"import {package_name}" in content or f"from {package_name}" in content:
                    dependencies.add(pip_name)

        return sorted(list(dependencies))

    @staticmethod
    def _generate_model_stub(title: str, description: str) -> str:
        """Generate stub for database models"""
        return f'''"""Database models for {title}"""

from sqlalchemy import Column, Integer, String, DateTime, Boolean
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime

Base = declarative_base()


class Example(Base):
    """Example model - {description}"""
    __tablename__ = "examples"

    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<Example {{self.id}}: {{self.name}}>"
'''

    @staticmethod
    def _generate_test_stub(title: str) -> str:
        """Generate stub for tests"""
        return f'''"""Tests for {title}"""

import pytest


def test_example():
    """Test example functionality"""
    assert True


def test_another_example():
    """Test another scenario"""
    result = 2 + 2
    assert result == 4
'''

    @staticmethod
    def _generate_route_stub(title: str, description: str) -> str:
        """Generate stub for API routes"""
        return f'''"""API routes for {title}"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional

router = APIRouter(prefix="/api", tags=["{title}"])


class ExampleRequest(BaseModel):
    """Request model for example endpoint"""
    name: str
    description: Optional[str] = None


@router.get("/{title}")
async def get_examples():
    """Get all examples"""
    return {{"items": [], "total": 0}}


@router.post("/{title}")
async def create_example(request: ExampleRequest):
    """Create new example"""
    return {{"id": 1, "name": request.name}}


@router.get("/{title}/{{item_id}}")
async def get_example(item_id: int):
    """Get specific example"""
    return {{"id": item_id, "name": "Example"}}
'''

    @staticmethod
    def _generate_generic_stub(title: str, description: str) -> str:
        """Generate generic implementation stub"""
        return f'''"""Implementation for {title}"""

# Description: {description}


def main():
    """Main function"""
    print(f"Running {title}")


if __name__ == "__main__":
    main()
'''


__all__ = ["CoderAgent"]
