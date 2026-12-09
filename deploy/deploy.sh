#!/usr/bin/env bash
# One-time GCP setup plus deploy for the quote terms checker demo.
# Re-runnable: every step is idempotent.
#
# Prerequisites (manual):
#   1. gcloud auth login            (the active account needs Owner/Editor on the project)
#   2. Enable a Claude model in Vertex AI Model Garden for the project (accept Anthropic's terms):
#      https://console.cloud.google.com/vertex-ai/model-garden?project=davis-standard-poc
#      Then set CLAUDE_MODEL and CLAUDE_REGION below to a model and region where it is available.
#
# Usage:  DEMO_PASSCODE='choose-one' ./deploy/deploy.sh
set -euo pipefail

PROJECT="${PROJECT:-davis-standard-poc}"
REGION="${REGION:-us-central1}"            # Cloud Run region
CLAUDE_REGION="${CLAUDE_REGION:-global}" # Vertex AI region for Claude (or a region)
CLAUDE_MODEL="${CLAUDE_MODEL:-claude-sonnet-5-5}"
SERVICE="quote-checker"
SA_NAME="quote-checker-sa"
SA="${SA_NAME}@${PROJECT}.iam.gserviceaccount.com"
REPO="quote-checker"
IMAGE="${REGION}-docker.pkg.dev/${PROJECT}/${REPO}/${SERVICE}:latest"
G="gcloud --project ${PROJECT}"

cd "$(dirname "$0")/.."

echo "== Enable APIs"
$G services enable run.googleapis.com aiplatform.googleapis.com artifactregistry.googleapis.com \
  cloudbuild.googleapis.com secretmanager.googleapis.com

echo "== Service account"
$G iam service-accounts describe "$SA" >/dev/null 2>&1 || \
  $G iam service-accounts create "$SA_NAME" --display-name "Quote checker demo"
for role in roles/aiplatform.user roles/secretmanager.secretAccessor; do
  $G projects add-iam-policy-binding "$PROJECT" --member "serviceAccount:${SA}" --role "$role" --condition=None >/dev/null
done

echo "== Secrets"
upsert_secret() {  # name value
  if $G secrets describe "$1" >/dev/null 2>&1; then
    printf '%s' "$2" | $G secrets versions add "$1" --data-file=- >/dev/null
  else
    printf '%s' "$2" | $G secrets create "$1" --replication-policy=automatic --data-file=- >/dev/null
  fi
}
if [[ -n "${DEMO_PASSCODE:-}" ]]; then upsert_secret demo-passcode "$DEMO_PASSCODE"; fi
$G secrets describe demo-passcode >/dev/null 2>&1 || { echo "Set DEMO_PASSCODE for the first run"; exit 1; }
$G secrets describe cookie-signing-key >/dev/null 2>&1 || upsert_secret cookie-signing-key "$(openssl rand -hex 32)"
# Secret URL token for the MCP connector: https://<service>/mcp/<token>
$G secrets describe mcp-token >/dev/null 2>&1 || upsert_secret mcp-token "$(openssl rand -hex 24)"

echo "== Artifact Registry + build"
$G artifacts repositories describe "$REPO" --location "$REGION" >/dev/null 2>&1 || \
  $G artifacts repositories create "$REPO" --repository-format docker --location "$REGION"
$G builds submit --tag "$IMAGE" .

echo "== Deploy to Cloud Run"
# --allow-unauthenticated: the app's own passcode screen is the gate.
# --min-instances 1: no cold start during the live demo.
$G run deploy "$SERVICE" --image "$IMAGE" --region "$REGION" --service-account "$SA" \
  --allow-unauthenticated --min-instances 1 --memory 1Gi --timeout 120 \
  --set-env-vars "GCP_PROJECT=${PROJECT},CLAUDE_REGION=${CLAUDE_REGION},CLAUDE_MODEL=${CLAUDE_MODEL}" \
  --set-secrets "DEMO_PASSCODE=demo-passcode:latest,COOKIE_SECRET=cookie-signing-key:latest,MCP_TOKEN=mcp-token:latest"

URL=$($G run services describe "$SERVICE" --region "$REGION" --format 'value(status.url)')
echo "Deployed: $URL"
echo "Health:   curl $URL/api/health"
echo "MCP URL:  $URL/mcp/$($G secrets versions access latest --secret mcp-token)"
