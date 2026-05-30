#!/usr/bin/env bash
# Prerequisites: gcloud auth login && gcloud config set project PROJECT_ID
# Enable APIs first: gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com

PROJECT_ID="your-project-id"
REGION="us-central1"
BACKEND_SERVICE="sift-backend"
FRONTEND_SERVICE="sift-frontend"

echo "deploying backend..."
gcloud run deploy "$BACKEND_SERVICE" \
  --source ./backend \
  --region "$REGION" \
  --platform managed \
  --allow-unauthenticated \
  --project "$PROJECT_ID"

BACKEND_URL=$(gcloud run services describe "$BACKEND_SERVICE" \
  --region "$REGION" \
  --project "$PROJECT_ID" \
  --format "value(status.url)")

echo "backend: $BACKEND_URL"

echo "deploying frontend..."
gcloud run deploy "$FRONTEND_SERVICE" \
  --source ./frontend \
  --region "$REGION" \
  --platform managed \
  --allow-unauthenticated \
  --build-env-vars "VITE_API_URL=$BACKEND_URL" \
  --project "$PROJECT_ID"

FRONTEND_URL=$(gcloud run services describe "$FRONTEND_SERVICE" \
  --region "$REGION" \
  --project "$PROJECT_ID" \
  --format "value(status.url)")

echo "frontend: $FRONTEND_URL"

echo "updating backend CORS with frontend origin..."
gcloud run services update "$BACKEND_SERVICE" \
  --region "$REGION" \
  --update-env-vars "FRONTEND_ORIGIN=$FRONTEND_URL" \
  --project "$PROJECT_ID"

echo "done."
