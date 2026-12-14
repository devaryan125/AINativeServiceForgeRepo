#!/bin/bash
# Preflight Checks for Feature 5

echo "=== PREFLIGHT CHECKS ==="
echo ""

# Category 1: Configuration
echo "1. Configuration Checks"
echo "   - Required directories:"
test -d pipeline/features && echo "     ✓ pipeline/features/" || echo "     ✗ pipeline/features/ MISSING"
test -d pipeline/decisions && echo "     ✓ pipeline/decisions/" || echo "     ✗ pipeline/decisions/ MISSING"
test -d pipeline/planning && echo "     ✓ pipeline/planning/" || echo "     ✗ pipeline/planning/ MISSING"
test -d pipeline/rules && echo "     ✓ pipeline/rules/" || echo "     ✗ pipeline/rules/ MISSING"
test -f pipeline/features/feature-1-technician-availability.md && echo "     ✓ Template exists" || echo "     ✗ Template MISSING"
echo ""

# Category 2: Environment & Tools
echo "2. Environment & Tools"
git --version > /dev/null 2>&1 && echo "   ✓ Git installed" || echo "   ✗ Git MISSING"
java -version > /dev/null 2>&1 && echo "   ✓ Java installed" || echo "   ✗ Java MISSING"
mvn -version > /dev/null 2>&1 && echo "   ✓ Maven installed" || echo "   ✗ Maven MISSING"
node --version > /dev/null 2>&1 && echo "   ✓ Node installed" || echo "   ✗ Node MISSING"
python --version > /dev/null 2>&1 && echo "   ✓ Python installed" || echo "   ✗ Python MISSING"
echo ""

# Category 3: Wiring Validation
echo "3. Wiring Validation"
test -f .claude/agents/ba-agent.md && echo "   ✓ ba-agent exists" || echo "   ✗ ba-agent MISSING"
test -f .claude/agents/developer-agent.md && echo "   ✓ developer-agent exists" || echo "   ✗ developer-agent MISSING"
test -f .claude/agents/tester-agent.md && echo "   ✓ tester-agent exists" || echo "   ✗ tester-agent MISSING"
test -d .claude/skills/spec-generation-skill && echo "   ✓ spec-generation-skill exists" || echo "   ✗ spec-generation-skill MISSING"
test -d .claude/skills/build-code-skill && echo "   ✓ build-code-skill exists" || echo "   ✗ build-code-skill MISSING"
echo ""

# Category 4: Guardrails & Hooks
echo "4. Guardrails & Hooks"
test -f .github/hooks/secrets-scan.mjs && echo "   ✓ Secrets hook exists" || echo "   ✗ Secrets hook MISSING"
test -f .github/hooks/secrets-scan.json && echo "   ✓ Hook patterns exist" || echo "   ✗ Hook patterns MISSING"
test -f .github/hooks/secrets-scan.test.mjs && echo "   ✓ Hook tests exist" || echo "   ✗ Hook tests MISSING"
echo "   - Running hook canary tests..."
node --test .github/hooks/secrets-scan.test.mjs > /dev/null 2>&1 && echo "   ✓ Hook tests PASS" || echo "   ✗ Hook tests FAIL"
echo ""

# Category 5: Memory Pipeline
echo "5. Memory Pipeline"
test -f memory_pipeline/memory_store.json && echo "   ✓ Memory store exists" || echo "   ✗ Memory store MISSING"
python -m memory_pipeline.pipeline_step --help > /dev/null 2>&1 && echo "   ✓ Memory commands available" || echo "   ✗ Memory commands UNAVAILABLE"
echo ""

# Category 6: MCP (Model Context Protocol)
echo "6. MCP (Model Context Protocol)"
test -f mcp_server/server.py && echo "   ✓ MCP server exists" || echo "   ✗ MCP server MISSING"
echo "   - Checking live MCP server..."
curl -s http://localhost:8000/health > /dev/null 2>&1 && echo "   ✓ MCP server REACHABLE" || echo "   ⚠ MCP server NOT REACHABLE (will use fixture mode)"
echo ""

# Category 7: CI/CD Validation
echo "7. CI/CD Validation"
test -f .github/workflows/verification.yml && echo "   ✓ Verification workflow exists" || echo "   ✗ Verification workflow MISSING"
echo ""

# Category 8: Test Infrastructure
echo "8. Test Infrastructure"
test -f backend/pom.xml && grep -q junit backend/pom.xml && echo "   ✓ JUnit configured" || echo "   ✗ JUnit NOT configured"
test -f frontend/package.json && grep -q jasmine frontend/package.json && echo "   ✓ Jasmine configured" || echo "   ✗ Jasmine NOT configured"
echo ""

# Category 9: Git & GitHub Integration
echo "9. Git & GitHub Integration"
git remote get-url origin > /dev/null 2>&1 && echo "   ✓ Git remote exists" || echo "   ✗ Git remote MISSING"
gh --version > /dev/null 2>&1 && echo "   ✓ GitHub CLI installed" || echo "   ✗ GitHub CLI MISSING"
gh auth status > /dev/null 2>&1 && echo "   ✓ GitHub CLI authenticated" || echo "   ⚠ GitHub CLI NOT authenticated"
echo ""

# Category 10: GitHub Actions Workflow
echo "10. GitHub Actions Workflow"
test -f .github/workflows/verification.yml && grep -q "pull_request" .github/workflows/verification.yml && echo "   ✓ PR trigger configured" || echo "   ✗ PR trigger MISSING"
echo ""

echo "=== PREFLIGHT COMPLETE ==="
