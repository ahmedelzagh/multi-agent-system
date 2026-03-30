# API & Data Conventions

Standards for APIs, data structures, and inter-agent communication.

---

## Database State Machine

### Workflow Status
```
PLANNING → IN_PROGRESS → COMPLETED
                      ↘ FAILED
                      ↘ PAUSED
```

### Task Status
```
PENDING → ASSIGNED → IN_PROGRESS → COMPLETED
                                 ↘ FAILED
                                 ↘ REJECTED
                                 ↘ REQUIRES_INPUT
```

### Agent State
```
IDLE → THINKING → GENERATING → WAITING → DONE (or ERROR)
```

---

## Standard Output Format

### AgentOutput (All Agents)

```python
@dataclass
class AgentOutput:
    success: bool
    data: Any              # Agent-specific output
    reasoning: str         # Why this decision/output
    tokens_input: int
    tokens_output: int
    inference_time_ms: float
    cost_usd: float
    model_used: str
    source: str           # "local" or "cloud"
```

### Serialized JSON
```json
{
  "success": true,
  "data": {
    "tasks": [...],
    "estimated_hours": 2.5
  },
  "reasoning": "Analyzed codebase patterns and created task breakdown",
  "tokens_input": 1200,
  "tokens_output": 450,
  "inference_time_ms": 8500,
  "cost_usd": 0.0,
  "model_used": "mistral:7b",
  "source": "local"
}
```

---

## Task Flow Protocol

### 1. Task Input (Orchestrator → Agent)

```json
{
  "task_id": "uuid",
  "task_type": "code|review|execute|plan",
  "spec": {
    "title": "Human-readable title",
    "description": "What to do",
    "acceptance_criteria": "How to know it's done",
    "depends_on": ["task_id_1", "task_id_2"]
  },
  "context": {
    "existing_code": "...",
    "project_info": {...},
    "patterns": {...}
  }
}
```

### 2. Agent Processing

```
Read task_id from input
Load context from database
Process task
Generate output
Save decision log
Return AgentOutput
```

### 3. Task Output (Agent → Orchestrator)

```json
{
  "task_id": "uuid",
  "success": true|false,
  "agent_id": "coder",
  "output": {...AgentOutput...},
  "timestamp": "2025-03-27T10:30:00Z",
  "iteration": 1,
  "next_agent": "reviewer"
}
```

### 4. Decision Logging

```json
{
  "task_id": "uuid",
  "agent_id": "reviewer",
  "decision_type": "approved|rejected|changes_requested",
  "reasoning": "Passes all checks, follows patterns",
  "confidence": 0.95,
  "context": {
    "issues_found": 0,
    "files_checked": 2,
    "tests_passing": true
  }
}
```

---

## Code Artifact Format

### Code File Specification

```json
{
  "path": "app/models.py",
  "action": "create|append|modify",
  "content": "...",
  "language": "python",
  "type": "implementation|test|config",
  "depends_on": ["requirements.txt"]
}
```

### Multi-File Output

```json
{
  "files": [
    {
      "path": "app/models.py",
      "action": "create",
      "content": "..."
    },
    {
      "path": "tests/test_models.py",
      "action": "create",
      "content": "..."
    }
  ],
  "dependencies": ["sqlalchemy", "pydantic"],
  "notes": "Follows existing patterns"
}
```

---

## Review Output Format

### Review Decision

```json
{
  "decision": "approved|changes_requested|rejected",
  "issues": [
    {
      "severity": "error|warning|info",
      "category": "spec_compliance|code_quality|security|performance",
      "file": "app/models.py",
      "line": 15,
      "message": "Missing error handling",
      "suggested_fix": "Add try/except block"
    }
  ],
  "summary": "Code quality good, minor issues to fix",
  "confidence": 0.92,
  "tests_checked": true,
  "tests_passing": true
}
```

---

## Test Result Format

### Test Execution Results

```json
{
  "passed": 24,
  "failed": 0,
  "skipped": 0,
  "errors": [],
  "coverage_percent": 87.5,
  "duration_seconds": 12.5,
  "details": [
    {
      "test_name": "test_execute_task",
      "file": "tests/test_agents.py",
      "status": "PASSED",
      "duration_ms": 245
    }
  ]
}
```

---

## Error Format

### When Task Fails

```json
{
  "success": false,
  "error": {
    "type": "TimeoutError|SyntaxError|ImportError|...",
    "message": "Detailed error message",
    "context": {
      "where": "In coder, generating endpoint",
      "what": "Model inference exceeded 15s",
      "next_action": "Fallback to cloud API"
    },
    "traceback": "[optional, for debugging]"
  },
  "data": null
}
```

---

## Cost Tracking Format

### Per-Inference Cost

```json
{
  "task_id": "uuid",
  "source": "local|cloud",
  "model": "mistral:7b",
  "provider": "ollama|anthropic",
  "tokens_input": 1200,
  "tokens_output": 450,
  "cost_usd": 0.0,
  "timestamp": "2025-03-27T10:30:00Z"
}
```

### Daily Cost Summary

```json
{
  "date": "2025-03-27",
  "local_inferences": 42,
  "cloud_inferences": 3,
  "total_cost_usd": 0.45,
  "breakdown": {
    "mistral:7b": 0.0,
    "mistral:7b-instruct": 0.0,
    "claude-3.5-sonnet": 0.45
  }
}
```

---

## Logging Format

### Structured Log Entry

```json
{
  "timestamp": "2025-03-27T10:30:00.123Z",
  "level": "INFO|DEBUG|WARNING|ERROR|CRITICAL",
  "agent": "coder",
  "task_id": "uuid",
  "action": "generate_code|load_model|save_task",
  "message": "Generated code for task",
  "data": {
    "lines": 150,
    "duration_ms": 8500,
    "model": "mistral:7b",
    "tokens": 1200
  }
}
```

---

## Timeouts & Thresholds

### Task Timeouts

```
PLANNER:  30s (fallback at 15s)
CODER:    60s (fallback at 15s)
REVIEWER: 30s (no fallback)
EXECUTOR: 120s (no fallback)
```

### Budget Thresholds

```
VRAM: 11,000 MB (RTX 3060 12GB - 1GB headroom)
Cost/Day: $10.00 USD
Cost/Task: $1.00 USD
```

### Iteration Limits

```
Per task: 2 attempts max
Before escalation: 3rd failure
Response time: <30s (or cloud fallback)
```

---

## Database Query Conventions

### Always Use ORM
```python
# ✓ Good (SQLAlchemy ORM)
task = session.query(Task).filter(Task.id == task_id).first()

# ✗ Bad (raw SQL)
task = session.execute("SELECT * FROM tasks WHERE id = ?")
```

### Connection Management
```python
# ✓ Good (context manager)
async with db.session() as session:
    task = await session.get(Task, task_id)

# ✗ Bad (manual open/close)
session = db.open_connection()
task = session.query(Task)...
# (forget to close)
```

### Transactions
```python
# ✓ Good (auto-commit)
async with db.session() as session:
    session.add(new_task)
    # Auto-commits on exit

# ✗ Bad (manual management)
session.add(new_task)
# (forget to commit)
```

---

## Webhook/Event Format (Future)

If adding webhooks later:

```json
{
  "event_type": "task_completed|workflow_failed|cost_alert",
  "timestamp": "2025-03-27T10:30:00Z",
  "data": {
    "workflow_id": "uuid",
    "task_id": "uuid",
    "status": "completed|failed",
    "reason": "All tests passing"
  }
}
```

---

## REST API Conventions (If Adding API Layer)

### Response Format
```json
{
  "status": "success|error",
  "data": {...},
  "error": null,
  "timestamp": "2025-03-27T10:30:00Z"
}
```

### Status Codes
- `200` - OK (request succeeded)
- `201` - Created (new resource)
- `400` - Bad Request (invalid input)
- `401` - Unauthorized (needs auth)
- `404` - Not Found (resource missing)
- `409` - Conflict (state mismatch)
- `500` - Internal Error (server error)

### Endpoints (Example)
```
POST /api/v1/workflows          - Create workflow
GET  /api/v1/workflows/{id}     - Get workflow status
PUT  /api/v1/workflows/{id}     - Update (pause, resume)
GET  /api/v1/workflows/{id}/tasks - List tasks
GET  /api/v1/tasks/{id}         - Get task details
POST /api/v1/tasks/{id}/approve - Approve task
```

---

## Naming Conventions

### Variables
- `task_id` - UUID of task
- `workflow_id` - UUID of workflow
- `agent_id` - String like "coder", "planner"
- `model_id` - String like "mistral:7b"
- `iteration_count` - Integer starting at 0

### Functions
- `execute_task()` - Main agent function
- `load_model()` - Load LLM
- `save_to_db()` - Persist state
- `validate_code()` - Check correctness
- `fallback_to_cloud()` - Use API backup

### Table Names
- `workflows` - Top-level requests
- `tasks` - Individual work items
- `task_logs` - Execution logs
- `task_decisions` - Agent decisions
- `agent_state` - Agent status
- `inference_costs` - API usage tracking

---

## Summary

**Golden Rules:**
1. Use standard AgentOutput format
2. Always log decisions with reasoning
3. Save state to database after every operation
4. Respect timeouts (fallback if needed)
5. Track costs for all cloud API calls
6. Use SQLAlchemy ORM (never raw SQL)
7. Transactions for multi-step operations
8. Structured logging (JSON format)

**Example Request Flow:**
```
Orchestrator sends task
  ↓
Agent reads task, context
  ↓
Agent processes (may call LLM)
  ↓
Agent validates output
  ↓
Agent saves to database
  ↓
Agent returns AgentOutput
  ↓
Orchestrator updates workflow state
```
