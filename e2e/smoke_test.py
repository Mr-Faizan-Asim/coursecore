"""Browser smoke test for a running CourseCore stack.

    pip install playwright && playwright install chromium
    BASE_URL=http://localhost:8080 python e2e/smoke_test.py

Walks the main journeys for each role and fails on any uncaught page error.
Set SCREENSHOTS=1 to save screenshots into e2e/screenshots/.
"""

import os
import re
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

BASE = os.getenv("BASE_URL", "http://localhost:8080").rstrip("/")
PASSWORD = os.getenv("DEMO_PASSWORD", "LearnTeach!2026")
SHOTS = Path(__file__).parent / "screenshots"
SAVE = os.getenv("SCREENSHOTS") == "1"
errors: list[str] = []


def shot(page, name: str) -> None:
    if SAVE:
        SHOTS.mkdir(exist_ok=True)
        page.screenshot(path=str(SHOTS / f"{name}.png"), full_page=True)


def login(page, email: str) -> None:
    page.goto(f"{BASE}/login")
    page.get_by_label("Email").fill(email)
    page.get_by_label("Password").fill(PASSWORD)
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("heading", level=1)).to_contain_text(
        re.compile("Good (morning|afternoon|evening)")
    )


def logout(page) -> None:
    page.get_by_role("button", name="Sign out").click()
    expect(page).to_have_url(re.compile("/login"))


def main() -> int:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1366, "height": 900})
        page.on("pageerror", lambda e: errors.append(str(e)))

        # Student: dashboard → course → lesson → tutor → quiz
        login(page, "student@coursecore.dev")
        shot(page, "student-dashboard")
        page.goto(f"{BASE}/courses/python-for-data-analysis")
        expect(page.get_by_role("heading", name="Python for Data Analysis")).to_be_visible()
        page.get_by_role(
            "link", name=re.compile("^(Continue learning|Start the course|Review the course)")
        ).click()
        expect(page.get_by_role("button", name=re.compile("Mark as complete|Completed"))).to_be_visible()
        page.goto(f"{BASE}/courses/docker-kubernetes-fundamentals?tab=tutor")
        page.get_by_placeholder("Ask a question about the course").fill("What does a readiness probe do?")
        page.get_by_role("button", name="Ask").click()
        expect(page.get_by_text("From the course:").last).to_be_visible(timeout=30000)
        shot(page, "student-tutor")
        logout(page)

        # Instructor: grading assistant and AI course designer
        login(page, "maya.chen@coursecore.dev")
        page.goto(f"{BASE}/grading")
        page.get_by_role("button", name="Suggest a grade").click()
        expect(page.get_by_text("suggested")).to_be_visible(timeout=30000)
        page.goto(f"{BASE}/ai-studio")
        page.get_by_label("What should the course teach?").fill("Accessibility for web developers")
        page.get_by_role("button", name="Draft outline").click()
        expect(page.get_by_text("Learners will be able to")).to_be_visible(timeout=60000)
        shot(page, "instructor-ai-studio")
        logout(page)

        # Admin: people management
        login(page, "admin@coursecore.dev")
        page.goto(f"{BASE}/users")
        expect(page.get_by_role("heading", name="People")).to_be_visible()
        browser.close()

    if errors:
        print("Uncaught page errors:", *errors, sep="\n  ")
        return 1
    print("Smoke test passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
