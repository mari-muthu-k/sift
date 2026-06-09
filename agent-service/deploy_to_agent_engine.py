#!/usr/bin/env python3
import argparse
import os
import sys
from log import logger

from google.cloud import secretmanager
from google.api_core.exceptions import NotFound, AlreadyExists

import vertexai
from google.cloud import storage

# Make agent-service modules (agent/, tools/, models/, ...) importable.
sys.path.insert(0, os.path.dirname(__file__))

_SECRET_ID = "agent-engine-resource-name"


def requirements() -> list[str]:
    req_path = os.path.join(os.path.dirname(__file__), "requirements.txt")
    with open(req_path) as f:
        return [
            line.strip()
            for line in f
            if line.strip() and not line.startswith("#")
        ]


def read_secret(project_id: str) -> str | None:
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


def write_secret(project_id: str, value: str) -> None:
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


def load_env_file(path: str) -> None:
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    parser.add_argument("--location", default="us-central1")
    parser.add_argument("--env-file", metavar="FILE", help="optional .env file to load before deploying")
    args = parser.parse_args()

    if args.env_file:
        load_env_file(args.env_file)

    staging_bucket = f"gs://{args.project}-agent-staging"

    client = storage.Client(project=args.project)
    bucket_name = args.project + "-agent-staging"
    if not client.bucket(bucket_name).exists():
        client.create_bucket(bucket_name, location=args.location)
        print(f"Created staging bucket {staging_bucket}")

    vertexai.init(project=args.project, location=args.location, staging_bucket=staging_bucket)

    from vertexai import agent_engines
    from vertexai.agent_engines import ModuleAgent

    env_vars = {
        "PHOENIX_COLLECTOR_ENDPOINT": os.getenv("PHOENIX_COLLECTOR_ENDPOINT", ""),
        "PHOENIX_API_KEY": os.getenv("PHOENIX_API_KEY", ""),
        "PHOENIX_PROJECT_NAME" : os.getenv("PHOENIX_PROJECT_NAME" , "Sift-Prod") 
    }

    logger.info("Deploying to Agent Engine (Phoenix endpoint: %s)", env_vars["PHOENIX_COLLECTOR_ENDPOINT"] or "not set")

    reqs = requirements()

    # chdir so that "." points to agent-service/ — the SDK zips the contents
    # directly, making tools/, agent/, models/ importable at the top level
    # inside Agent Engine without wrapping them in an agent-service/ directory.
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    extra_packages = ["."]

    existing_name = read_secret(args.project)
    if existing_name:
        print(f"Updating existing Agent Engine: {existing_name}")
        remote_app = agent_engines.update(
            existing_name,
            agent_engine=ModuleAgent(
                module_name="adk_app", 
                agent_name="wrapped_agent",
                register_operations={
            "": [
                "get_session", 
                "list_sessions", 
                "create_session", 
                "delete_session"
            ],
            "stream": ["stream_query"],
            "async_stream": ["async_stream_query"]
        }),
            requirements=reqs,
            extra_packages=extra_packages,
            env_vars=env_vars,
        )
    else:
        print("Creating new Agent Engine...")
        remote_app = agent_engines.create(
            agent_engine=ModuleAgent(
                module_name="adk_app", 
                agent_name="wrapped_agent",
                register_operations={
            "": [
                "get_session", 
                "list_sessions", 
                "create_session", 
                "delete_session"
            ],
            "stream": ["stream_query"],
            "async_stream": ["async_stream_query"]
        }),
            requirements=reqs,
            extra_packages=extra_packages,
            display_name="sift-aml-triage",
        )
        write_secret(args.project, remote_app.resource_name)

    print(f"Agent Engine resource name: {remote_app.resource_name}")


if __name__ == "__main__":
    main()
