# Code Style & Conventions

## Language & Version

- **Language**: Python 3.10+
- **Style guide**: PEP 8 with relaxations noted below
- **Type hints**: Required on all public methods
- **Async**: async/await pattern, no callbacks

---

## Naming Conventions

### Functions & Variables
```python
# ✓ Good
def parse_user_request(request: str) -> Dict[str, Any]:
    max_retries = 3
    is_valid = True
    task_ids = []

# ✗ Bad
def ParseUserRequest(request):
    MaxRetries = 3
    isValid = True
    taskIds = []
```

### Classes
```python
# ✓ Good
class WorkflowOrchestrator:
class TaskDecision:

# ✗ Bad
class workflow_orchestrator:
class task_decision:
```

### Constants
```python
# ✓ Good
MAX_ITERATIONS = 3
VRAM_BUDGET_MB = 11000
DEFAULT_TIMEOUT_SECONDS = 30

# ✗ Bad
max_iterations = 3
VramBudgetMb = 11000
```

### Private Methods
```python
# ✓ Good
def _compute_hash(self):
    return hashlib.sha256(...)

# ✗ Bad (don't use double underscore unless necessary)
def __compute_hash(self):
    return ...
```

---

## File Organization

### Module Structure
```python
"""Module docstring explaining purpose."""

# 1. Imports (stdlib, third-party, local)
from typing import Dict, List, Optional
from dataclasses import dataclass
from loguru import logger

from src.persistence.database import Task
from src.utils.config import settings

# 2. Constants
MAX_RETRIES = 3
DEFAULT_TIMEOUT = 30

# 3. Type definitions / dataclasses
@dataclass
class ExecutionResult:
    success: bool
    data: Any

# 4. Classes
class Agent:
    pass

# 5. Functions
def helper_function():
    pass

# 6. Module-level code (if any)
if __name__ == "__main__":
    pass
```

### File Naming
- Modules: `snake_case.py` (e.g., `vram_manager.py`)
- Classes: One public class per file (optionally) or grouped logically
- Max file length: 400 lines (split if longer)

---

## Type Hints

### Required Locations
- All function parameters
- All function return types
- Class attributes in `__init__`
- Public method parameters

### Style
```python
# ✓ Good
async def execute_task(self, task: Task) -> AgentOutput:
    items: List[str] = []
    config: Optional[Dict[str, Any]] = None
    result: Dict[str, int] = {}

    if isinstance(items, list):
        yield item for item in items

# ✗ Bad
async def execute_task(self, task):  # Missing return type
    items = []  # Missing type
    config = None  # Missing Optional type
    return result  # No type annotation
```

### Union Types (Prefer Pipe Syntax)
```python
# ✓ Good (Python 3.10+)
def process(value: str | int) -> str | None:
    pass

# ≈ Still ok (if supporting 3.9)
from typing import Union, Optional
def process(value: Union[str, int]) -> Optional[str]:
    pass
```

---

## Async/Await

### Always Use Async
```python
# ✓ Good
async def load_model(self, model_id: str) -> bool:
    success = await self.vram_manager.ensure_model_loaded(model_id, 5500)
    return success

# ✗ Bad (callbacks)
def load_model(self, model_id, callback):
    self.vram_manager.load(model_id, lambda x: callback(x))
```

### Async Context Managers
```python
# ✓ Good
async with asyncio.Lock() as lock:
    await process()

# ✓ Good (database)
async with db.session() as session:
    result = await session.execute(query)
```

---

## Error Handling

### Specific Exceptions
```python
# ✓ Good
try:
    result = await model.generate(prompt)
except TimeoutError:
    logger.warning(f"Model inference timeout: {model_id}")
    return await self.fallback_to_cloud(prompt)
except OutOfMemoryError:
    logger.error(f"OOM: {e}")
    await self.vram_manager.unload_all()
    raise  # Re-raise after cleanup

# ✗ Bad (bare except)
try:
    result = model.generate(prompt)
except Exception:  # Too broad
    pass  # Silently fail
```

### Return Errors, Don't Raise
```python
# ✓ Good (for agents)
async def execute_task(self, task: Task) -> AgentOutput:
    try:
        output = await self._generate_code(task)
        return AgentOutput(success=True, data=output)
    except Exception as e:
        self.log_error(f"Failed: {e}", error=e)
        return AgentOutput(success=False, data={"error": str(e)})

# ✗ Bad (agents shouldn't raise)
async def execute_task(self, task: Task) -> AgentOutput:
    output = await self._generate_code(task)  # If fails, raises
    return AgentOutput(success=True, data=output)
```

---

## Logging

### Use Loguru
```python
# ✓ Good
from loguru import logger

logger.info(f"Task {task_id} started")
logger.debug(f"Parameters: {params}", data={"foo": "bar"})
logger.warning(f"Retrying task {task_id}")
logger.error(f"Failed to load model: {error_msg}")

# ✗ Bad
print(f"Task {task_id} started")
logging.info(...)  # Don't mix loggers
```

### Structured Logging
```python
# ✓ Good (useful for debugging)
logger.info("Code generated", data={
    "task_id": task_id,
    "lines_of_code": 150,
    "duration_seconds": 25.5,
    "model": "mistral:7b-instruct"
})

# ✗ Bad
logger.info(f"Task {task_id}: Generated {150} lines in {25.5}s using mistral:7b-instruct")
```

### Agent Logging
```python
# In agent classes
self.log_info("Task completed", data={"items": 5})
self.log_debug("Processing item", data={"index": 0})
self.log_error("Failed to load", error=exception)
```

---

## Import Organization

```python
# 1. Standard library (stdlib)
import asyncio
from typing import Dict, List, Optional
from pathlib import Path
from dataclasses import dataclass

# 2. Third-party
from sqlalchemy import Column, String
from pydantic import BaseModel
from loguru import logger

# 3. Local (src/)
from src.persistence.database import Task, WorkflowState
from src.agents.base_agent import BaseAgent
from src.utils.config import settings

# Groups separated by blank line
```

### Avoid Circular Imports
```python
# ✓ Good (module separation)
# In agents/planner.py
from src.agents.base_agent import BaseAgent

# ✗ Bad (circular)
# In agents/planner.py
from src.agents.coder import CoderAgent  # If coder imports from planner
```

---

## Class Structure

```python
class MyAgent(BaseAgent):
    """Brief description."""

    def __init__(self, agent_id: str, model_id: str, config: Dict):
        """Initialize with docstring."""
        super().__init__(agent_id, model_id, config)
        self.state: Optional[Dict] = None

    async def initialize(self):
        """Setup resources."""
        await super().initialize()
        self.state = {}

    async def execute_task(self, task: AgentTask) -> AgentOutput:
        """Main entry point."""
        try:
            result = await self._process(task)
            return self.create_success_output(result, "Completed")
        except Exception as e:
            return self.create_error_output(str(e))

    async def _process(self, task: AgentTask) -> Any:
        """Private helper."""
        return None

    def __repr__(self) -> str:
        """Useful representation."""
        return f"<MyAgent {self.agent_id}>"
```

---

## Documentation Strings

### Module Docstring
```python
"""Brief module description.

Longer description explaining what this module does,
key classes, and intended usage patterns.
"""
```

### Class Docstring
```python
class Agent:
    """Brief description of class purpose.

    Attributes:
        agent_id: Unique agent identifier
        model_id: Model configuration ID
    """
```

### Function Docstring
```python
async def execute_task(self, task: Task) -> AgentOutput:
    """Execute a single task.

    Args:
        task: Task specification with inputs

    Returns:
        AgentOutput with success/data/reasoning

    Raises:
        ValueError: If task is invalid
    """
```

---

## Length Limits

### Line Length: 120 characters
```python
# ✓ Good
long_variable = some_function(param1, param2, param3)

# ✗ Bad (144 chars)
very_long_variable_name = some_really_long_function_name(parameter1, parameter2, parameter3, parameter4)

# Fix by breaking:
very_long_variable_name = some_really_long_function_name(
    parameter1, parameter2,
    parameter3, parameter4
)
```

### File Length: 400 lines max
- If file > 400 lines, split into logical modules
- Exceptions: Config files with lots of data

### Method Length: 50 lines max
- If method > 50 lines, extract helpers
- Each method should do one thing

---

## Formatting (Black-compatible)

### Use Black formatter
```bash
# Install
pip install black

# Format file
black src/agents/planner.py

# Format entire project
black src/
```

### Key Black rules
- 120 character line length (set in pyproject.toml)
- Double quotes for strings
- No trailing commas on single-line

---

## Testing Style

```python
# Test file: tests/test_agent.py
import pytest
from src.agents.planner import PlannerAgent

@pytest.fixture
async def planner():
    """Create planner instance."""
    agent = PlannerAgent()
    await agent.initialize()
    yield agent
    await agent.cleanup()

@pytest.mark.asyncio
async def test_execute_task(planner):
    """Test task execution."""
    task = AgentTask(...)
    result = await planner.execute_task(task)

    assert result.success
    assert result.data is not None
```

---

## Anti-Patterns to Avoid

### 1. Bare `except`
```python
# ✗ Bad
try:
    do_something()
except:
    pass

# ✓ Good
try:
    do_something()
except SpecificError as e:
    logger.error(f"Error: {e}")
```

### 2. Global State
```python
# ✗ Bad
GLOBAL_CONFIG = {}  # Shared mutable state

def process():
    GLOBAL_CONFIG["key"] = "value"

# ✓ Good
class Config:
    def __init__(self):
        self.key = "value"

config = Config()
```

### 3. Long Parameter Lists
```python
# ✗ Bad
def process(a, b, c, d, e, f, g, h):
    pass

# ✓ Good
def process(config: ProcessConfig):
    a = config.a
    b = config.b
```

### 4. Magic Numbers
```python
# ✗ Bad
vram_budget = 11000  # What is this?

# ✓ Good
MAX_VRAM_MB = 11000  # RTX 3060 12GB, keep 1GB headroom
vram_budget = MAX_VRAM_MB
```

---

## Summary Checklist

Before committing code:

- [ ] Type hints on all public methods
- [ ] Async/await (no callbacks)
- [ ] Specific exception handling
- [ ] Logging with context
- [ ] No circular imports
- [ ] Files < 400 lines
- [ ] Methods < 50 lines
- [ ] Black formatted
- [ ] Docstrings on public APIs
- [ ] Tests for public methods
