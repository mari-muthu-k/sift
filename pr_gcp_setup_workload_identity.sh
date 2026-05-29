gh repo clone google-github-actions/run-gemini-cli
cd run-gemini-cli


./scripts/setup_workload_identity.sh \
  --repo "mari-muthu-k/sift" \
  --project "GCP_PROJECT_ID"