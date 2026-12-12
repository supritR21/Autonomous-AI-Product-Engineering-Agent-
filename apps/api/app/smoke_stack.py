"""End-to-end signup, signed token and organisation access smoke for clean Compose."""
import secrets

import httpx

from .grant_membership import grant


def main():
    email = f"clean-{secrets.token_hex(8)}@example.test"
    password = secrets.token_urlsafe(32)
    with httpx.Client(base_url="http://web:3000", trust_env=False, timeout=15) as web:
        signup = web.post("/api/auth/sign-up/email", json={
            "name": "Clean Install Check", "email": email, "password": password})
        signup.raise_for_status()
        token_response = web.get("/api/auth/token")
        token_response.raise_for_status()
        token = token_response.json()["token"]
    with httpx.Client(base_url="http://api:8000", trust_env=False, timeout=15,
                      headers={"Authorization": f"Bearer {token}"}) as api:
        before = api.get("/api/v1/organisations")
        before.raise_for_status()
        if before.json() != []:
            raise AssertionError("New account unexpectedly has organisation access")
        if api.get("/api/v1/organisations/1/admin").status_code != 403:
            raise AssertionError("Admin access was not denied")
        grant(email, "business_user")
        after = api.get("/api/v1/organisations")
        after.raise_for_status()
        if not any(row["id"] == 1 and row["role"] == "business_user" for row in after.json()):
            raise AssertionError("Granted membership was not visible")
        if api.get("/api/v1/organisations/2/issues").status_code != 403:
            raise AssertionError("Cross-organisation access was not denied")
        issues = api.get("/api/v1/organisations/1/issues")
        issues.raise_for_status()
    print("PASS: signup, JWT, membership, role denial and organisation isolation")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print({"status": "failed", "error_type": type(exc).__name__})
        raise SystemExit(1) from None
