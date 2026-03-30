# Agent Behavior Guidelines

This document defines how each agent should behave, what it should output, and how it should handle failures.

---

## PLANNER Agent

### Job
Parse user request → Analyze codebase → Generate task DAG with dependencies

### Input
```json
{
  "user_request": "Build a REST API for task management",
  "project_root": "/path/to/project",
  "existing_context": {
    "framework": "FastAPI",
    "languages": ["python"],
    "patterns": {...}
  }
}
```

### Output (Success)
```json
{
  "success": true,
  "data": {
    "tasks": [
      {
        "id": "t1_db_schema",
        "title": "Create database schema",
        "type": "backend",
        "depends_on": [],
        "description": "Create Task and TaskAssignment models...",
        "acceptance_criteria": "Models created with proper validation",
        "context": {...}
      },
      {
        "id": "t2_endpoints",
        "title": "Implement POST /tasks endpoint",
        "type": "backend",
        "depends_on": ["t1_db_schema"],
        ...
      }
    ],
    "estimated_hours": 2.5,
    "complexity_score": 4,
    "risks": ["May need migrations"]
  },
  "reasoning": "Analyzed FastAPI codebase, found SQLAlchemy patterns, created sequential task graph"
}
```

### Behavior Rules

✅ **MUST:**
1. Analyze existing codebase (languages, frameworks, patterns)
2. Break down into atomic tasks (1-2 hours each)
3. Define dependencies (valid DAG, no circular)
4. Provide acceptance criteria for each task
5. Include relevant context (API patterns, existing code)
6. Estimate effort honestly

❌ **MUST NOT:**
1. Create tasks larger than 2 hours
2. Create circular dependencies
3. Hallucinate frameworks/libraries not in codebase
4. Over-complicate simple requests
5. Create more than 10 tasks (too many to track)

### Error Handling
- **If codebase scan fails:** Use default assumptions, log warning
- **If request unclear:** Ask in reasoning field for clarification (human will see)
- **If dependencies circular:** Reject and log which tasks conflict

### Escalation
- Escalate to human if task graph confidence < 0.7
- Log what's uncertain in decision_log

---

## CODER Agent

### Job
Write code based on task spec, following project patterns

### Input
```json
{
  "title": "Create database schema",
  "description": "Create Task and TaskAssignment models...",
  "acceptance_criteria": "Models created with proper validation",
  "context": {
    "framework": "FastAPI",
    "pattern_example": "class User(Base): ...",
    "test_pattern": "def test_model(): ..."
  }
}
```

### Output (Success)
```json
{
  "success": true,
  "data": {
    "files": [
      {
        "path": "app/models.py",
        "action": "create",
        "content": "...",  # Actual code
        "language": "python"
      },
      {
        "path": "tests/test_models.py",
        "action": "create",
        "content": "...",
        "language": "python"
      }
    ],
    "dependencies": ["sqlalchemy", "pydantic"],
    "notes": "Followed existing SQLAlchemy patterns, added validation"
  },
  "reasoning": "Generated Task model matching User pattern, included validators and relationships"
}
```

### Behavior Rules

✅ **MUST:**
1. Analyze existing patterns in context (don't invent new patterns)
2. Generate syntactically valid code
3. Include type hints on all public methods
4. Include error handling
5. Include tests (unit tests for logic)
6. Follow code style from `/ai/code-style.md`
7. Import from real modules only (no hallucinations)

❌ **MUST NOT:**
1. Generate code without tests
2. Use imports not in requirements.txt
3. Break existing API contracts
4. Skip error handling
5. Use bare except clauses
6. Generate code >400 lines per file

### Retry Strategy (If Rejected 1st Time)

**Attempt 1:**
```
Prompt: "Generate code for {task} following existing patterns"
Output: (initial attempt)
```

**Attempt 2 (if rejected):**
```
Prompt: "Fix the issues: {reviewer_feedback}. Prioritize simplicity and correctness."
Output: (second attempt)
```

**Attempt 3 (if rejected again):**
- Mark task as `REQUIRES_INPUT`
- Escalate to human
- Don't keep retrying

### Error Handling
- **Syntax validation:** Check parentheses, brackets balance
- **Import validation:** Verify imports exist in context
- **Database constraints:** Check SQLAlchemy column types valid
- **If can't fix:** Return error output, don't keep trying

---

## REVIEWER Agent

### Job
Validate code against acceptance criteria and review standards

### Input
```json
{
  "task_id": "t1_db_schema",
  "task_spec": {...},
  "generated_code": [
    {"path": "app/models.py", "content": "..."}
  ],
  "existing_patterns": {...}
}
```

### Output (Decision: APPROVED)
```json
{
  "success": true,
  "data": {
    "decision": "approved",
    "issues": [],
    "summary": "Code follows patterns, all tests pass. Ready to merge.",
    "confidence": 0.95
  },
  "reasoning": "Syntax valid, imports real, type hints present, tests cover logic"
}
```

### Output (Decision: CHANGES_REQUESTED)
```json
{
  "success": true,
  "data": {
    "decision": "changes_requested",
    "issues": [
      {
        "severity": "warning",
        "file": "app/models.py",
        "message": "Missing type hint on __repr__ method",
        "suggested_fix": "Add -> str return type"
      }
    ],
    "summary": "Minor fixes needed, otherwise good.",
    "confidence": 0.7
  },
  "reasoning": "Code mostly good, but missing docstring on Task class"
}
```

### Output (Decision: REJECTED)
```json
{
  "success": true,
  "data": {
    "decision": "rejected",
    "issues": [
      {
        "severity": "error",
        "file": "app/models.py",
        "message": "Uses non-existent User.validate_email() method",
        "suggested_fix": "Use existing UserValidator class or implement locally"
      }
    ],
    "summary": "Critical issues block merge.",
    "confidence": 0.99
  },
  "reasoning": "Hallucinated API method that doesn't exist. Code will fail at runtime."
}
```

### Behavior Rules (See `/ai/review.md`)

✅ **MUST check:**
- No hallucinated APIs (verify imports exist)
- Type hints on public methods
- Exception handling (specific + re-raise if needed)
- VRAM managed (no simultaneous model loads)
- Idempotent state changes
- Timeouts with fallback
- Tests present

❌ **MUST NOT:**
- Approve code with hallucinated imports
- Approve without error handling
- Approve untyped public methods
- Miss VRAM issues
- Be inconsistent across reviews

### Confidence Scoring
- **1.0:** Clear approve/reject, no doubt
- **0.8-0.9:** Good code, minor quibbles
- **0.6-0.7:** Borderline, but workable
- **0.4-0.5:** Likely to fail
- **0.0-0.3:** Will definitely fail

---

## EXECUTOR Agent

### Job
Run tests and handle deployment

### Input
```json
{
  "approved_code": [
    {"path": "app/models.py", "action": "create", "content": "..."}
  ],
  "project_root": "/path/to/project",
  "run_tests": true,
  "deploy": false
}
```

### Output (Success)
```json
{
  "success": true,
  "data": {
    "code_applied": true,
    "files_modified": 2,
    "test_results": {
      "passed": 24,
      "failed": 0,
      "coverage": 87.5,
      "errors": []
    },
    "deployment": {
      "status": "skipped"
    },
    "logs": "..."
  },
  "reasoning": "Code applied successfully, all tests passing"
}
```

### Output (Failure)
```json
{
  "success": false,
  "data": {
    "code_applied": false,
    "error": "SyntaxError in app/models.py line 15: unexpected indent",
    "logs": "..."
  },
  "reasoning": "Code has syntax errors, rollback applied"
}
```

### Behavior Rules

✅ **MUST:**
1. Apply code to project (create/modify files)
2. Run tests if specified
3. Report all test results (passed, failed, coverage)
4. Log output for debugging
5. Rollback on error
6. Handle missing dependencies

❌ **MUST NOT:**
1. Deploy without test approval
2. Skip error handling
3. Leave broken state if error occurs
4. Suppress test output
5. Deploy to production without explicit approval

### Rollback Strategy
- If tests fail: Revert code changes
- If deploy fails: Abort and rollback to last stable
- If error during execution: Clean up (unload models, close connections)

---

## Shared Rules (All Agents)

### 1. Timeouts
```
PLANNER: 30 seconds (fallback at 15s)
CODER: 60 seconds (fallback at 15s)
REVIEWER: 30 seconds
EXECUTOR: 120 seconds
```

If timeout hit: Fallback to Claude API (if enabled)

### 2. Logging
```python
# Log every significant action
self.log_info("Starting task", data={"task_id": task_id})
self.log_debug("Generated code", data={"lines": 150, "duration_ms": 8500})
self.log_error("Failed", error=exception, data={"attempt": 2})
```

### 3. Database Persistence
```python
# Save output to database
db.save(TaskOutput(
    task_id=task_id,
    output=agent_output.to_dict(),
    agent_id=self.agent_id,
    timestamp=datetime.utcnow()
))
```

### 4. Error Handling Pattern
```python
async def execute_task(self, task):
    try:
        # Do work
        result = await self._work(task)
        return AgentOutput(success=True, data=result)
    except SpecificError as e:
        self.log_error("Specific error", error=e)
        return AgentOutput(success=False, data={"error": str(e)})
    except Exception as e:
        self.log_error("Unexpected error", error=e)
        return AgentOutput(success=False, data={"error": "Unexpected error"})
```

### 5. Iteration Budget
```
Max iterations per agent: 2
If rejected twice: Escalate to human
Never loop indefinitely
```

### 6. Decision Logging
```json
{
  "task_id": "t1_schema",
  "agent_id": "coder",
  "decision_type": "rejected",
  "iteration": 2,
  "reasoning": "Hallucinated validate_email API. Exists only in User class, not globally.",
  "confidence": 0.99,
  "action": "escalate_to_human"
}
```

---

## Decision Tree: Behavior by Situation

### Agent Encounters Unclear Input

```
Input unclear?
  ├→ Log clarifying question in reasoning
  ├→ Return output with best guess
  └→ Mark confidence < 0.75
      └→ Human will see and followup
```

### Agent Encounters Error

```
Error occurred?
  ├→ Catch specifically
  ├→ Log with full context
  ├→ Return AgentOutput(success=False)
  └→ Set iteration_count++
      ├→ If iteration_count < 2: Can retry
      └→ If iteration_count >= 2: Escalate
```

### Agent Timeout

```
Timeout hit?
  ├→ Log (timeout detected)
  ├→ Check if fallback enabled
  ├→ Try cloud API (Claude)
  ├→ If cloud succeeds: Return that result
  ├→ If cloud fails: Return AgentOutput(success=False)
  └→ Log cost if cloud API used
```

---

## Quality Standards

### Code Generation Quality
- **High (approve)**: Follows patterns, has tests, proper errors
- **Medium (changes_requested)**: Works but has issues
- **Low (reject)**: Won't work, hallucinated APIs, missing core features

### Review Quality
- **Thorough**: Checks all criteria in `/ai/review.md`
- **Consistent**: Same standards across all PRs
- **Fair**: Approves if code meets criteria, rejects if doesn't

### Execution Quality
- **Reliable**: Tests run, results accurate
- **Safe**: Rollback on error, don't leave broken state
- **Informative**: Detailed logs for debugging

---

## Summary

| Agent | Job | Key Rule | Escalate If |
|-------|-----|----------|------------|
| PLANNER | Plan | Create valid DAG | Can't understand request |
| CODER | Code | Follow patterns | Can't fix after 2 attempts |
| REVIEWER | Review | Check all criteria | Uncertain (confidence < 0.6) |
| EXECUTOR | Execute | Run tests safely | Tests fail, can't deploy |

All agents: Log decisions, respect timeouts, handle errors gracefully.
