"""Reviewer Agent - Validates and approves code

The Reviewer analyzes generated code against specifications and project
quality standards, providing approval or requesting changes.
"""

import json
from typing import Any, Dict, List
from datetime import datetime
from loguru import logger

from src.agents.base_agent import BaseAgent, AgentTask, AgentOutput


class ReviewResult:
    """Result of a code review"""

    def __init__(self, decision: str, issues: List[Dict] = None, confidence: float = 1.0):
        self.decision = decision  # "approved", "changes_requested", "rejected"
        self.issues = issues or []
        self.confidence = confidence

    def to_dict(self) -> Dict:
        return {
            "decision": self.decision,
            "issues": self.issues,
            "confidence": self.confidence,
        }


class ReviewerAgent(BaseAgent):
    """
    Reviewer Agent Implementation

    Responsibilities:
    - Analyze generated code from Coder
    - Check against acceptance criteria
    - Verify code quality and patterns
    - Catch hallucinated APIs or issues
    - Run basic static analysis
    """

    def __init__(self, agent_id: str = "reviewer", model_id: str = "mistral:7b-instruct", config: Dict = None):
        if config is None:
            config = {
                "vram_mb": 5500,
                "timeout_seconds": 30,
                "max_retries": 1,
            }
        super().__init__(agent_id, model_id, config)

    async def initialize(self):
        """Initialize reviewer agent"""
        await super().initialize()
        logger.info(f"Reviewer agent initialized")

    async def execute_task(self, task: AgentTask) -> AgentOutput:
        """
        Execute code review task

        Input (task.spec):
        {
            "title": "Create database schema",
            "acceptance_criteria": "Schema with validation...",
            "generated_code": [
                {"path": "app/models.py", "content": "..."}
            ],
            "existing_patterns": {...}
        }

        Output (success):
        {
            "decision": "approved" | "changes_requested" | "rejected",
            "issues": [
                {
                    "severity": "error" | "warning",
                    "category": "spec_compliance" | "code_quality" | "security",
                    "message": "...",
                    "file": "app/models.py",
                    "suggested_fix": "..."
                }
            ],
            "summary": "Code follows patterns, passes basic checks. Ready to merge."
        }

        Args:
            task: AgentTask with code to review

        Returns:
            AgentOutput with review results
        """
        self.log_info(f"Starting code review for: {task.spec.get('title', 'unknown')}")
        start_time = datetime.utcnow()

        try:
            # Extract inputs
            generated_code = task.spec.get("generated_code", [])
            acceptance_criteria = task.spec.get("acceptance_criteria", "")
            title = task.spec.get("title", "Unknown")

            # Perform reviews
            issues = []

            # 1. Spec compliance check
            spec_issues = await self._check_spec_compliance(generated_code, acceptance_criteria)
            issues.extend(spec_issues)

            # 2. Code quality checks
            quality_issues = await self._check_code_quality(generated_code)
            issues.extend(quality_issues)

            # 3. Security checks
            security_issues = await self._check_security(generated_code)
            issues.extend(security_issues)

            # 4. Pattern compliance
            pattern_issues = await self._check_patterns(generated_code, task.context)
            issues.extend(pattern_issues)

            # Make decision
            errors = [i for i in issues if i.get("severity") == "error"]
            warnings = [i for i in issues if i.get("severity") == "warning"]

            if errors:
                decision = "rejected"
                confidence = 0.1
            elif warnings:
                decision = "changes_requested"
                confidence = 0.6
            else:
                decision = "approved"
                confident = 0.95

            # Prepare output
            summary = self._generate_summary(decision, errors, warnings)

            output_data = {
                "decision": decision,
                "issues": issues,
                "error_count": len(errors),
                "warning_count": len(warnings),
                "summary": summary,
                "confidence": confidence,
            }

            end_time = datetime.utcnow()
            inference_time_ms = int((end_time - start_time).total seconds() * 1000)

            self.log_info(f"✓ Review complete: {decision}. Issues: {len(errors)} errors, {len(warnings)} warnings")

            return self.create_success_output(
                data=output_data,
                reasoning=f"Code review complete. Decision: {decision}",
                tokens_input=0,
                tokens_output=0,
                inference_time_ms=inference_time_ms,
                cost_usd=0.0,
                model_used=self.model_id,
                source="local",
            )

        except Exception as e:
            self.log_error(f"Review failed: {e}", error=e)
            return self.create_error_output(
                error_message=str(e),
                reasoning="Reviewer encountered an exception"
            )

    async def _check_spec_compliance(self, code_files: list, criteria: str) -> list:
        """Check if code meets acceptance criteria"""

        issues = []

        # Parse criteria for key requirements
        criteria_lower = criteria.lower()

        # Check for common requirements
        required_keywords = []
        if "test" in criteria_lower:
            required_keywords.append("test")
        if "validation" in criteria_lower:
            required_keywords.append("validators")
        if "error" in criteria_lower or "exception" in criteria_lower:
            required_keywords.append("except")

        for keyword in required_keywords:
            found = False
            for file in code_files:
                if keyword in file.get("content", "").lower():
                    found = True
                    break

            if not found:
                issues.append({
                    "severity": "warning",
                    "category": "spec_compliance",
                    "message": f"Generated code may be missing '{keyword}' as specified in acceptance criteria",
                    "suggested_fix": f"Add {keyword} to implementation"
                })

        return issues

    async def _check_code_quality(self, code_files: list) -> list:
        """Check code quality (style, structure, etc.)"""

        issues = []

        for file in code_files:
            content = file.get("content", "")
            path = file.get("path", "unknown")

            # Check for docstrings
            if '"""' not in content and "'''" not in content:
                issues.append({
                    "severity": "warning",
                    "category": "code_quality",
                    "file": path,
                    "message": "Missing docstrings on classes/functions",
                    "suggested_fix": "Add docstrings to document code"
                })

            # Check for excessive line length (simple heuristic)
            lines = content.split('\n')
            long_lines = [l for l in lines if len(l) > 120]
            if len(long_lines) > 5:
                issues.append({
                    "severity": "warning",
                    "category": "code_quality",
                    "file": path,
                    "message": f"Multiple lines exceed 120 characters ({len(long_lines)} lines)",
                    "suggested_fix": "Refactor long lines for readability"
                })

            # Check for commented-out code
            comment_lines = [l for l in lines if l.strip().startswith("#") and not l.strip().startswith("# ")]
            if len(comment_lines) > 3:
                issues.append({
                    "severity": "warning",
                    "category": "code_quality",
                    "file": path,
                    "message": f"Multiple commented-out code lines ({len(comment_lines)} lines)",
                    "suggested_fix": "Remove commented-out code or explain why it's needed"
                })

        return issues

    async def _check_security(self, code_files: list) -> list:
        """Check for security issues"""

        issues = []

        # Simple security patterns to look for
        dangerous_patterns = {
            "eval(": "eval() is dangerous, avoid if possible",
            "exec(": "exec() is dangerous, avoid if possible",
            "pickle": "pickle can deserialize arbitrary code, consider json",
            "shell=True": "shell=True in subprocess can allow injection",
            "password": "Possible hardcoded password found",
        }

        for file in code_files:
            content = file.get("content", "")
            path = file.get("path", "unknown")

            for pattern, description in dangerous_patterns.items():
                if pattern in content:
                    # Check if it's actually a security issue (not in a comment/string)
                    # For MVP, just flag it
                    issues.append({
                        "severity": "error",
                        "category": "security",
                        "file": path,
                        "message": description,
                        "suggested_fix": f"Review usage of '{pattern}' for security implications"
                    })

        return issues

    async def _check_patterns(self, code_files: list, context: Dict) -> list:
        """Check if code follows project patterns"""

        issues = []

        # Get expected patterns from context
        patterns = context.get("patterns", {})
        frameworks = context.get("frameworks", [])

        # If using FastAPI, check for proper patterns
        if "fastapi" in frameworks or "FastAPI" in str(frameworks):
            for file in code_files:
                if "route" in file.get("path", "").lower():
                    content = file.get("content", "")
                    if "@" not in content:
                        issues.append({
                            "severity": "warning",
                            "category": "pattern",
                            "message": "Expected decorators (@router, @app) for FastAPI routes",
                            "suggested_fix": "Use FastAPI route decorators"
                        })

        return issues

    def _generate_summary(self, decision: str, errors: list, warnings: list) -> str:
        """Generate human-readable summary"""

        if decision == "approved":
            return "Code review passed! Ready to merge."
        elif decision == "changes_requested":
            return f"Code needs minor changes. {len(warnings)} warning(s) to address."
        else:  # rejected
            return f"Code review failed. {len(errors)} error(s) must be fixed before merge."


__all__ = ["ReviewerAgent", "ReviewResult"]
