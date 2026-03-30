# AI Governance Framework

This directory contains the complete governance structure for the multi-agent development system. It defines rules, standards, and expectations that all agents must follow.

---

## 📋 Quick Links

| Document | Purpose | Audience |
|----------|---------|----------|
| **[global.md](./global.md)** | System-wide rules & principles | All agents, engineers |
| **[code-style.md](./code-style.md)** | Code formatting & conventions | Coder, Reviewer agents |
| **[review.md](./review.md)** | Code review criteria & standards | Reviewer agent (CRITICAL) |
| **[agent-behavior.md](./agent-behavior.md)** | How each agent should behave | All agents |
| **[api-conventions.md](./api-conventions.md)** | Data structures, formats, protocols | All agents |
| **[deploy.md](./deploy.md)** | Deployment process & monitoring | Executor agent, operators |

---

## 🎯 How to Use This Framework

### For Agents

**Every agent must:**
1. Read `global.md` at initialization
2. Follow rules specific to their role:
   - Planner: Follow `global.md`, `agent-behavior.md`
   - Coder: Follow `code-style.md`, `agent-behavior.md`
   - Reviewer: **Read `review.md` first** (critical checks)
   - Executor: Follow `deploy.md`, `agent-behavior.md`
3. Log all decisions with reasoning
4. Respect iteration limits
5. Save state to database after every operation

### For Engineers (You)

**When making changes:**
1. Update relevant file(s) in `/ai/`
2. Notify agents to re-read (trigger re-initialization)
3. Document breaking changes in version notes
4. Update main README if architectural change

### For Code Review

**Use `/ai/review.md` as checklist** - it defines exactly what to approve/reject.

---

## 🚀 Getting Started

### Step 1: Read the System Rules
```bash
cat global.md
```
Understand core principles: VRAM management, loop prevention, agent responsibilities.

### Step 2: Learn Your Role
- **Planner?** → Read `agent-behavior.md` Planner section
- **Coder?** → Read `code-style.md` + `agent-behavior.md` Coder section
- **Reviewer?** → Read `review.md` (top priority!)
- **Executor?** → Read `deploy.md` + `agent-behavior.md` Executor section

### Step 3: Follow the Pattern
Use the examples in each file as templates for your behavior.

---

## 📊 Governance Structure

```
Global Rules (apply to all)
    ↓
Agent-Specific Behavior (tailored roles)
    ├→ Planner: Planning rules + constraints
    ├→ Coder: Code style + generation rules
    ├→ Reviewer: Review criteria (STRICT)
    └→ Executor: Deployment + testing rules

Supporting Standards
    ├→ Code style (formatting, naming)
    ├→ API conventions (data formats, protocols)
    └→ Deployment rules (safety checks)
```

---

## 🔥 Critical Rules (MUST Know)

### 🚨 VRAM Management
- **Never** load 2 Mistral-7B models simultaneously
- Always unload before loading next model
- Budget: 11,000 MB max (RTX 3060 12GB)
- If out of space → fallback to cloud API

See: `global.md` lines 15-28

### 🚨 Loop Prevention
- **Max 2 iterations** per task
- On 3rd failure: **Escalate to human**
- Use different prompts on retry (not identical)
- Never loop indefinitely

See: `global.md` lines 29-42

### 🚨 Review Criteria (Reviewer ONLY)
**MUST REJECT if:**
1. Hallucinated imports (API doesn't exist)
2. Missing type hints on public methods
3. Bare except clauses
4. VRAM issues
5. Broken database constraints

See: `review.md` - This is your job!

---

## 📝 File Organization

```
/ai/
├── README.md                 ← You are here
├── global.md                 ← System rules (read first)
├── code-style.md            ← Formatting & conventions
├── review.md                ← Review criteria (CRITICAL)
├── agent-behavior.md        ← How agents behave
├── api-conventions.md       ← Data structures & formats
└── deploy.md                ← Deployment & monitoring
```

---

## 🔄 Governance Update Process

**To update rules:**

1. Identify which file needs change
   - Code style issue? → `code-style.md`
   - New review criteria? → `review.md`
   - Architectural change? → `global.md`

2. Make the change with clear reasoning
   ```markdown
   # OLD rule
   Max iterations: 3

   # NEW rule
   Max iterations: 2

   # REASON
   Testing showed 3 iterations leads to loops.
   2 is safer, forces escalation faster.
   ```

3. Document in git commit
   ```bash
   git commit -m "ai: Lower iteration limit to 2 to prevent loops"
   ```

4. Notify affected agents
   - Orchestrator signals re-initialization
   - Agents reload governance files

---

## ✅ Compliance Checklist

**For Agents:**
- [ ] Read all applicable governance docs
- [ ] Understand your role's rules
- [ ] Know critical constraints (VRAM, loops)
- [ ] Follow decision logging format
- [ ] Respect iteration limits
- [ ] Save state to database

**For Code Reviews:**
- [ ] Read `review.md` checklist before approving
- [ ] Check for hallucinated APIs
- [ ] Verify type hints and error handling
- [ ] Confirm VRAM management
- [ ] Run code style check
- [ ] Document decision with reasoning

**For Deployment:**
- [ ] Check `deploy.md` pre-deployment checklist
- [ ] Verify all tests pass
- [ ] Take database backup
- [ ] Have rollback plan ready
- [ ] Monitor first 24h

---

## 🆘 Questions?

**"Which rule applies?"**
→ Check the table at top, find your scenario, read that file

**"Is this okay to do?"**
→ Search the relevant governance file for answer

**"Agent is misbehaving!"**
→ Check `agent-behavior.md` decision tree for that situation

**"Code review confused?"**
→ `review.md` has exact criteria - use as checklist

---

## 🎯 Theory: Why This Matters

Without governance:
```
You: "Generate code"
Agent: (does random thing)
You: "That's not right"
Agent: (retries differently)
You: (repeats feedback loop 5x)
```

With governance:
```
You: "Generate code, follow /ai/code-style.md"
Agent: (reads rules, generates matching code)
You: (approves immediately)
```

**The difference:** Upfront clarity beats endless iteration.

---

## 📚 Reference

**System constants (from global.md):**
- Max VRAM: 11,000 MB
- Max iterations/task: 2
- Planner timeout: 30s (fallback at 15s)
- Coder timeout: 60s (fallback at 15s)
- Daily cost budget: $10 USD

**Review must-rejects (from review.md):**
1. Hallucinated APIs
2. Missing type hints
3. Bare except clauses
4. VRAM mismanagement
5. Database violations
6. Non-idempotent changes
7. Timeout violations
8. Infinite loops

---

## 🚀 Next Steps

1. **Read `global.md`** - Understand the system
2. **Read your role's section** in `agent-behavior.md`
3. **Bookmark `review.md`** - You'll reference it constantly
4. **Be consistent** - Follow rules even when inconvenient
5. **Ask questions** - Better to clarify than guess wrong

---

**Version:** 1.0.0 (Phase 1 - MVP)
**Last Updated:** 2026-03-27
**Status:** Active
