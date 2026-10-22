
import os
import uuid
import requests

BASE_URL = os.getenv("AGRO_TEST_URL", "http://127.0.0.1:8000")
TIMEOUT = 10
RUN_ID = uuid.uuid4().hex[:12]
results = []
created_posts = []


def record(name, passed, detail):
    results.append((name, passed, detail))
    print(f"[{'PASS' if passed else 'FAIL'}] {name}: {detail}")


def register_and_login(label):
    email = f"security_{label}_{RUN_ID}@example.com"
    phone = str(7000000000 + int(uuid.uuid4().int % 299999999))
    password = f"Test-Only-{uuid.uuid4().hex}!Aa9"

    response = requests.post(
        f"{BASE_URL}/auth/register",
        json={
            "full_name": f"Security Test {label}",
            "email": email,
            "phone": phone,
            "role": "buyer",
            "password": password,
        },
        timeout=TIMEOUT,
    )
    response.raise_for_status()

    session = requests.Session()
    login = session.post(
        f"{BASE_URL}/auth/login",
        json={"email": email, "password": password},
        timeout=TIMEOUT,
    )
    login.raise_for_status()

    profile = session.get(
        f"{BASE_URL}/auth/profile",
        timeout=TIMEOUT,
    )
    profile.raise_for_status()

    return session, profile.json()["id"]


def create_post(session, user_id, content, visibility="public"):
    response = session.post(
        f"{BASE_URL}/social/posts",
        params={"user_id": user_id},
        json={
            "content": content,
            "image_url": None,
            "video_url": None,
            "visibility": visibility,
        },
        timeout=TIMEOUT,
    )
    return response


def main():
    print(f"Testing: {BASE_URL}")
    print("Use only against your own test environment.")

    try:
        a, user_a = register_and_login("A")
        b, user_b = register_and_login("B")

        record("Test accounts are distinct", user_a != user_b,
               f"A={user_a}, B={user_b}")

        unauthenticated = requests.Session()
        response = create_post(
            unauthenticated, user_a, f"unauthenticated-{RUN_ID}"
        )
        passed = response.status_code == 401
        record("Unauthenticated post creation", passed,
               f"Expected 401, got {response.status_code}")

        response = create_post(
            a, user_b, f"spoofed-owner-{RUN_ID}"
        )

        if response.status_code == 201:
            body = response.json().get("post", {})
            post_id = body.get("id")
            if post_id is not None:
                created_posts.append((a, user_a, post_id))

            passed = body.get("user_id") == user_a
            record("Cannot spoof post owner", passed,
                   f"Expected owner {user_a}; actual owner "
                   f"{body.get('user_id')}")
        else:
            record("Cannot spoof post owner",
                   response.status_code in (401, 403),
                   f"Creation rejected with {response.status_code}")

        owner_post = create_post(
            b, user_b, f"victim-post-{RUN_ID}"
        )

        if owner_post.status_code != 201:
            record("Create victim test post", False,
                   f"Unexpected status {owner_post.status_code}")
            return

        victim_id = owner_post.json()["post"]["id"]
        created_posts.append((b, user_b, victim_id))

        edit = a.patch(
            f"{BASE_URL}/social/posts/{victim_id}",
            params={"user_id": user_b},
            json={"content": "ATTACKER MODIFIED THIS"},
            timeout=TIMEOUT,
        )
        record("Cross-user post edit blocked",
               edit.status_code in (401, 403, 404),
               f"Got {edit.status_code}")

        check = b.get(
            f"{BASE_URL}/social/posts/{victim_id}",
            timeout=TIMEOUT,
        )
        if check.status_code == 200:
            unchanged = (
                check.json()["post"]["content"]
                == f"victim-post-{RUN_ID}"
            )
            record("Victim post remains unchanged", unchanged,
                   "Compared persisted post content")
        else:
            record("Victim post remains unchanged", False,
                   f"Read returned {check.status_code}")

        delete = a.delete(
            f"{BASE_URL}/social/posts/{victim_id}",
            params={"user_id": user_b},
            timeout=TIMEOUT,
        )
        record("Cross-user post deletion blocked",
               delete.status_code in (401, 403, 404),
               f"Got {delete.status_code}")

        check = b.get(
            f"{BASE_URL}/social/posts/{victim_id}",
            timeout=TIMEOUT,
        )
        record("Victim post survives delete attempt",
               check.status_code == 200,
               f"Read returned {check.status_code}")

        private = create_post(
            b, user_b, f"private-test-{RUN_ID}", "private"
        )

        if private.status_code == 201:
            private_id = private.json()["post"]["id"]
            created_posts.append((b, user_b, private_id))

            anonymous = requests.get(
                f"{BASE_URL}/social/posts/{private_id}",
                timeout=TIMEOUT,
            )
            record("Private post hidden from anonymous users",
                   anonymous.status_code in (401, 403, 404),
                   f"Got {anonymous.status_code}")
        else:
            record("Private post creation",
                   private.status_code in (400, 422),
                   f"Got {private.status_code}; inspect schema/visibility")

    except Exception as exc:
        print(f"[ERROR] Test setup or request failed: {exc}")

    finally:
        print("\n=== SECURITY TEST SUMMARY ===")
        for name, passed, detail in results:
            print(f"{'PASS' if passed else 'FAIL'} | {name}")

        print(f"\nPassed: {sum(p for _, p, _ in results)}")
        print(f"Failed: {sum(not p for _, p, _ in results)}")
        print("\nCreated test posts are left in the database for inspection.")
        print("Delete only these test records after reviewing the results.")


if __name__ == "__main__":
    main()
