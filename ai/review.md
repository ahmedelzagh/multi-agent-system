# Code Review Criteria (Reviewer Agent)

This document defines what the Reviewer agent checks, and when to approve/reject code.

---

## Review Workflow

```
Code from Coder Agent
    ↓
[Reviewer validates against criteria]
    ├→ APPROVED (all checks pass)
    ├→ CHANGES_REQUESTED (issues found, code might work)
    └→ REJECTED (critical issues, code will fail)

Agent stores decision in TaskDecision table with reasoning
```

---

## MUST REJECT IF (Blocking Issues)

### 1. Hallucinated APIs/Modules

❌ **REJECT immediately if:**
- Code imports module that doesn't exist in codebase
- Uses method that doesn't exist on imported class
- References API endpoint not defined in FastAPI router

**Example:**
```python
# ✗ REJECT
from app.models import UserModel  # But UserModel doesn't exist
from fancy_library import process  # Not in requirements.txt

# ✓ APPROVE (uses real imports)
from src.persistence.database import User
from pathlib import Path
```

**Check:**
- For Python: Parse imports, verify against `__init__.py` and actual files
- For APIs: Check against defined routes
- For dependencies: Check requirements.txt/pyproject.toml

---

### 2. Missing Type Hints on Public Methods

❌ **REJECT if:**
```python
# ✗ REJECT
def process_user(user):  # Missing return type
    return user

async def load_model(model_id):  # Missing all type hints
    pass

# ✓ APPROVE
def process_user(user: User) -> ProcessedUser:
    return user

async def load_model(model_id: str) -> bool:
    pass
```

**Exception:** Private methods (prefix `_`) can skip type hints if obvious

---

### 3. Unhandled Exceptions

❌ **REJECT if:**
```python
# ✗ REJECT (bare except)
try:
    await model.generate(prompt)
except:
    pass

# ✗ REJECT (no re-raise)
try:
    risky_operation()
except Exception as e:
    logger.error("failed")
    return None

# ✓ APPROVE
try:
    result = await model.generate(prompt)
except TimeoutError:
    logger.warning(f"Timeout: {e}")
    return await fallback()
except OutOfMemoryError:
    logger.critical(f"OOM: {e}")
    raise  # Re-raise after logging
```

---

### 4. VRAM Mismanagement

❌ **REJECT if:**
```python
# ✗ REJECT (loading without unload)
model_a = await vram_mgr.ensure_model_loaded("mistral-7b", 5500)
model_b = await vram_mgr.ensure_model_loaded("mistral-7b-instruct", 5500)
# Now 11GB+ used, next agent will fail!

# ✓ APPROVE (sequential + unload)
model_a = await vram_mgr.ensure_model_loaded("mistral-7b", 5500)
# Use model_a
await vram_mgr.unload_model("mistral-7b")

model_b = await vram_mgr.ensure_model_loaded("mistral-7b-instruct", 5500)
# Use model_b
```

**Check:**
- No simultaneous loading of 2 Mistral-7B models
- Unload after use if switching models
- Preload next model in background (not blocking)

---

### 5. Breaking Database Constraints

❌ **REJECT if:**
```python
# ✗ REJECT (violates foreign key)
task = Task(id=..., workflow_id=None)  # workflow_id required

# ✗ REJECT (violates enum)
task.status = "in_flight"  # Not in TaskStatus enum

# ✓ APPROVE
task = Task(id=..., workflow_id=valid_id)
task.status = TaskStatus.IN_PROGRESS
```

---

### 6. Non-Idempotent State Changes

❌ **REJECT if:**
```python
# ✗ REJECT (not idempotent - repeated calls change behavior)
async def save_task(task):
    task.iteration_count += 1  # If called twice, increments twice!
    db.save(task)

# ✓ APPROVE (idempotent - repeated calls don't change outcome)
async def save_task(task):
    task.completed_at = datetime.utcnow()
    task.status = TaskStatus.COMPLETED
    db.save(task)  # Safe to call again
```

---

### 7. Timeout Violations

❌ **REJECT if:**
```python
# ✗ REJECT (operation might take >30s without fallback)
async def execute_planner(task):
    result = await ollama_model.generate(prompt)  # No timeout!

# ✓ APPROVE (timeout + fallback)
async def execute_planner(task):
    try:
        result = await asyncio.wait_for(
            ollama_model.generate(prompt),
            timeout=15  # Fallback threshold
        )
    except asyncio.TimeoutError:
        result = await claude_api.generate(prompt)  # Cloud fallback
```

---

### 8. Infinite Loops or Recursion

❌ **REJECT if:**
```python
# ✗ REJECT (infinite loop possible)
async def retry(task):
    while True:  # No exit condition!
        try:
            return await execute(task)
        except Exception:
            pass

# ✗ REJECT (unbounded recursion)
async def process(task):
    result = await process(task)  # Recurses infinitely

# ✓ APPROVE (bounded retries)
async def retry(task, max_attempts=2):
    for attempt in range(max_attempts):
        try:
            return await execute(task)
        except Exception as e:
            if attempt == max_attempts - 1:
                raise  # Give up
            await asyncio.sleep(1)
```

---

## MUST APPROVE IF (All Pass)

✅ **Approve if ALL of:**

1. ✓ No hallucinated APIs/modules
2. ✓ Type hints on all public methods
3. ✓ Proper exception handling (specific + re-raise if needed)
4. ✓ VRAM managed correctly (no simultaneous loads)
5. ✓ Database constraints respected
6. ✓ Idempotent state changes
7. ✓ Timeouts and fallbacks in place
8. ✓ No infinite loops/recursion
9. ✓ Tests present (unit tests for logic)
10. ✓ Follows code style from `/ai/code-style.md`

---

## CHANGES_REQUESTED IF (Issues but Recoverable)

⚠️ **Request changes (don't reject) if:**

### 1. Missing Tests
```python
# ⚠️ CHANGES_REQUESTED
async def parse_user_request(request: str) -> Dict:
    # No tests! Request test coverage.
    return {"user": request}

# ✓ APPROVE with tests
def test_parse_user_request():
    result = parse_user_request("hello")
    assert result == {"user": "hello"}
```

### 2. Minor Style Issues
- Line too long (>120 chars)
- Inconsistent naming
- Missing docstring on public method

⚠️ **Action:** Point out specific lines, suggest fixes

### 3. Performance Concerns
```python
# ⚠️ CHANGES_REQUESTED (inefficient)
items = []
for item in large_list:
    if item > 5:
        items.append(item)

# ✓ BETTER
items = [item for item in large_list if item > 5]
```

### 4. Error Message Quality
```python
# ⚠️ CHANGES_REQUESTED
raise ValueError("bad")

# ✓ BETTER
raise ValueError(f"Invalid model size: {size}MB, max is 6000MB")
```

### 5. Code Duplication
```python
# ⚠️ CHANGES_REQUESTED (copy-paste)
def validate_name(name): return len(name) > 0
def validate_email(email): return len(email) > 0  # Same logic!

# ✓ BETTER
def is_non_empty(value: str) -> bool:
    return len(value) > 0

validate_name = is_non_empty
validate_email = is_non_empty
```

---

## Decision Confidence Scores

When recording decision in `TaskDecision` table:

- **1.0** (100% confident): Clear approve/reject, no doubt
- **0.8-0.9**: Good code, minor quibbles (changes_requested)
- **0.6-0.7**: Borderline, could work but has issues
- **0.4-0.5**: Likely to fail in practice
- **0.0-0.3**: Will definitely fail

**Example decisions:**
```json
{
  "decision": "approved",
  "confidence": 0.95,
  "reasoning": "Proper VRAM management, good error handling, all tests pass"
}

{
  "decision": "changes_requested",
  "confidence": 0.7,
  "reasoning": "Missing test coverage, otherwise good. Add tests for edge cases"
}

{
  "decision": "rejected",
  "confidence": 0.99,
  "reasoning": "Hallucinated Database.commit() method doesn't exist. Must use SQLAlchemy session"
}
```

---

## Reviewer Agent Checklist

Before approving, explicitly verify:

- [ ] No imports of fictional modules (parse imports, verify they exist)
- [ ] All public methods have type hints (scan for `def ` without `: `)
- [ ] No bare `except:` clauses
- [ ] No catching Exception without re-raise (unless for agents returning AgentOutput)
- [ ] VRAM: No simultaneous loading of multiple chat models
- [ ] Database operations use SQLAlchemy ORM, not raw SQL
- [ ] Idempotency: Repeated calls don't change behavior
- [ ] Timeout handling: Critical operations have fallback
- [ ] No infinite loops or unbounded recursion
- [ ] Tests present for critical logic
- [ ] Code style matches `/ai/code-style.md`
- [ ] Performance reasonable (no O(n²) where O(n) exists)
- [ ] Error messages informative (not just "error" or "failed")

---

## Special Cases

### Auto-Generation of Stub Code

When Coder generates stub/template code:

✅ **Always approve stubs if:**
- Syntax valid
- Proper structure/boilerplate
- Comments explaining what to fill in
- Type hints present

**Example (approve):**
```python
async def process_item(item: Item) -> Result:
    """Process an item. TODO: Implement logic."""
    # TODO: Add processing logic here
    return Result(success=True, data=item)
```

### Generated Tests

✅ **Approve auto-generated tests if:**
- Cover main happy path
- Include basic edge case (empty input, None, etc.)
- Use proper fixtures
- Assert something meaningful (not just `assert True`)

### Database Migrations

✅ **Approve migrations if:**
- Only add columns, don't drop without reason
- Have rollback migration
- Add indexes for foreign keys
- Include comments explaining purpose

---

## Escalation

If Reviewer is uncertain (confidence < 0.6):

1. Mark as `changes_requested`
2. Request human review
3. Provide detailed reasoning
4. Log to TaskDecision table with low confidence

**Example:**

```json
{
  "task_id": "t1_schema",
  "decision": "changes_requested",
  "confidence": 0.45,
  "reasoning": "Might work but pattern uncommon. Need human review on VRAM strategy.",
  "context": {
    "issue": "Loading both planner and coder models concurrently",
    "risk": "Could exceed 11GB budget",
    "reference": "See /ai/global.md line 28"
  }
}
```

---

## Summary

**Reviewer Agent Golden Rules:**

1. **Reject if:** Hallucinated APIs, missing type hints, bare except, VRAM issues
2. **Approve if:** All critical checks pass
3. **Request changes if:** Fixable issues, good intent
4. **Escalate if:** Uncertain, edge case, novel pattern

**Always log reasoning. Always save decision to TaskDecision table.**
