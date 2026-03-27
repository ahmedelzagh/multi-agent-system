"""Base agent class defining the interface for all agents

All agents (Planner, Coder, Reviewer, Executor) inherit from BaseAgent
and implement the execute_task method.
"""

import asyncio
import json
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, Optional
from loguru import logger
from dataclasses import dataclass, asdict
import uuid

from src.persistence.database import Task, TaskStatus, TaskLog, LogLevel, TaskDecision
from src.model_manager.vram_manager import get_vram_manager


@dataclass
class AgentOutput:
    """Standard output format from all agents"""
    success: bool
    data: Any  # Agent-specific output
    reasoning: str  # Why agent made this decision
    tokens_input: int = 0
    tokens_output: int = 0
    inference_time_ms: float = 0.0
    cost_usd: float = 0.0
    model_used: str = ""
    source: str = "local"  # "local" or "cloud"

    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return asdict(self)


class AgentTask:
    """Represents a task given to an agent"""

    def __init__(self, task_id: str, task_type: str, spec: Dict[str, Any], context: Dict[str, Any]):
        self.task_id = task_id
        self.task_type = task_type  # "plan", "code", "review", "execute"
        self.spec = spec  # Task specification
        self.context = context  # Project context, code samples, etc.
        self.created_at = datetime.utcnow()


class BaseAgent(ABC):
    """Abstract base class for all agents"""

    def __init__(self, agent_id: str, model_id: str, config: Dict[str, Any]):
        """
        Initialize agent

        Args:
            agent_id: Unique agent identifier ("planner", "coder", "reviewer", "executor")
            model_id: Model to use ("mistral:7b", etc.)
            config: Agent configuration from YAML
        """
        self.agent_id = agent_id
        self.model_id = model_id
        self.config = config
        self.vram_manager = None  # Set by get_vram_manager later
        self.model = None  # Actual model instance

        logger.info(f"Initialized agent {agent_id} with model {model_id}")

    async def initialize(self):
        """Initialize agent resources (called once at startup)"""
        self.vram_manager = await get_vram_manager()
        logger.info(f"Agent {self.agent_id} initialized and ready")

    @abstractmethod
    async def execute_task(self, task: AgentTask) -> AgentOutput:
        """
        Execute a task and return output

        Subclasses must implement this method.

        Args:
            task: AgentTask to execute

        Returns:
            AgentOutput with results
        """
        pass

    async def load_model(self):
        """Load model into VRAM"""
        if not self.vram_manager:
            raise RuntimeError("VRAM manager not initialized")

        model_size_mb = self.config.get("vram_mb", 5500)
        success = await self.vram_manager.ensure_model_loaded(self.model_id, model_size_mb)

        if not success:
            logger.error(f"Failed to load model {self.model_id} for agent {self.agent_id}")
            raise RuntimeError(f"Could not load model {self.model_id}")

        logger.debug(f"Model {self.model_id} loaded for agent {self.agent_id}")

    async def unload_model(self):
        """Unload model from VRAM"""
        if self.vram_manager:
            await self.vram_manager.unload_model(self.model_id)

    def log_info(self, message: str, data: Optional[Dict] = None):
        """Log info message"""
        logger.info(f"[{self.agent_id}] {message}")
        if data:
            logger.debug(f"[{self.agent_id}] Data: {json.dumps(data, indent=2, default=str)}")

    def log_error(self, message: str, error: Optional[Exception] = None, data: Optional[Dict] = None):
        """Log error message"""
        logger.error(f"[{self.agent_id}] {message}")
        if error:
            logger.error(f"[{self.agent_id}] Exception: {error}")
        if data:
            logger.error(f"[{self.agent_id}] Data: {json.dumps(data, indent=2, default=str)}")

    def log_debug(self, message: str, data: Optional[Dict] = None):
        """Log debug message"""
        logger.debug(f"[{self.agent_id}] {message}")
        if data:
            logger.debug(f"[{self.agent_id}] Data: {json.dumps(data, indent=2, default=str)}")

    def get_vram_status(self) -> str:
        """Get current VRAM status"""
        if self.vram_manager:
            return self.vram_manager.get_status()
        return "VRAM Manager not initialized"

    async def fallback_to_cloud(self, prompt: str) -> Optional[AgentOutput]:
        """
        Fallback to cloud API (Claude API) if local inference fails

        This is called when:
        1. Local model inference times out
        2. Local model runs out of memory
        3. User explicitly requests best quality

        Args:
            prompt: Prompt to send to Claude API

        Returns:
            AgentOutput with cloud response, or None if cloud unavailable
        """
        logger.warning(
            f"Agent {self.agent_id} falling back to cloud API "
            f"due to local inference issue"
        )

        # In real implementation, this would:
        # 1. Check if Claude API key is available
        # 2. Call Claude API with the prompt
        # 3. Track cost
        # 4. Return AgentOutput with source="cloud"

        # For now, return None (not implemented yet)
        return None

    @staticmethod
    def create_success_output(
        data: Any,
        reasoning: str,
        tokens_input: int = 0,
        tokens_output: int = 0,
        inference_time_ms: float = 0.0,
        cost_usd: float = 0.0,
        model_used: str = "",
        source: str = "local",
    ) -> AgentOutput:
        """Helper to create successful output"""
        return AgentOutput(
            success=True,
            data=data,
            reasoning=reasoning,
            tokens_input=tokens_input,
            tokens_output=tokens_output,
            inference_time_ms=inference_time_ms,
            cost_usd=cost_usd,
            model_used=model_used,
            source=source,
        )

    @staticmethod
    def create_error_output(
        error_message: str,
        reasoning: str = "Task execution failed"
    ) -> AgentOutput:
        """Helper to create error output"""
        return AgentOutput(
            success=False,
            data={"error": error_message},
            reasoning=reasoning,
            tokens_input=0,
            tokens_output=0,
        )


__all__ = ["BaseAgent", "AgentTask", "AgentOutput"]
