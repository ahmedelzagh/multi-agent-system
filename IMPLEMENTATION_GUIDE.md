# Implementation Guide: Integrating Governance with Agents

This guide explains how to integrate the AI governance framework with your agent implementations.

---

## Overview

Your codebase now has two layers:

1. **Code Layer** (`/src/`) - Agent implementations, database models, orchestration
2. **Governance Layer** (`/ai/`) - Rules, standards, decision criteria

The governance layer guides how agents should behave. The code layer implements the behavior.

---

## How It Works

### 1. Agent Initialization

When an agent starts:

```python
class BaseAgent:
    async def initialize(self):
        # 1. Load governance rules
        self.global_rules = load_file("ai/global.md")
        self.agent_behavior = load_file("ai/agent-behavior.md")

        # 2. Load role-specific rules
        if self.agent_id == "coder":
            self.code_style = load_file("ai/code-style.md")
        elif self.agent_id == "reviewer":
            self.review_criteria = load_file("ai/review.md")
        elif self.agent_id == "executor":
            self.deploy_rules = load_file("ai/deploy.md")

        # 3. Initialize models, connections
        self.vram_manager = await get_vram_manager()
```

### 2. Task Execution

When executing a task:

```python
async def execute_task(self, task):
    # 1. Read governance rules
    max_iterations = parse_global_md("max iterations per task")

    # 2. Execute following rules
    for attempt in range(max_iterations):
        try:
            output = await self._do_work(task)

            # 3. Log decision with reasoning (required by governance)
            await self._log_decision(output, reasoning="...")

            return output
        except Exception as e:
            # 4. Handle error following agent-behavior rules
            if attempt < max_iterations - 1:
                await self._retry_with_different_approach()
            else:
                await self._escalate_to_human()
```

### 3. Code Review

Reviewer agent workflow:

```python
async def execute_task(self, task):
    # Load review criteria
    review_checklist = parse_file("ai/review.md")

    # Execute all checks
    for check in review_checklist.must_reject_if:
        if check_fails(generated_code):
            return AgentOutput(
                success=True,
                data={"decision": "rejected"},
                reasoning=f"Failed check: {check.message}"
            )

    # If all pass
    return AgentOutput(
        success=True,
        data={"decision": "approved"},
        reasoning="All review criteria passed"
    )
```

---

## File Integration Points

### For Each Agent

#### Planner Agent
```python
# src/agents/planner.py

class PlannerAgent(BaseAgent):
    async def execute_task(self, task):
        # Reference: ai/global.md - Architecture principles
        # Reference: ai/agent-behavior.md - Planner section
        # Reference: ai/api-conventions.md - Task output format

        # Must follow:
        # - Create valid task DAG (no circular dependencies)
        # - Atomic tasks (1-2 hours each)
        # - Clear acceptance criteria
        # - Confidence scoring
        pass
```

#### Coder Agent
```python
# src/agents/coder.py

class CoderAgent(BaseAgent):
    async def execute_task(self, task):
        # Reference: ai/code-style.md - Code formatting
        # Reference: ai/agent-behavior.md - Coder section
        # Reference: ai/global.md - Type hints, error handling

        # Must follow:
        # - Type hints on all public methods
        # - Proper exception handling
        # - Tests for generated code
        # - Follow existing project patterns
        pass
```

#### Reviewer Agent
```python
# src/agents/reviewer.py

class ReviewerAgent(BaseAgent):
    async def execute_task(self, task):
        # Reference: ai/review.md - CRITICAL, must follow exactly
        # Reference: ai/agent-behavior.md - Reviewer section
        # Reference: ai/code-style.md - Style checks

        # Explicit checklist from ai/review.md:
        issues = []

        # MUST REJECT IF:
        issues.extend(check_hallucinations(code))
        issues.extend(check_type_hints(code))
        issues.extend(check_exception_handling(code))
        issues.extend(check_vram_management(code))
        # ... etc

        if critical_issues:
            return rejected()
        return approved() if no_issues else changes_requested()
```

#### Executor Agent
```python
# src/agents/executor.py

class ExecutorAgent(BaseAgent):
    async def execute_task(self, task):
        # Reference: ai/deploy.md - Deployment process
        # Reference: ai/agent-behavior.md - Executor section
        # Reference: ai/api-conventions.md - Test result format

        # Must follow:
        # - Run full test suite
        # - Report detailed results
        # - Only deploy if tests pass
        # - Rollback on failure
        pass
```

---

## Implementation Checklist

### Phase 1: Read & Understand
- [ ] Read `/ai/README.md` (overview)
- [ ] Read `/ai/global.md` (system rules)
- [ ] Read agent-specific files (your role)
- [ ] Understand critical constraints (VRAM, loops, etc.)

### Phase 2: Implement Governance Checks
For each agent:
- [ ] Load governance files at initialization
- [ ] Parse key rules (timeouts, budgets, limits)
- [ ] Implement checks from governance
- [ ] Add governance references in code comments
- [ ] Log all decisions with reasoning

Example code:
```python
# In BaseAgent or each agent
async def initialize(self):
    await super().initialize()

    # Load governance
    self.governance = {
        "global": parse_yaml("ai/global.md"),
        "behaviors": parse_yaml("ai/agent-behavior.md"),
    }

    if self.agent_id == "reviewer":
        self.review_criteria = self.parse_checklist("ai/review.md")
```

### Phase 3: Review Integration
For Reviewer agent (CRITICAL):
- [ ] Create explicit checklist from ai/review.md
- [ ] Check hallucinated imports first
- [ ] Check type hints
- [ ] Check error handling
- [ ] Check VRAM management
- [ ] Return decision with confidence score
- [ ] Log decision with full reasoning

### Phase 4: Testing
- [ ] Test agents follow governance rules
- [ ] Test VRAM constraints enforced
- [ ] Test iteration limits respected
- [ ] Test error handling patterns
- [ ] Test decision logging works

---

## Code Template: Governance-Aware Agent

Here's a template for implementing governance in agents:

```python
from pathlib import Path
from loguru import logger
from src.agents.base_agent import BaseAgent, AgentOutput

class GovernanceAwareAgent(BaseAgent):
    """Agent that reads and follows governance rules."""

    def __init__(self, agent_id: str, model_id: str, config: Dict):
        super().__init__(agent_id, model_id, config)
        self.governance = {}
        self.review_checklist = None

    async def initialize(self):
        """Load governance files."""
        await super().initialize()

        # Load global rules
        global_file = Path("ai/global.md")
        if global_file.exists():
            self.governance["global"] = global_file.read_text()
            logger.info(f"Loaded global governance ({len(self.governance['global'])} chars)")

        # Load agent-specific rules
        if self.agent_id == "reviewer":
            review_file = Path("ai/review.md")
            if review_file.exists():
                self.review_checklist = self._parse_checklist(review_file.read_text())
                logger.info(f"Loaded {len(self.review_checklist)} review criteria")

    async def execute_task(self, task) -> AgentOutput:
        """Execute task while respecting governance."""

        try:
            # 1. Check iteration budget
            max_iterations = self._get_max_iterations()
            if task.iteration_count >= max_iterations:
                return self._escalate(f"Max iterations ({max_iterations}) exceeded")

            # 2. Load model (respecting VRAM rules)
            await self.load_model()  # Handled by VRAMManager

            # 3. Execute task
            output = await self._do_work(task)

            # 4. Validate output against governance
            validation = self._validate_output(output)
            if not validation["valid"]:
                return AgentOutput(
                    success=False,
                    data={"error": validation["error"]},
                    reasoning=f"Output validation failed: {validation['error']}"
                )

            # 5. Log decision
            await self._save_decision(output, confidence=0.9)

            return output

        except Exception as e:
            self.log_error("Task failed", error=e)
            return self.create_error_output(str(e))
        finally:
            # 6. Cleanup (unload models, close connections)
            await self.cleanup()

    def _get_max_iterations(self) -> int:
        """Get max iterations from governance."""
        # Parse from ai/global.md
        return self.config.get("max_iterations", 2)

    def _parse_checklist(self, markdown: str) -> List[Dict]:
        """Parse review checklist from markdown."""
        # Simple parser - extract bullet points under "MUST REJECT IF"
        items = []
        in_section = False
        for line in markdown.split("\n"):
            if "MUST REJECT IF" in line:
                in_section = True
            elif in_section and line.startswith("- "):
                items.append({"type": "must_reject", "text": line[2:]})
            elif in_section and line.startswith("\n"):
                break
        return items

    def _validate_output(self, output) -> Dict:
        """Validate output against governance rules."""
        # Check for rules in ai/global.md
        errors = []

        # Must have reasoning
        if not output.reasoning:
            errors.append("Missing reasoning (required by global.md)")

        # Must have proper types
        if not isinstance(output.success, bool):
            errors.append("success must be boolean")

        return {
            "valid": len(errors) == 0,
            "error": "; ".join(errors)
        }

    async def _save_decision(self, output: AgentOutput, confidence: float):
        """Save decision to database (required by governance)."""
        # Save to TaskDecision table
        logger.info(f"Saving decision: {output.reasoning[:50]}...")
```

---

## Governance Compliance Checklist

Print this out and use as you implement:

```
Agent: ____________________

Initialization:
  [ ] Read ai/global.md
  [ ] Read ai/agent-behavior.md
  [ ] Read ai/<role>.md (if applicable)
  [ ] Load governance files
  [ ] Parse key rules

Implementation:
  [ ] Follow code style from ai/code-style.md
  [ ] Implement error handling per ai/global.md
  [ ] Set iteration limits per ai/global.md
  [ ] Implement timeout handling per ai/global.md
  [ ] Log all decisions with reasoning
  [ ] Save state to database after operations

For Reviewer specifically:
  [ ] Load ai/review.md checklist
  [ ] Check all "MUST REJECT IF" items
  [ ] Check all "MUST APPROVE IF" items
  [ ] Return decision with confidence
  [ ] Log detailed reasoning

Testing:
  [ ] Test governance rules enforced
  [ ] Test error handling works
  [ ] Test iteration limits respected
  [ ] Test VRAM managed correctly
  [ ] Test decisions logged properly
```

---

## Governance File Format (How to Parse)

All governance files are markdown. To parse them in code:

```python
def parse_governance_file(path: str) -> Dict:
    """Parse governance markdown into structured data."""

    with open(path) as f:
        content = f.read()

    sections = {}
    current_section = None

    for line in content.split("\n"):
        if line.startswith("# "):  # H1
            current_section = line[2:].strip()
            sections[current_section] = []
        elif line.startswith("- "):  # Bullet
            if current_section:
                sections[current_section].append(line[2:].strip())
        elif line.startswith("```"):  # Code block
            # Handle code
            pass

    return sections

# Usage
rules = parse_governance_file("ai/global.md")
max_iterations = extract_number(rules["Loop Prevention"][0])  # "Max iterations: 2"
```

---

## Phase 2 Roadmap

After Phase 1 (core implementation), integrate governance fully:

1. **Update BaseAgent** (2-4 hours)
   - Load governance files at init
   - Implement governance-aware methods
   - Add governance references in logging

2. **Update Planner Agent** (2-3 hours)
   - Implement ai/global.md rules
   - Follow ai/agent-behavior.md Planner section
   - Test task DAG validation

3. **Update Coder Agent** (2-3 hours)
   - Implement ai/code-style.md checks
   - Validate type hints, error handling
   - Test code generation output

4. **Update Reviewer Agent** (3-4 hours - CRITICAL)
   - Implement full ai/review.md checklist
   - Create must_reject_if checks
   - Create must_approve_if checks
   - Test review decisions

5. **Update Executor Agent** (2-3 hours)
   - Implement ai/deploy.md rules
   - Test rollback on failure
   - Verify test reporting

6. **Testing** (4-6 hours)
   - Unit tests for governance compliance
   - Integration tests for full workflow
   - Verify governance rules enforced

**Total Phase 2 time:** ~20-25 hours (achievable in 1 week part-time)

---

## Summary

**Key points:**

1. **Governance is the spec** - It defines correct behavior
2. **Code implements governance** - Agents read and follow rules
3. **Reviewer is critical** - It enforces standards for everyone
4. **Logging is required** - Every decision must be logged with reasoning
5. **Escalation is safety** - Loop limits force escalation to human

**To integrate:**
1. Update agent initialization to load governance files
2. Implement explicit checks for critical rules
3. Update Reviewer agent with full checklist from ai/review.md
4. Add governance references in code comments
5. Test that rules are enforced

---

**Next:** Read `/ai/README.md` to understand which file applies to your agent.
