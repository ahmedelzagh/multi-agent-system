# Multi-Agent AI Development Pipeline

A collaborative AI software development system where multiple agents (Planner, Coder, Reviewer, Executor) work together to plan, build, review, test, and deploy code.

**Status**: MVP (v0.1.0) - Core workflow functional, ready for local testing

## ⭐ AI Governance Framework

This system uses a **governance-first approach** to ensure reliable, consistent agent behavior. All agents follow explicit rules and standards.

**Start here:** [`/ai/README.md`](./ai/README.md) - Index of all governance documents

Key documents:
- [`/ai/global.md`](./ai/global.md) - System-wide rules (VRAM, loops, error handling)
- [`/ai/code-style.md`](./ai/code-style.md) - Coding standards & conventions
- [`/ai/review.md`](./ai/review.md) - Code review criteria (Reviewer agent)
- [`/ai/agent-behavior.md`](./ai/agent-behavior.md) - How each agent should behave
- [`/ai/api-conventions.md`](./ai/api-conventions.md) - Data structures & protocols
- [`/ai/deploy.md`](./ai/deploy.md) - Deployment & monitoring process

**Why governance matters:** With explicit rules, agents produce consistent, predictable outputs. Without it, every task requires manual feedback loops.

## Features

- **Multi-Agent Architecture**: Planner, Coder, Reviewer, Executor work in concert
- **Local LLM Support**: Uses Ollama for local model execution (no cloud required)
- **Cloud Fallback**: Automatic fallback to Claude API if local inference fails
- **VRAM Optimized**: Efficient VRAM management for 12GB GPUs
- **Task DAG**: Planner creates dependency graphs for atomic tasks
- **Code Review**: Automatic validation and approval workflow
- **Decision Logging**: Tracks all decision-making for analysis
- **Web UI**: Streamlit dashboard for monitoring and control

## System Architecture

```
User Request
    ↓
[PLANNER] → Create task graph (DAG)
    ↓
    For each task (respecting dependencies):
    ├─→ [CODER] → Generate code
    │   ↓
    ├─→ [REVIEWER] → Validate code
    │   ↓
    └─→ [EXECUTOR] → Run tests & deploy
    ↓
Workflow Complete
```

## Quick Start

### Prerequisites

- Python 3.10+
- PostgreSQL 12+ (for task state)
- Ollama with models pre-downloaded
- 12GB+ GPU VRAM (tested on RTX 3060)

### Installation

1. **Clone and setup**:
```bash
cd f:\workspace\multi-agent-system
python -m venv venv
.\venv\Scripts\activate  # On Windows

# Or on macOS/Linux:
source venv/bin/activate
```

2. **Install dependencies**:
```bash
pip install -r requirements.txt
```

3. **Setup database**:
```bash
# Create PostgreSQL database
psql -U postgres -c "CREATE DATABASE multi_agent_dev;"

# Run migrations (when available)
python -m alembic upgrade head
```

4. **Download models**:
```bash
ollama pull mistral:7b
ollama pull mistral:7b-instruct
ollama pull phi:3
```

5. **Configure (optional)**:
```bash
# Copy and edit config
cp config/default.yaml config/local.yaml

# Edit config/local.yaml as needed
```

6. **Start Streamlit UI**:
```bash
streamlit run ui/streamlit_app.py
```

Open http://localhost:8501 in your browser

### Example Usage

1. **Navigate to "Create Workflow"**
2. **Enter a task**: "Build a REST API for user authentication with FastAPI"
3. **Configure settings**:
   - Run tests: ✓
   - Deploy to staging: ✓
4. **Click "Start Workflow"**
5. **Monitor in real-time** on the dashboard

## Project Structure

```
multi-agent-system/
├── config/
│   └── default.yaml          # Configuration with model settings
├── src/
│   ├── agents/               # Agent implementations
│   │   ├── base_agent.py     # Base class for all agents
│   │   ├── planner.py        # Task planning agent
│   │   ├── coder.py          # Code generation agent
│   │   ├── reviewer.py       # Code review agent
│   │   └── executor.py       # Test & deployment agent
│   ├── model_manager/
│   │   └── vram_manager.py   # VRAM tracking & model lifecycle
│   ├── orchestrator/
│   │   └── langgraph_workflow.py  # Workflow routing logic
│   ├── persistence/
│   │   └── database.py       # SQLAlchemy models
│   ├── project_context/
│   │   └── codebase_scanner.py    # Project analysis
│   └── utils/
│       ├── config.py         # Configuration management
│       ├── logging.py        # Logging setup
│       └── errors.py         # Custom exceptions
├── ui/
│   └── streamlit_app.py      # Web UI
├── tests/
│   ├── test_agents.py
│   ├── test_vram_manager.py
│   └── test_orchestrator.py
├── pyproject.toml            # Project metadata & dependencies
└── README.md                 # This file
```

## Configuration

### Models

Edit `config/default.yaml` to configure models:

```yaml
models:
  planner:
    model_id: "mistral:7b"
    vram_mb: 5500
    timeout_seconds: 30
    fallback_to_cloud: true
```

### VRAM Budget

```yaml
resources:
  vram_budget_mb: 11000  # RTX 3060 = max 12GB, leave 1GB headroom
  max_concurrent_agents: 2
```

### Cloud Fallback

```yaml
cloud_api:
  provider: "anthropic"
  api_key_env_var: "ANTHROPIC_API_KEY"
  fallback_on_local_timeout: true
  local_timeout_threshold: 15  # seconds
```

## Workflow States

- **PLANNING**: Planner creating task graph
- **IN_PROGRESS**: Tasks executing
- **COMPLETED**: All tasks successful
- **FAILED**: One or more tasks failed
- **PAUSED**: User paused workflow
- **ESCALATED**: Needs human intervention

## Task Types

- **PLAN**: Task breakdown and planning
- **CODE**: Code generation
- **REVIEW**: Code validation and approval
- **EXECUTE**: Testing and deployment

## Agents

### Planner
- **Model**: Mistral-7B (5500 MB VRAM)
- **Purpose**: Understand requirements, create task breakdown
- **Output**: Task DAG with dependencies
- **Timeout**: 30 seconds

### Coder
- **Model**: Mistral-7B-Instruct (5500 MB VRAM)
- **Purpose**: Generate code following project patterns
- **Output**: Code files with implementation
- **Timeout**: 60 seconds
- **Retries**: 2 max

### Reviewer
- **Model**: Mistral-7B-Instruct (5500 MB VRAM)
- **Purpose**: Validate code quality and spec compliance
- **Output**: Approval/rejection with detailed feedback
- **Timeout**: 30 seconds

### Executor
- **Model**: Phi-3 (2500 MB VRAM) - lightweight
- **Purpose**: Run tests and handle deployment
- **Output**: Test results and deployment status
- **Timeout**: 120 seconds

## Monitoring & Logs

### Real-time Logs

Access logs via Streamlit UI or:
```bash
tail -f logs/multi_agent.log
```

### Database

Query workflow history:
```sql
SELECT * FROM workflows ORDER BY created_at DESC LIMIT 10;
SELECT * FROM tasks WHERE workflow_id = 'abc-123' ORDER BY task_index;
SELECT * FROM task_logs WHERE task_id = 'def-456' ORDER BY created_at DESC;
```

### Metrics

- Task completion rate
- Average inference time
- Cost tracking (cloud API usage)
- VRAM utilization
- Agent success/failure rates

## Testing

```bash
# Run unit tests
pytest tests/ -v

# Run specific test
pytest tests/test_planner.py -v

# With coverage
pytest tests/ --cov=src --cov-report=html
```

## Troubleshooting

### OOM (Out of Memory) Errors

**Problem**: "torch.cuda.OutOfMemoryError"

**Solution**:
1. Check VRAM budget in `config/default.yaml`
2. Reduce `max_concurrent_agents` to 1
3. Use smaller models (Phi-3 instead of Mistral-7B)
4. Enable cloud fallback in config

### Ollama Connection Refused

**Problem**: "Connection refused" when connecting to Ollama

**Solution**:
```bash
# Make sure Ollama is running
ollama serve

# Check Ollama status
curl http://localhost:11434/api/tags

# Verify in config
# ollama.base_url: "http://localhost:11434"
```

### Model Not Found

**Problem**: "Model not found" error

**Solution**:
```bash
# List available models
ollama list

# Download needed model
ollama pull mistral:7b

# Pull models in config
ollama pull mistral:7b-instruct
ollama pull phi:3
```

### Database Connection Error

**Problem**: "psycopg2.OperationalError: could not connect to server"

**Solution**:
```bash
# Start PostgreSQL
# Windows: net start postgresql-x64-15
# macOS: brew services start postgresql
# Linux: sudo systemctl start postgresql

# Verify connection
psql -U multi_agent -d multi_agent_dev -h localhost
```

## Development

### Adding a New Agent

1. Create `src/agents/my_agent.py`
2. Inherit from `BaseAgent`
3. Implement `execute_task()`
4. Register in orchestrator

### Running Locally

```bash
# Development mode with auto-reload
streamlit run ui/streamlit_app.py -- --logger.level=debug

# With local debugging
python -m pdb ui/streamlit_app.py
```

### Profiling

```bash
# Profile inference performance
python -c "import cProfile; cProfile.run('...')"

# Memory profiling
pip install memory-profiler
python -m memory_profiler main.py
```

## Performance

Tested on RTX 3060 (12GB VRAM):

- **Planner inference**: ~8-15 seconds
- **Coder inference**: ~15-40 seconds
- **Reviewer inference**: ~5-10 seconds
- **Executor (local)**: ~2-5 seconds
- **End-to-end workflow**: ~2-4 minutes for small features

## Limitations (MVP)

- Models run sequentially (not parallel)
- Simple task decomposition heuristics
- Limited error recovery
- No web socket support (UI is polling-based)
- No distributed execution
- Limited to single local GPU

## Roadmap

### v0.2 (Week 3-4)
- [ ] Add iteration budgets and loop prevention
- [ ] Implement cloud fallback properly
- [ ] Better error handling and recovery
- [ ] Cost tracking interface
- [ ] Performance profiling

### v0.3 (Week 5-6)
- [ ] Model fine-tuning on codebase patterns
- [ ] Context optimization (file selection)
- [ ] Integration tests for full pipeline
- [ ] Better test generation

### v1.0 (Future)
- [ ] Parallel agent execution
- [ ] Multi-GPU support (Ray)
- [ ] React UI replacement
- [ ] VS Code extension
- [ ] Research Agent (API documentation)
- [ ] QA Agent (edge case testing)

## Contributing

1. Create a feature branch: `git checkout -b feature/my-feature`
2. Make changes and test locally
3. Commit: `git commit -m "Add my feature"`
4. Push and create a PR

## License

MIT License - See LICENSE file for details

## Support

- **Documentation**: https://github.com/user/multi-agent-system/wiki
- **Issues**: https://github.com/user/multi-agent-system/issues
- **Discussions**: https://github.com/user/multi-agent-system/discussions

## Acknowledgments

- LangGraph for orchestration inspiration
- Anthropic for Claude API
- Ollama for local model management
- FastAPI, SQLAlchemy, Streamlit for infrastructure

---

**Built with ❤️ using AI agents**
