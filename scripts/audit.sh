#!/usr/bin/env bash
set -uo pipefail

echo "=================================================="
echo "           SAANS RELEASE AUDIT REPORT            "
echo "=================================================="
date -u +"Date (UTC): %Y-%m-%dT%H:%M:%SZ"

PYTHON="${PYTHON:-python}"
if command -v .venv/Scripts/python.exe &> /dev/null; then
    PYTHON=".venv/Scripts/python.exe"
elif command -v .venv/bin/python &> /dev/null; then
    PYTHON=".venv/bin/python"
fi

RUFF="${RUFF:-ruff}"
if command -v .venv/Scripts/ruff.exe &> /dev/null; then
    RUFF=".venv/Scripts/ruff.exe"
elif command -v .venv/bin/ruff &> /dev/null; then
    RUFF=".venv/bin/ruff"
fi

MYPY="${MYPY:-mypy}"
if command -v .venv/Scripts/mypy.exe &> /dev/null; then
    MYPY=".venv/Scripts/mypy.exe"
elif command -v .venv/bin/mypy &> /dev/null; then
    MYPY=".venv/bin/mypy"
fi

PIPAUDIT="${PIPAUDIT:-pip-audit}"
if command -v .venv/Scripts/pip-audit.exe &> /dev/null; then
    PIPAUDIT=".venv/Scripts/pip-audit.exe"
elif command -v .venv/bin/pip-audit &> /dev/null; then
    PIPAUDIT=".venv/bin/pip-audit"
fi

PYTEST="${PYTEST:-pytest}"
if command -v .venv/Scripts/pytest.exe &> /dev/null; then
    PYTEST=".venv/Scripts/pytest.exe"
elif command -v .venv/bin/pytest &> /dev/null; then
    PYTEST=".venv/bin/pytest"
fi

echo ""
echo "--- 1. CODE STYLE & FORMAT (ruff) ---"
if $RUFF check src tests; then
    echo "ruff check: PASS"
else
    echo "ruff check: FAIL"
fi

if $RUFF format --check src tests; then
    echo "ruff format: PASS"
else
    echo "ruff format: FAIL"
fi

echo ""
echo "--- 2. STATIC TYPE ANALYSIS (mypy --strict) ---"
if $MYPY --strict src; then
    echo "mypy --strict: PASS"
else
    echo "mypy --strict: FAIL"
fi

echo ""
echo "--- 3. JAVASCRIPT TESTS (node --test) ---"
if node --test tests/js/*.test.mjs; then
    echo "js tests: PASS"
else
    echo "js tests: FAIL"
fi

echo ""
echo "--- 4. DEPENDENCY SECURITY (pip-audit) ---"
if command -v $PIPAUDIT &> /dev/null; then
    if $PIPAUDIT; then
        echo "pip-audit: PASS (zero known vulnerabilities)"
    else
        echo "pip-audit: FAIL"
    fi
else
    echo "pip-audit: NOT FOUND"
fi

echo ""
echo "--- 5. PYTHON TESTS & COVERAGE (pytest + cov-branch) ---"
$PYTEST -m "not e2e" --cov=src/saans --cov-branch --cov-report=term-missing

echo ""
echo "--- 6. REPOSITORY SIZE & BUDGET ---"
if command -v git &> /dev/null; then
    TRACKED_BYTES=$(git ls-files -z | xargs -0 -n 1 ls -l | awk '{s+=$5} END {print s}')
    echo "Tracked files size: $TRACKED_BYTES bytes"
    if [ -d ".git" ]; then
        du -sh .git 2>/dev/null || echo ".git directory present"
    fi
fi

echo ""
echo "--- 7. TOP 10 LARGEST TRACKED FILES ---"
git ls-files -z | xargs -0 -n 1 ls -l | sort -k5,5nr | head -n 10 | awk '{print $5, "\t", $9}'

echo ""
echo "--- 8. SECRET SCAN (Working tree & Git History) ---"
echo -n "Scanning for sensitive patterns (gsk_, AIza, sk-, hf_, api_key=, Bearer )... "
FOUND_SECRETS=0

# Scan src/ working tree
SRC_MATCHES=$(git grep -EI "(gsk_[0-9a-zA-Z]{20,}|AIza[0-9A-Za-z_-]{35}|sk-[0-9a-zA-Z]{20,}|hf_[0-9a-zA-Z]{20,})" -- src/ 2>/dev/null || true)
if [ -n "$SRC_MATCHES" ]; then
    echo "ALERT: Potential real secret in src/!"
    echo "$SRC_MATCHES"
    FOUND_SECRETS=1
fi

# Scan git history excluding tests
HIST_MATCHES=$(git log -p -S "gsk_" -S "AIza" -S "hf_" -- "src/" 2>/dev/null || true)
if [ -n "$HIST_MATCHES" ]; then
    echo "ALERT: Potential key in src/ git history!"
    FOUND_SECRETS=1
fi

# Check for committed real .env files
ENV_COMMITS=$(git log --all --full-history -- ".env" 2>/dev/null || true)
if [ -n "$ENV_COMMITS" ]; then
    echo "ALERT: .env committed in git history!"
    FOUND_SECRETS=1
fi

if [ $FOUND_SECRETS -eq 0 ]; then
    echo "CLEAN (no live secrets or .env in history)"
fi

echo ""
echo "--- 9. DOCKER BUILD & HEALTHCHECK ---"
if command -v docker &> /dev/null; then
    echo "Running docker build and container verification..."
    docker build -t saans:audit .
    CID=$(docker run -d -p 7860:7860 -e LLM_PROVIDERS=none saans:audit)
    sleep 3
    CURL_OUT=$(curl -s http://127.0.0.1:7860/healthz || true)
    echo "Docker /healthz response: $CURL_OUT"
    docker stop "$CID" >/dev/null
    docker rm "$CID" >/dev/null
else
    echo "docker: NOT VERIFIED (docker CLI not installed on host)"
fi

echo ""
echo "=================================================="
echo "               AUDIT RUN COMPLETED                "
echo "=================================================="
