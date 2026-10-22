
import os
import uuid
import requests

BASE_URL = "http://127.0.0.1:8000"
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")

if not JWT_SECRET_KEY or len(JWT_SECRET_KEY) < 32:
    raise RuntimeError("Set the same JWT_SECRET_KEY used by the server.")

results = []
suffix = uuid.uuid4().hex[:12]
password = "Level3Security!8291"


def check(name, passed, detail):
    results.append((name, passed))
    print(f"[{'PASS' if passed else 'FAIL'}] {name}: {detail}")


def register_user(role, label):
    email = f"level3.{label}.{suffix}@example.com"
    phone = str(7400000000 + int(uuid.uuid4().int % 99999999))
    response = requests.post(
        f"{BASE_URL}/auth/register",
        json={
            "full_name": f"Level3 {label}",
            "email": email,
            "phone": phone,
            "role": role,
            "password": password
        },
        timeout=10
    )
    if response.status_code != 201:
        raise RuntimeError(
            f"Registration for {label} failed: "
            f"{response.status_code} {response.text[:200]}"
        )
    return email


def login(email):
    response = requests.post(
        f"{BASE_URL}/auth/login",
        json={"email": email, "password": password},
        timeout=10
    )
    if response.status_code != 200:
        raise RuntimeError(f"Login failed: {response.status_code}")
    if "access_token" not in response.cookies:
        raise RuntimeError("Login response did not set access_token cookie.")
    return response.cookies.get("access_token"), requests.Session()


def run():
    print(f"Testing: {BASE_URL}")
    print("Use only against your own local test environment.\n")

    try:
        user_email = register_user("buyer", "user")
        user_token, _ = login(user_email)

        session = requests.Session()
        session.cookies.set(
            "access_token",
            user_token,
            path="/",
            domain="127.0.0.1"
        )

        before = session.get(f"{BASE_URL}/auth/profile", timeout=10)
        check(
            "Fresh login token can access profile",
            before.status_code == 200,
            f"HTTP {before.status_code}"
        )

        logout = requests.post(
            f"{BASE_URL}/auth/logout",
            cookies={"access_token": user_token},
            timeout=10
        )

        replay = requests.get(
            f"{BASE_URL}/auth/profile",
            cookies={"access_token": user_token},
            timeout=10
        )

        check(
            "Previously issued token rejected after logout",
            replay.status_code == 401,
            f"HTTP {replay.status_code}; "
            + (
                "token rejected"
                if replay.status_code == 401
                else "token remains usable after logout"
            )
        )

        wrong_key = "x" * 64
        from jose import jwt
        from datetime import datetime, timedelta, timezone

        forged = jwt.encode(
            {
                "user_id": 1,
                "exp": datetime.now(timezone.utc) + timedelta(minutes=5)
            },
            wrong_key,
            algorithm="HS256"
        )

        forged_response = requests.get(
            f"{BASE_URL}/auth/profile",
            cookies={"access_token": forged},
            timeout=10
        )

        check(
            "JWT signed with wrong key is rejected",
            forged_response.status_code == 401,
            f"HTTP {forged_response.status_code}"
        )

        attacker_email = register_user("buyer", "attacker")
        attacker_token, _ = login(attacker_email)

        attacker = requests.Session()
        attacker.cookies.set(
            "access_token",
            attacker_token,
            path="/",
            domain="127.0.0.1"
        )

        profile_before = attacker.get(
            f"{BASE_URL}/auth/profile",
            timeout=10
        )
        check(
            "Attacker can access only their authenticated profile",
            profile_before.status_code == 200
            and profile_before.json().get("email") == attacker_email,
            f"HTTP {profile_before.status_code}"
        )

        escalation = attacker.put(
            f"{BASE_URL}/auth/profile",
            json={
                "full_name": "Privilege Escalation",
                "phone": str(7500000000 + int(uuid.uuid4().int % 99999999)),
                "role": "admin",
                "is_active": True,
                "is_email_verified": True,
                "user_id": 1
            },
            timeout=10
        )

        profile_after = attacker.get(
            f"{BASE_URL}/auth/profile",
            timeout=10
        )

        role_unchanged = (
            profile_after.status_code == 200
            and profile_after.json().get("role") == "buyer"
        )

        check(
            "Profile update cannot escalate role",
            role_unchanged,
            f"Update HTTP {escalation.status_code}; "
            f"current role: "
            f"{profile_after.json().get('role') if profile_after.status_code == 200 else 'unavailable'}"
        )

    except requests.RequestException as exc:
        print(f"\n[ERROR] HTTP request failed: {exc}")
    except Exception as exc:
        print(f"\n[ERROR] Test setup failed: {exc}")

    finally:
        passed = sum(1 for _, ok in results if ok)
        failed = len(results) - passed
        print("\n=== LEVEL 3 SECURITY SUMMARY ===")
        for name, ok in results:
            print(f"{'PASS' if ok else 'FAIL'} | {name}")
        print(f"\nPassed: {passed}")
        print(f"Failed: {failed}")
        print("Test accounts are retained for manual inspection.")


if __name__ == "__main__":
    run()
