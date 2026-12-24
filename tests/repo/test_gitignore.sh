#!/usr/bin/env bash
# Proves that secret, state, plan and variables files are ignored by git,
# and that files we must commit (lock files, .example files) are not.
# Uses --no-index so it checks the rules, not whether a file is tracked.
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"

must_ignore=(
  ".env"
  ".env.local"
  ".env.production"
  "infra/bootstrap/.env.dev"
  ".aws/credentials"
  "credentials"
  "credentials.json"
  "admin_accessKeys.csv"
  "new_user_credentials.csv"
  "server.pem"
  "tls.key"
  "cert.p12"
  "cert.pfx"
  "id_rsa"
  "id_ed25519.pub"
  "secrets/db.txt"
  "api.secret"
  "infra/runtime/.terraform/providers/x"
  "infra/bootstrap/terraform.tfstate"
  "infra/bootstrap/terraform.tfstate.backup"
  "infra/persistent/terraform.tfstate.1700000000.backup"
  "infra/runtime/dev.tfvars"
  "infra/runtime/local.auto.tfvars"
  "infra/runtime/vars.tfvars.json"
  "infra/runtime/runtime.tfplan"
  "infra/bootstrap/tfplan"
  "infra/bootstrap/tfplan.binary"
  "crash.log"
  "crash.1.log"
  "infra/persistent/override.tf"
  "infra/persistent/main_override.tf"
  "infra/backend.local.hcl"
  ".terraformrc"
  "data/private/customer.csv"
  "data/raw/x.pdf"
  "data/output/claims.parquet"
  "uploads/bill.pdf"
  "local.sqlite"
  "app.db"
  "backup.dump"
  "logs/api.txt"
  "server.log"
  "traces/run.json"
  "frontend/playwright-report/index.html"
  "frontend/test-results/a.png"
  "coverage/lcov.info"
  ".coverage"
  "app/__pycache__/x.pyc"
  "app/x.pyc"
  ".venv/bin/python"
  "node_modules/react/index.js"
  "frontend/dist/index.html"
  ".claude/settings.local.json"
  "CLAUDE.local.md"
  ".vscode/settings.json"
  ".idea/workspace.xml"
  ".DS_Store"
)

must_track=(
  "infra/bootstrap/.terraform.lock.hcl"
  "infra/runtime/.terraform.lock.hcl"
  ".env.example"
  "infra/runtime/dev.tfvars.example"
  "infra/bootstrap/local.tfvars.example"
  ".vscode/extensions.json"
  ".claude/settings.json"
  ".gitignore"
  "README.md"
  "CLAUDE.md"
)

fail=0
for p in "${must_ignore[@]}"; do
  if ! git check-ignore -q --no-index "$p"; then
    echo "FAIL: should be ignored: $p"; fail=1
  fi
done
for p in "${must_track[@]}"; do
  if git check-ignore -q --no-index "$p"; then
    echo "FAIL: must NOT be ignored: $p"; fail=1
  fi
done

if [ "$fail" -ne 0 ]; then
  echo "gitignore test FAILED"; exit 1
fi
echo "gitignore test passed (${#must_ignore[@]} ignored, ${#must_track[@]} tracked)"
