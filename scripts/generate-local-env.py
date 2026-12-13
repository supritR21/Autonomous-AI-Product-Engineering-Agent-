"""Create one ignored Compose environment with persistent local credentials."""
from pathlib import Path
from secrets import token_hex


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / ".runtime" / "local.env"


def main():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    if OUTPUT.exists():
        print("Existing ignored local environment preserved")
        return
    platform = token_hex(32)
    collectops = token_hex(32)
    reader = token_hex(32)
    values = {
        "DEMO_MODE": "true",
        "POSTGRES_PASSWORD": token_hex(32),
        "RESOLVEAI_DB_PASSWORD": platform,
        "COLLECTOPS_DB_PASSWORD": collectops,
        "COLLECTOPS_READONLY_DB_PASSWORD": reader,
        "DATABASE_URL": f"postgresql+psycopg://resolveai:{platform}@postgres:5432/resolveai",
        "AUTH_DATABASE_URL": f"postgresql://resolveai:{platform}@postgres:5432/resolveai",
        "COLLECTOPS_DATABASE_URL": f"postgresql+psycopg://collectops:{collectops}@postgres:5432/collectops",
        "COLLECTOPS_READONLY_DATABASE_URL": f"postgresql+psycopg://collectops_reader:{reader}@postgres:5432/collectops",
        "COLLECTOPS_INTERNAL_TOKEN": token_hex(32),
        "BETTER_AUTH_SECRET": token_hex(32),
        "SANDBOX_SERVICE_TOKEN": token_hex(32),
        "GITHUB_TOKEN": "",
        "GITHUB_REPOSITORY": "",
        "AWS_BEARER_TOKEN_BEDROCK": "",
    }
    configured = []
    for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
        key = line.partition("=")[0]
        configured.append(f"{key}={values[key]}" if key in values else line)
    with OUTPUT.open("x", encoding="utf-8", newline="\n") as target:
        target.write("\n".join(configured) + "\n")
    print("Created ignored .runtime/local.env with generated local credentials")


if __name__ == "__main__":
    main()
