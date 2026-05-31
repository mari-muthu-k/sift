set -euo pipefail

PROJECT_ID="$(gcloud config get-value project -q)"
SA_NAME="cloudbuild-sa"
SA_EMAIL="${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"

gcloud config set project "${PROJECT_ID}"

echo "Creating service account ${SA_EMAIL}..."
gcloud iam service-accounts create "${SA_NAME}" \
  --display-name="Cloud Build Service Account" \
  --project="${PROJECT_ID}"

echo "Granting roles..."
for ROLE in \
  roles/run.admin \
  roles/iam.serviceAccountUser \
  roles/secretmanager.admin \
  roles/artifactregistry.admin \
  roles/logging.logWriter \
  roles/storage.admin \
  roles/cloudbuild.builds.editor; do
  gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:${SA_EMAIL}" \
    --role="${ROLE}"
  echo "  Granted ${ROLE}"
done

# Grant the Compute Engine default SA storage access.
# gcloud run deploy --source triggers a nested Cloud Build job that runs as
# this SA — it needs to read the uploaded source from GCS.
PROJECT_NUMBER=$(gcloud projects describe "${PROJECT_ID}" --format="value(projectNumber)")
COMPUTE_SA="${PROJECT_NUMBER}-compute@developer.gserviceaccount.com"

echo "Granting storage access to Compute Engine default SA (${COMPUTE_SA})..."
gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:${COMPUTE_SA}" \
  --role="roles/storage.objectAdmin"
echo "  Granted roles/storage.objectAdmin"

# Create the Artifact Registry Docker repository used by build-images.yml.
AR_REGION="us-central1"
echo "Creating Artifact Registry repository 'sift' in ${AR_REGION}..."
gcloud artifacts repositories create sift \
  --repository-format=docker \
  --location="${AR_REGION}" \
  --description="Sift service images" \
  --project="${PROJECT_ID}" || echo "  Repository 'sift' already exists, skipping."

echo ""
echo "Done. Next steps:"
echo "  1. Set the SA on your Cloud Build trigger: ${SA_EMAIL}"
echo "  2. Set GitHub Actions variable SERVICE_ACCOUNT_EMAIL=${SA_EMAIL}"
