#!/usr/bin/env bash
# Apply the branch protection described in docs/CICD.md to main.
# The check is bound to the GitHub Actions app (id 15368), so a status posted by anything else
# under the same name does not satisfy it.
# Needs: gh authenticated with admin rights on the repo. Safe to re-run (it replaces the rule).
set -euo pipefail

REPO="${1:-AbbyStrebel/weather-bot}"
BRANCH="${2:-main}"

gh api --method PUT "repos/${REPO}/branches/${BRANCH}/protection" --input - >/dev/null <<'JSON'
{
  "required_status_checks": { "strict": true, "checks": [{ "context": "CI green", "app_id": 15368 }] },
  "enforce_admins": true,
  "required_pull_request_reviews": {
    "required_approving_review_count": 0,
    "dismiss_stale_reviews": true
  },
  "required_linear_history": true,
  "required_conversation_resolution": true,
  "restrictions": null,
  "allow_force_pushes": false,
  "allow_deletions": false
}
JSON

# Repo-level security features (idempotent). Some need a public repo or GitHub Advanced Security.
gh api --method PUT "repos/${REPO}/vulnerability-alerts" >/dev/null || echo "skip: vulnerability alerts"
gh api --method PUT "repos/${REPO}/automated-security-fixes" >/dev/null || echo "skip: automated security fixes"
gh api --method PATCH "repos/${REPO}" --input - >/dev/null <<'JSON' || echo "skip: secret scanning"
{ "security_and_analysis": {
    "secret_scanning": { "status": "enabled" },
    "secret_scanning_push_protection": { "status": "enabled" } },
  "delete_branch_on_merge": true }
JSON

echo "Protection applied to ${REPO}@${BRANCH}:"
gh api "repos/${REPO}/branches/${BRANCH}/protection" \
  --jq '{checks: .required_status_checks.contexts, enforce_admins: .enforce_admins.enabled, linear: .required_linear_history.enabled, force_push: .allow_force_pushes.enabled}'
