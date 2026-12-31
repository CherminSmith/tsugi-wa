#!/usr/bin/env bash
# Publish in Cloud Run an image that is already in the store.
# Usage: deploy/deploy.sh <tag>   (the tag is the commit: git rev-parse --short HEAD)
set -euo pipefail

PROJECT=chermin-anime-rec
REGION=europe-west1

# max 1: a single copy, so the bill has a ceiling and the limits in limits.py work
# min 0 + cpu-throttling: it sleeps when nobody visits it and we only pay while it answers
# 2 GB: with 1 it ran out and restarted (Google also counts the files it reads)
gcloud run deploy anime-recommender \
  --project="$PROJECT" --region="$REGION" \
  --image="$REGION-docker.pkg.dev/$PROJECT/app/web:$1" \
  --service-account="web-app@$PROJECT.iam.gserviceaccount.com" \
  --set-secrets=MAL_CLIENT_ID=mal-client-id:1 \
  --max=1 --max-instances=1 --min-instances=0 \
  --cpu=1 --memory=2Gi --cpu-throttling --cpu-boost \
  --concurrency=40 --timeout=60 \
  --allow-unauthenticated
