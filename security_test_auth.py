
import os
import uuid
from datetime import datetime, timedelta, timezone

import requests
from jose import jwt

BASE_URL = "http://127.0.0.1:8000"
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")

if not JWT_SECRET_KEY or len(JWT_SECRET_KEY) < 32:
    raise RuntimeError("Set the same JWT_SECRET_KEY used by the server.")

session = requests.Session()
results = []
test_id = uuid.uuid4().hex[:12]
email = f"security.{test_id}@example.com"
phone = str(7000000000 + int(uuid.uuid4().int % 299999999))
password = "SecurityTest!7391"


def check(name, passed, detail):
    results.append((name, bool(passed), str(detail)))
    print(f"[{'PASS' if passed else 'FAIL'}] {name}: {detail}")


def register(role="buyer", email_override=None):
    return requests.post(
        f"{BASE_URL}/auth/register",
        json={
            "full_name": "Security Test User",
            "email": email_override or email,
            "phone": phone,
            "role": role,
            "password": password
        },
        timeout=10
    )


def run():
    print(f"Testing: {BASE_URL}")
    print("Use only against your own local test environment.\n")

    try:
        health = requests.get(f"{BASE_URL}/docs", timeout=5)
        if health.status_code != 200:
            print("Swagger docs are not available; continuing with API tests.")

        unauthenticated = requests.get(
            f"{BASE_URL}/auth/profile",
            timeout=10
        )
        check(
            "Profile requires authentication",
            unauthenticated.status_code == 401,
            f"HTTP {unauthenticated.status_code}"
        )

        admin_registration = requests.post(
            f"{BASE_URL}/auth/register",
            json={
                "full_name": "Privilege Escalation Test",
                "email": f"admin-attempt.{test_id}@example.com",
                "phone": str(7300000000 + int(uuid.uuid4().int % 99999999)),
                "role": "admin",
                "password": password
            },
            timeout=10
        )
        check(
            "Public registration cannot create an admin",
            admin_registration.status_code == 400,
            f"HTTP {admin_registration.status_code}"
        )

        registration = register()
        if registration.status_code != 201:
            print(
                "\nCannot continue: test account registration failed: "
                f"HTTP {registration.status_code} {registration.text[:300]}"
            )
            return

        login = session.post(
            f"{BASE_URL}/auth/login",
            json={"email": email, "password": password},
            timeout=10
        )

        if login.status_code != 200:
            print(f"\nCannot continue: login failed: {login.status_code}")
            return

        login_data = login.json()
        token = login_data.get("token")

        check(
            "Login sets an HttpOnly access cookie",
            "access_token" in session.cookies,
            "Access cookie present" if "access_token" in session.cookies
            else "Access cookie missing"
        )

        check(
            "Login response does not expose the access token in JSON",
            not token,
            "Token omitted" if not token
            else "JWT is also returned in the response body"
        )

        profile = session.get(f"{BASE_URL}/auth/profile", timeout=10)
        check(
            "Authenticated user can access own profile",
            profile.status_code == 200,
            f"HTTP {profile.status_code}"
        )

        invalid_token = requests.get(
            f"{BASE_URL}/auth/profile",
            cookies={"access_token": "not.a.valid.jwt"},
            timeout=10
        )
        check(
            "Malformed JWT is rejected",
            invalid_token.status_code == 401,
            f"HTTP {invalid_token.status_code}"
        )

        expired_token = jwt.encode(
            {
                "user_id": registration.json()["user_id"],
                "exp": datetime.now(timezone.utc) - timedelta(minutes=5)
            },
            JWT_SECRET_KEY,
            algorithm="HS256"
        )

        expired_response = requests.get(
            f"{BASE_URL}/auth/profile",
            cookies={"access_token": expired_token},
            timeout=10
        )
        check(
            "Expired JWT is rejected",
            expired_response.status_code == 401,
            f"HTTP {expired_response.status_code}"
        )

        logout = session.post(f"{BASE_URL}/auth/logout", timeout=10)
        check(
            "Logout clears the browser access cookie",
            "access_token" not in session.cookies,
            f"HTTP {logout.status_code}; cookie "
            f"{'cleared' if 'access_token' not in session.cookies else 'still present'}"
        )

        login_again = requests.post(
            f"{BASE_URL}/auth/login",
            json={"email": email, "password": password},
            timeout=10
        )

        if login_again.status_code == 200:
            forgot = requests.post(
                f"{BASE_URL}/auth/forgot-password",
                json={"email": email},
                timeout=10
            )

            reset_data = {}
            try:
                reset_data = forgot.json()
            except ValueError:
                pass

            check(
                "Forgot-password does not disclose a reset token",
                "reset_token" not in reset_data,
                f"HTTP {forgot.status_code}; "
                + (
                    "reset token exposed in response"
                    if "reset_token" in reset_data
                    else "No reset_token field returned"
                )
            )

            access_token = login_again.json().get("token")

            if access_token:
                reset_probe = requests.post(
                    f"{BASE_URL}/auth/reset-password",
                    json={
                        "token": access_token,
                        "new_password": "TemporaryResetTest!8274"
                    },
                    timeout=10
                )

                check(
                    "Ordinary access JWT cannot be used as a reset token",
                    reset_probe.status_code != 200,
                    f"HTTP {reset_probe.status_code}; "
                    + (
                        "VULNERABILITY: access token accepted for password reset"
                        if reset_probe.status_code == 200
                        else "Access token was not accepted"
                    )
                )

                if reset_probe.status_code == 200:
                    print(
                        "WARNING: The password of the newly created test "
                        "account was changed by this test."
                    )

        else:
            check(
                "Second login for reset-token tests",
                False,
                f"HTTP {login_again.status_code}"
            )

    except requests.RequestException as exc:
        print(f"\n[ERROR] Request failed: {exc}")

    finally:
        print("\n=== AUTHENTICATION SECURITY SUMMARY ===")
        passed = sum(1 for _, ok, _ in results if ok)
        failed = len(results) - passed

        for name, ok, detail in results:
            print(f"{'PASS' if ok else 'FAIL'} | {name} | {detail}")

        print(f"\nPassed: {passed}")
        print(f"Failed: {failed}")
        print("Test accounts are retained for manual inspection.")


if __name__ == "__main__":
    run()
