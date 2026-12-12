"""Local Docker smoke test for Better Auth and platform organisation isolation."""
import secrets
import subprocess

import httpx


def main():
    email = f"smoke-{secrets.token_hex(6)}@example.test"
    password = secrets.token_urlsafe(24)
    with httpx.Client(base_url="http://localhost:3000", trust_env=False, timeout=15) as client:
        signup = client.post("/api/auth/sign-up/email", json={"name": "Smoke Test", "email": email, "password": password})
        signup.raise_for_status()
        token_response = client.get("/api/auth/token")
        token_response.raise_for_status()
        token = token_response.json()["token"]
        with httpx.Client(base_url="http://localhost:8000", trust_env=False, timeout=15) as api:
            before = api.get("/api/v1/organisations", headers={"Authorization": f"Bearer {token}"})
            before.raise_for_status()
            assert before.json() == [], before.text
            subprocess.run(["docker", "compose", "exec", "-T", "api", "python", "-m", "app.grant_membership", email, "business_user"], check=True)
            after = api.get("/api/v1/organisations", headers={"Authorization": f"Bearer {token}"})
            after.raise_for_status()
            assert after.json() == [{"id": 1, "name": "CollectOps Demo", "role": "business_user"}], after.text
            forbidden = api.get("/api/v1/organisations/1/admin", headers={"Authorization": f"Bearer {token}"})
            assert forbidden.status_code == 403, forbidden.text
    print("PASS: signup, JWT, membership, and admin denial")


if __name__ == "__main__":
    main()
