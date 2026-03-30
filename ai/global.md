# Multi-Agent AI System - Global Rules

## Core Principles

### 1. Architecture Foundation
- **Event-driven**: All tasks flow through PostgreSQL task queue
- **Stateless agents**: No agent maintains state; all state persists in database
- **Single responsibility**: Each agent has one job (Planner, Coder, Reviewer, Executor)
- **VRAM-aware**: Models must be explicitly loaded/unloaded via VRAMManager
- **Async-first**: All I/O operations use async/await

### 2. Critical Constraints

#### VRAM Management (HIGHEST PRIORITY)
- Never load 2 Mistral-7B models simultaneously (would exceed 12GB budget)
- Always check VRAM before loading: `await vram_manager.ensure_model_loaded(model_id, size_mb)`
- Unload model after use if next agent needs different model
- Preload next agent's model in background while current agent runs
- Budget: 11GB max (leave 1GB headroom on RTX 3060)

#### Loop Prevention (CRITICAL)
- Every task has `iteration_count` field in database
- Max 2 iterations per task before escalation to human
- On retry: Use different prompt approach (not identical)
- On 3rd failure: Mark task as `REQUIRES_INPUT`, escalate to human
- Log escalation reason for debugging

#### Agent Behavior (NON-NEGOTIABLE)
- All agents must inherit from `BaseAgent`
- All outputs must be `AgentOutput` dataclass with success/data/reasoning
- All decisions logged to `task_logs` table with reasoning
- All errors caught and returned as AgentOutput, not raised
- Timeouts: respect config timeouts, fallback to cloud API if exceeded

### 3. Code Standards

#### Python Version & Style
- **Minimum**: Python 3.10 (use type hints, match statements)
- **Type hints**: Required on all public methods
- **Async pattern**: Use async/await, not callbacks
- **Imports**: From specific modules, not wildcard
- **Line length**: Max 120 characters
- **Naming**: snake_case for functions, PascalCase for classes

#### Error Handling
- Never catch bare `Exception` without re-raising
- Catch specific exceptions
- Use custom exceptions from `src.utils.errors`
- Log errors with context: `self.log_error("message", error=e, data={...})`
- Return errors as `AgentOutput(success=False, ...)` not raised exceptions

#### Logging
- Use `loguru` logger, never `print()`
- Log format: `{timestamp} | {level} | {agent_id} | {message}`
- Include structured data: `log_debug("processed", data={"count": 5, "duration_ms": 100})`
- Levels: DEBUG (development), INFO (state changes), WARNING (issues), ERROR (failures)

### 4. Database Rules

#### Task State Machine
```
PENDING → ASSIGNED → IN_PROGRESS → COMPLETED/FAILED/REJECTED
```

#### Idempotency
- All agent operations must be idempotent
- If task already completed, return cached result
- If task in progress, agent should abort and wait (shouldn't happen)
- Save state after every operation: `status`, `output_data`, `completed_at`

#### Cost Tracking
- Log every inference: source (local/cloud), model, tokens, cost
- Track in `InferenceCost` table
- Alert if daily cost exceeds `DAILY_COST_BUDGET_USD`

### 5. Dependency Management

#### External APIs
- Claude API: Only fallback if local inference timeout > 15s
- Ollama: Must be running on `http://localhost:11434`
- PostgreSQL: Required for all state, migrations before startup

#### Models
- Planner: `mistral:7b` (5500MB)
- Coder: `mistral:7b-instruct` (5500MB)
- Reviewer: `mistral:7b-instruct` (5500MB)
- Executor: `phi:3` (2500MB)
- Never use models not in config

### 6. Security

#### Input Validation
- All user input: validate and sanitize
- File paths: use `Path` from `pathlib`, reject absolute paths outside project
- Model outputs: validate before processing (check for hallucinated APIs)
- Database queries: use SQLAlchemy ORM (never raw SQL)

#### Secrets
- Never log API keys, tokens, passwords
- Use environment variables, not hardcoded values
- `.env` files: Never commit, documented in `.env.example`

### 7. Performance Expectations

#### Inference Latency (RTX 3060)
- Planner: 8-15 seconds
- Coder: 15-40 seconds
- Reviewer: 5-10 seconds
- Executor: < 1 second
- Total per task: 30-70 seconds average

#### Timeouts
- Planner: 30 seconds (escalate to cloud at 15s)
- Coder: 60 seconds (escalate to cloud at 15s)
- Reviewer: 30 seconds
- Executor: 120 seconds
- Workflow: 30 minutes max per task

### 8. Testing Requirements

- All public methods: unit tests required
- Code generation: validate syntax before approval
- Database: use transactions, rollback on error
- Async code: use `pytest-asyncio`
- Coverage: 80%+ for critical paths

### 9. Git Commit Standards

- Format: `<type>: <description>` (conventional commits)
- Types: feat, fix, refactor, docs, chore, test
- One-liners: short and descriptive
- Atomic: one logical change per commit
- No force pushes to main

### 10. Phase-Based Rules

#### Phase 1 (Current - MVP)
- Focus on core workflow
- Models output stub data (not real LLM)
- Basic error handling
- In-memory state (pre-database)

#### Phase 2 (Hardening)
- Real LLM integration (Ollama)
- Cloud fallback (Claude API)
- Full database persistence
- Error recovery and iteration

#### Phase 3+ (Quality)
- Model fine-tuning
- Advanced context management
- Multi-agent parallelization
- Production deployment

---

## Checklist for All Agents

Before completing a task, agent must verify:

- [ ] Task state saved to database
- [ ] All errors caught and logged
- [ ] No VRAM leaks (models unloaded)
- [ ] Timeout respected (fallback to cloud if needed)
- [ ] Output validated (no hallucinations)
- [ ] Reasoning documented
- [ ] Cost logged if cloud API used
- [ ] Task marked complete/failed/escalated

---

## Decision Log

When agents make decisions, log to `TaskDecision` table:
- `decision_type`: approved, rejected, changes_requested, escalated
- `reasoning`: Why this decision
- `confidence`: 0.0-1.0 score
- `context_data`: Relevant info (code snippets, error messages, etc.)

---

## Escalation Path

If agent cannot complete task after max iterations:

1. Mark task as `REQUIRES_INPUT`
2. Log detailed reason to task_logs
3. Human reviews in UI
4. Human can: fix manually, provide feedback, or cancel

**Never loop indefinitely. Always escalate before iteration_count >= 3.**

---

## Review Process

All code output goes through this pipeline:

```
Code Generated by Coder
    ↓ [Reviewer validates]
    ├→ APPROVED: Code follows all rules
    ├→ CHANGES_REQUESTED: Issues found, feedback given
    └→ REJECTED: Critical issues, task fails

Never approve if:
- Hallucinated APIs or modules
- Missing type hints
- No error handling
- VRAM not managed
- Tests missing
- Code breaks existing functionality
```

---

## Reference

When prompting agents, include:
- Task specification (from Planner)
- Project context (from CodebaseScanner)
- Code style from `/ai/code-style.md`
- Review criteria from `/ai/review.md`
- API conventions from `/ai/api-conventions.md`

Example system prompt:
```
You are a code-generating AI agent. Follow these rules:
1. Read /ai/global.md for system principles
2. Read /ai/code-style.md for style
3. Always include type hints
4. Always include error handling
5. Never hallucinate APIs
6. Log your reasoning
```
