"""Read-only connectivity check that never prints credentials or connection strings."""
import os

import boto3
import httpx
import redis
from botocore.config import Config
from sqlalchemy import create_engine, text

from .worker import broker_url


def check(name, function):
    try:
        function()
        return {"name": name, "status": "ok"}
    except Exception as exc:
        return {"name": name, "status": "failed", "error_type": type(exc).__name__}


def database():
    engine = create_engine(os.environ["DATABASE_URL"], connect_args={"connect_timeout": 5})
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    finally:
        engine.dispose()


def queue():
    client = redis.Redis.from_url(broker_url(), socket_connect_timeout=5, socket_timeout=5)
    client.ping()


def github():
    repository = os.environ["GITHUB_REPOSITORY"]
    with httpx.Client(timeout=8, trust_env=False) as client:
        response = client.get(f"https://api.github.com/repos/{repository}",
            headers={"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
                     "Accept": "application/vnd.github+json"})
        response.raise_for_status()


def bedrock():
    client = boto3.client("bedrock-runtime", region_name=os.environ["AWS_REGION"],
        config=Config(connect_timeout=5, read_timeout=15, retries={"max_attempts": 0}))
    client.converse(modelId=os.environ["BEDROCK_MODEL_ID"],
        messages=[{"role": "user", "content": [{"text": "Reply with OK."}]}],
        inferenceConfig={"maxTokens": 20})


def main():
    results = [check("postgres", database), check("redis", queue),
               check("github_read", github), check("bedrock", bedrock)]
    for result in results:
        print(result)
    if any(result["status"] != "ok" for result in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
