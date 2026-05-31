#!/usr/bin/env python3
"""Deploy or update the sift AML triage agent to Vertex AI Agent Engine.

Run from repo root:
    python agent-service/deploy_to_agent_engine.py \
        --project sift-497516 \
        --location us-central1
"""

import argparse
import os
import sys

# Make agent-service modules (agent/, tools/, models/, ...) importable.
sys.path.insert(0, os.path.dirname(__file__))

_SECRET_ID = "agent-engine-resource-name"


def _requirements() -> list[str]:
    req_path = os.path.join(os.path.dirname(__file__), "requirements.txt")
    with open(req_path) as f:
        return [
            line.strip()
            for line in f
            if line.strip() and not line.startswith("#")
        ]


def _read_secret(project_id: str) -> str | None:
    from google.cloud import secretmanager
    from google.api_core.exceptions import NotFound

    client = secretmanager.SecretManagerServiceClient()
    name = f"projects/{project_id}/secrets/{_SECRET_ID}/versions/latest"
    try:
        resp = client.access_secret_version(request={"name": name})
        return resp.payload.data.decode("utf-8").strip()
    except NotFound:
        return None
    except Exception as exc:
        print(f"Warning: could not read secret {_SECRET_ID}: {exc}", file=sys.stderr)
        return None


def _write_secret(project_id: str, value: str) -> None:
    from google.cloud import secretmanager
    from google.api_core.exceptions import AlreadyExists

    client = secretmanager.SecretManagerServiceClient()
    parent = f"projects/{project_id}"

    try:
        client.create_secret(
            request={
                "parent": parent,
                "secret_id": _SECRET_ID,
                "secret": {"replication": {"automatic": {}}},
            }
        )
        print(f"Created secret {_SECRET_ID}")
    except AlreadyExists:
        pass

    client.add_secret_version(
        request={
            "parent": f"{parent}/secrets/{_SECRET_ID}",
            "payload": {"data": value.encode("utf-8")},
        }
    )
    print(f"Stored resource name in secret {_SECRET_ID}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    parser.add_argument("--location", default="us-central1")
    args = parser.parse_args()

    import vertexai
    from vertexai.preview import reasoning_engines
    from google.cloud import storage

    staging_bucket = f"gs://{args.project}-agent-staging"

    client = storage.Client(project=args.project)
    bucket_name = args.project + "-agent-staging"
    if not client.bucket(bucket_name).exists():
        client.create_bucket(bucket_name, location=args.location)
        print(f"Created staging bucket {staging_bucket}")

    vertexai.init(project=args.project, location=args.location, staging_bucket=staging_bucket)

    from agent.agent import root_agent

    adk_app = reasoning_engines.AdkApp(agent=root_agent, enable_tracing=False)
    requirements = _requirements()

    # chdir so that "." points to agent-service/ — the SDK zips the contents
    # directly, making tools/, agent/, models/ importable at the top level
    # inside Agent Engine without wrapping them in an agent-service/ directory.
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    extra_packages = ["."]

    existing_name = _read_secret(args.project)

    if existing_name:
        print(f"Updating existing Agent Engine: {existing_name}")
        remote_app = reasoning_engines.ReasoningEngine(existing_name)
        remote_app = remote_app.update(
            reasoning_engine=adk_app,
            requirements=requirements,
            extra_packages=extra_packages,
        )
    else:
        print("Creating new Agent Engine...")
        remote_app = reasoning_engines.ReasoningEngine.create(
            adk_app,
            requirements=requirements,
            extra_packages=extra_packages,
            display_name="sift-aml-triage",
        )
        _write_secret(args.project, remote_app.resource_name)

    print(f"Agent Engine resource name: {remote_app.resource_name}")


if __name__ == "__main__":
    main()
