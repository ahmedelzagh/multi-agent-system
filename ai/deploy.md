# Deployment Guidelines

How to deploy the multi-agent system and what checks must pass.

---

## Pre-Deployment Checklist

Before ANY deployment, verify:

### Code Quality
- [ ] All tests passing (100% of committed code)
- [ ] No linting errors (Black formatted)
- [ ] No type errors (mypy passing)
- [ ] Code review approved (all critical checks)

### Database
- [ ] PostgreSQL running and accessible
- [ ] Migrations applied (`alembic upgrade head`)
- [ ] Test data seeded (if needed)
- [ ] Backups taken (production)

### Models
- [ ] All required models downloaded locally
  - `ollama pull mistral:7b`
  - `ollama pull mistral:7b-instruct`
  - `ollama pull phi:3`
- [ ] Ollama service running (`ollama serve`)
- [ ] Models accessible at `http://localhost:11434`

### Configuration
- [ ] `.env` file configured (not `.env.example`)
- [ ] Database URL correct
- [ ] VRAM budget appropriate for GPU
- [ ] Cloud API key set (if using fallback)
- [ ] Timeouts reasonable for hardware

### Monitoring
- [ ] Logging enabled (`LOG_LEVEL=INFO`)
- [ ] Log file location writable
- [ ] Cost tracking enabled
- [ ] Metrics collection configured

---

## Deployment Environments

### 1. Local Development

**When:** For testing, feature development

**Checklist:**
- [ ] Python venv activated
- [ ] Dependencies installed: `pip install -e .`
- [ ] PostgreSQL running locally
- [ ] Ollama running locally
- [ ] `.env` configured with local paths

**Start:**
```bash
# Terminal 1: Start Ollama
ollama serve

# Terminal 2: Start app
streamlit run ui/streamlit_app.py

# Terminal 3: Monitor logs
tail -f logs/multi_agent.log
```

**Verify:**
- Streamlit accessible at http://localhost:8501
- Can create workflow
- All agents respond

---

### 2. Staging Environment

**When:** Before production, test full workflow

**Checklist:**
- [ ] Separate PostgreSQL instance
- [ ] Separate Ollama instance (or shared)
- [ ] `.env.staging` configured
- [ ] Staging logs separate from prod
- [ ] Can rollback easily

**Deployment:**
```bash
# Build staging container (if using Docker)
docker build -t multi-agent-system:staging .

# Set environment
export ENV=staging

# Run tests against staging
pytest tests/ --env=staging

# Deploy
docker run -d \
  --name multi-agent-staging \
  --env-file .env.staging \
  -v staging_db:/data \
  multi-agent-system:staging
```

**Validation:**
- Web UI loads
- Can create test workflow
- Logs show task progress
- Database state consistent

---

### 3. Production Environment

**When:** Ready for real usage

**REQUIREMENTS (strict):**
- [ ] **Code reviewed** (all critical criteria met)
- [ ] **Tests passing** (100% of suite)
- [ ] **No outstanding escalations** (all agent decisions reviewed)
- [ ] **Metrics healthy** (error rate <5%, latency acceptable)
- [ ] **Backup strategy** established
- [ ] **Rollback plan** documented

**Deployment (careful):**
```bash
# 1. Tag release
git tag -a v1.0.0 -m "Production: Multi-agent v1.0"
git push origin v1.0.0

# 2. Run pre-deployment validation
./scripts/pre_deploy.sh

# 3. Backup database
pg_dump multi_agent_prod > backup_$(date +%s).sql

# 4. Deploy to staging first
./scripts/deploy.sh staging

# 5. Run smoke tests
pytest tests/smoke/ --env=staging

# 6. Deploy to production
./scripts/deploy.sh prod

# 7. Health check
curl http://prod-url/health
tail -f logs/multi_agent.log
```

**Monitoring (ongoing):**
```bash
# Watch for errors
tail -f logs/multi_agent.log | grep ERROR

# Monitor VRAM usage
watch nvidia-smi

# Check database
psql multi_agent_prod -c "SELECT COUNT(*) FROM tasks;"

# Alert if cost spike
python scripts/check_daily_cost.py
```

---

## Rollback Plan

If issues detected in production:

### Minor Issues (agent gets stuck, timeout)
```bash
# 1. Pause new workflows in UI
# 2. Let current task timeout/complete
# 3. Fix in code
# 4. Deploy patch
# 5. Resume

# Minimal downtime, no data loss
```

### Data Corruption
```bash
# 1. Stop application
killall python

# 2. Restore from backup
psql multi_agent_prod < backup_<timestamp>.sql

# 3. Check data integrity
python scripts/verify_db.py

# 4. Deploy previous stable version
git checkout <previous-tag>
./scripts/deploy.sh prod

# Full rollback, data preserved
```

### Complete Failure
```bash
# 1. If database recoverable: use backup
# 2. If code broken: rollback to previous version
# 3. If infrastructure down: switch to secondary

# Worst case: Restore from 24h backup
```

---

## Health Checks

After deployment, verify:

### Web UI
```bash
curl http://localhost:8501 | grep -q "Multi-Agent"
# Expect: HTML page loads
```

### Database
```bash
psql $DATABASE_URL -c "SELECT COUNT(*) FROM workflows;"
# Expect: Success (any number >= 0)
```

### Models
```bash
curl http://localhost:11434/api/tags | jq .
# Expect: JSON with mistral:7b, mistral:7b-instruct, phi:3
```

### API Health
```bash
# (If REST API endpoint exists)
curl http://localhost:8000/health
# Expect: {"status": "ok"}
```

### Logs
```bash
tail -20 logs/multi_agent.log | grep -E "ERROR|CRITICAL"
# Expect: No errors (or only expected ones)
```

---

## Cost Monitoring

Track API costs (if using cloud fallback):

```bash
# Check daily cost
python -c "
from src.persistence.database import InferenceCost
from datetime import datetime, timedelta

cutoff = datetime.utcnow() - timedelta(days=1)
costs = session.query(InferenceCost).filter(
    InferenceCost.created_at > cutoff
).all()
total = sum(c.cost_usd for c in costs)
print(f'Daily cost: ${total:.2f}')
"

# Alert if > $10
if total > 10:
    print("WARNING: Daily cost exceeded budget!")
    # Send alert (email, Slack, etc.)
```

---

## Version Management

### Tag Format
```
v<major>.<minor>.<patch>

v1.0.0 - First production release
v1.1.0 - Phase 2 (hardening)
v1.1.1 - bug fix
v2.0.0 - Major refactor
```

### Changelog
Keep `CHANGELOG.md` updated:
```markdown
## [1.0.0] - 2026-03-27
### Added
- Multi-agent orchestration
- VRAM management
- Streamlit UI

### Fixed
- None (initial release)

### Known Limitations
- Models run sequentially
- No parallel execution
```

---

## Disaster Recovery

### If PostgreSQL Down
```bash
# 1. Check logs
journalctl -u postgresql

# 2. Restart service
sudo systemctl restart postgresql

# 3. Verify
psql $DATABASE_URL -c "SELECT 1;"

# If still down: restore from backup
```

### If Ollama Down
```bash
# 1. Check logs
tail -f ~/.ollama/logs/ollama.log

# 2. Restart service
killall ollama
ollama serve

# 3. Verify
curl http://localhost:11434/api/tags
```

### If Disk Full
```bash
# 1. Find large files
du -sh /* | sort -h | tail -10

# 2. Clean if safe
rm -rf logs/*.old.*
rm -rf /tmp/*

# 3. If Ollama models large
# Move to external storage if needed
```

---

## Production Checklist (Final)

Before ANY production deployment:

- [ ] Code merged to main branch
- [ ] All tests passing
- [ ] No critical security issues
- [ ] Documentation updated
- [ ] Rollback plan ready
- [ ] Monitoring configured
- [ ] Team notified
- [ ] Backup taken
- [ ] Post-deployment plan documented

Sign-off by:
- [ ] Code reviewer
- [ ] DevOps/Infrastructure
- [ ] Team lead

---

## Post-Deployment Monitoring (24h)

After deployment, monitor closely for:

### First Hour
- Error rate (should be <1%)
- Latency (should be normal)
- VRAM usage (should be <11GB)
- API responses (all 2xx/3xx)

### First 24 Hours
- No infinite loops
- No data corruption
- Cost tracking working
- Logs comprehensive

### First Week
- Workflow completion rate
- Agent decision quality
- Any escalations
- Performance patterns

If all healthy: Consider deployment successful.

---

## Useful Commands

```bash
# View logs
tail -f logs/multi_agent.log

# Check database
psql $DATABASE_URL

# Check VRAM
nvidia-smi

# Check Ollama
curl http://localhost:11434/api/tags | jq

# Kill stuck workflow
psql $DATABASE_URL -c "
UPDATE workflows SET status='failed'
WHERE status='in_progress' AND created_at < NOW() - INTERVAL '30 minutes';"

# View costs
sqlite3 logs/costs.db "SELECT * FROM costs ORDER BY timestamp DESC LIMIT 10;"
```

---

## Summary

**Good deployments:**
- Planned and tested
- Have rollback plans
- Are monitored
- Are documented

**Bad deployments:**
- Happen on Friday evening
- Have no rollback plan
- Nobody is watching
- Break in mysterious ways

**Advice:** Test in staging, deploy with confidence, monitor continuously.
