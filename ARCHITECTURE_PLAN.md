# Multi-Agent AI Software Development Pipeline - Implementation Plan

## Project Overview

Build a collaborative AI multi-agent system that simulates a small software development team (Planner, Coder, Reviewer, Executor) to assist with real development work on your local workstation.

**Hardware**: RTX 3060 12GB GPU, 32GB RAM (upgradeable)
**Users**: 1-4 (mostly non-concurrent)
**Goals**: Plan → Code → Review → Execute tasks autonomously with human checkpoints

---

## Architecture Summary

### Multi-Agent Team

| Agent | Role | Model | Key Responsibility |
|-------|------|-------|-------------------|
| **PLANNER** | Architect | Mistral-7B | Parse requirements, break into tasks, create DAG |
| **CODER** | Developer | Mistral-7B-Instruct | Generate code following project patterns |
| **REVIEWER** | QA Lead | Mistral-7B-Instruct | Verify spec compliance, code quality, tests |
| **EXECUTOR** | DevOps | Phi-3 (light) or Mistral-7B | Run tests, deploy, monitor |

### Coordination & Flow

```
User Request
    ↓
[PLANNER] generates task graph (DAG)
    ↓
For each task (respecting dependencies):
  [CODER] → generates code
    ↓
  [REVIEWER] → approves/rejects/requests changes
    ↓
  [EXECUTOR] → runs tests, deploys
    ↓
  [Loop detection]: max 2-3 iterations per task, then escalate to human
    ↓
Workflow complete or failed, log all decisions
```

**Execution Model**: Event-driven with hard checkpoints
- All state stored in PostgreSQL task queue
- Each agent reads task, writes output, transitions to next agent
- No direct agent-to-agent communication (reduces coupling)
- Human approval gates at critical points (code review, production deploy)

---

## Tech Stack & Tools

### Framework & Orchestration
- **LangGraph** (by LangChain team): Clear DAG routing, state management, type safety
  - Why: Better than CrewAI (less "magic"), better than AutoGen (less complex)
  - Replaces manual state machine with declarative graph definition

### Local Models & Inference
- **Ollama** for model management (Q4_K_M quantization for 7B models)
- **Mistral-7B** (5-6GB VRAM each, can run 2 concurrent)
- **Phi-3** (2GB VRAM, lightweight for Executor)
- **Cloud fallback**: Claude 3.5 Sonnet API (if local inference >15s or OOM)

### Persistence & State
- **PostgreSQL**: Task queue, agent state, decision logs, cost tracking
  - Simple polling (not message queues) suitable for 1-4 users
  - Excellent audit trail for debugging and learning

### User Interface (v1.0)
- **Streamlit**: Ship first version in <1 week
  - Pages: Dashboard (tasks), Create Task form, Settings, History
  - Live log viewing, real-time agent status, approve/reject decisions

### File Awareness
- **Git integration**: Scan git history, detect conventions, track changes
- **File system watcher**: Minimal tracking of project structure
- **Static analysis**: Parse imports, extract patterns without running code

### Resource Management
- **Custom ModelManager**: VRAM budget tracking, model swapping, OOM prevention
  - Track which models are loaded, their memory footprint
  - Auto-unload LRU model if new model needs space
  - Preload next agent's model while current agent runs

---

## Implementation Plan (MVP First, Iterate Later)

### Phase 1: Core Loop (Week 1-2)

**Goal**: Get a working end-to-end workflow running locally

#### Step 1: Project Structure
```
multi-agent-system/
├── pyproject.toml / requirements.txt
├── config/
│   ├── default.yaml (model paths, timeouts, API keys)
│   └── projects/ (per-project overrides)
├── src/
│   ├── orchestrator/
│   │   └── langgraph_workflow.py (core state machine)
│   ├── agents/
│   │   ├── base_agent.py (interface)
│   │   ├── planner.py
│   │   ├── coder.py
│   │   ├── reviewer.py
│   │   └── executor.py
│   ├── persistence/
│   │   ├── database.py (PostgreSQL models)
│   │   └── models.py (SQLAlchemy schemas)
│   ├── model_manager/
│   │   ├── vram_manager.py (VRAM budget, model loading)
│   │   └── hybrid_inference.py (local + cloud fallback)
│   ├── project_context/
│   │   └── codebase_scanner.py (git, file structure, patterns)
│   └── utils/
│       ├── logging.py (structured logging)
│       └── errors.py (custom exceptions)
├── ui/
│   ├── streamlit_app.py (main app)
│   └── pages/ (dashboard, create task, settings, history)
└── tests/
    ├── test_orchestrator.py
    ├── test_agents.py
    └── test_vram_manager.py
```

#### Step 2: Setup & Dependencies
- **Create pyproject.toml** with minimal dependencies:
  - `langgraph`, `langchain-core`, `langchain-community`
  - `sqlalchemy`, `psycopg2-binary` (PostgreSQL)
  - `ollama` (client library)
  - `streamlit`
  - `pydantic` (validation, config management)
  - `anthropic` (Claude API for fallback)

#### Step 3: Database Schema
- Create PostgreSQL migrations for:
  - `workflows` (id, user_id, request, status, task_graph, timestamps)
  - `tasks` (id, workflow_id, type, status, assigned_agent, input, output, iteration_count)
  - `task_logs` (task_id, agent_id, level, message, timestamp)
  - `agent_state` (agent_id, status, current_task, vram_used, last_heartbeat)
  - `inference_costs` (timestamp, source, model, tokens, cost_usd)

#### Step 4: Orchestrator (LangGraph Workflow)
Define the state machine:
```python
class WorkflowState:
    workflow_id: str
    task_graph: Dict  # DAG from Planner
    current_task: Task
    completed_tasks: List[str]
    failed_tasks: List[str]
    iteration_count: int

# Define conditional routing
def route_next_step(state) -> str:
    if state.failed_tasks:
        return "escalate_to_human"
    next_task = get_next_pending_task(state.task_graph, state.completed_tasks)
    if not next_task:
        return "workflow_complete"
    return f"route_to_{next_task.type}"  # route_to_planner, route_to_coder, etc.

# Build graph
graph = StateGraph(WorkflowState)
graph.add_node("planner", planner_node)
graph.add_node("coder", coder_node)
graph.add_node("reviewer", reviewer_node)
graph.add_node("executor", executor_node)
graph.add_conditional_edges("start", route_next_step)
```

---

## Critical Implementation Details

### VRAM Management (Most Important)

**Challenge**: Mistral-7B Q4 ≈ 5GB VRAM. Two agents running = 10GB. RTX 3060 = 12GB. Needs careful management.

**Solution**:
1. **Sequential by default**: Planner finishes → unload → load Coder
2. **Preload next model**: While Coder running, preload Reviewer in background (async)
3. **LRU eviction**: If new model needs space, unload least recently used
4. **Fallback**: If can't fit two models, use cloud API for expensive operations

### Preventing Infinite Loops

**Strategy**: Explicit budgets, diversity, human escalation

1. **Iteration counter**: Each task has `iteration_count` (0-2 max)
   - Coder tries once → rejected
   - Coder tries again (different prompt approach) → still rejected
   - Escalate to human: "Task t1_schema: Code generation failed after 2 attempts. Review below:"

2. **Prompt diversity on retry**:
   - Attempt 1: "Implement X using best practices"
   - Attempt 2: "Implement X prioritizing simplicity and correctness"
   - Attempt 3: (don't do this, escalate instead)

### Cloud Fallback (Claude API)

**When to use**:
1. Local inference timeout (>15s)
2. Local model OOM
3. User manual override (UI checkbox: "Use best quality model")

**Cost tracking**:
- Log every inference: source, model, tokens, cost
- Alert if daily cost exceeds budget (set to $5-10/day initially)
- Report monthly breakdown

---

## Hardware Upgrade Path

### Phase 1 (Current): RTX 3060 12GB
- Run 1-2 agents sequentially
- Models: Mistral-7B (5-6GB each)
- Bottleneck: VRAM and inference latency
- Throughput: ~3-5 small workflows/day

### Phase 2 (Future): RTX 4070/4090 24GB
- Run 3 agents in semi-parallel
- Models: Mistral-7B + Llama-2-13B for Planner (better reasoning)
- Throughput: ~15-20 workflows/day

### Phase 3 (Future): Multi-GPU
- Spread agents across 2-3 GPUs
- Each GPU handles dedicated agent(s)
- No model swapping, pure parallelism
- Use Ray or vLLM for orchestration
- Throughput: 50-100+ workflows/day

---

## Success Criteria (After 20 workflows)

- Planner accuracy > 80% (tasks planned correctly)
- Code approval rate > 60% (most code acceptable on first try)
- Mean iteration count < 1.5 (most tasks don't loop)
- Hallucination rate < 10% (rare mistakes)
- Average workflow time < 1 hour for small features

---

## Next Steps After Approval

1. Create project structure with pyproject.toml
2. Setup PostgreSQL and migrations
3. Build LangGraph orchestrator skeleton
4. Implement BaseAgent and 4 agents (basic versions)
5. Build Streamlit UI
6. Integrate, test, iterate

**Estimated time to working MVP**: 2 weeks (part-time) to 1 week (full-time)
