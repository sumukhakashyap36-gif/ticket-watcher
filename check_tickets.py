import argparse
import os
import re
import sys
import urllib.error
import urllib.request
from typing import Optional, Tuple

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

TARGET_URL = (
    "https://in.bookmyshow.com/events/bengaluru-jatre-grand-finale-concert/et5s4zc8ye"
)
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
VIEWPORT = {"width": 1366, "height": 768}

BOOK_BUTTON_PATTERN = re.compile(
    r"^\s*(book|book\s+tickets|book\s+now)\s*$", re.IGNORECASE
)

CHALLENGE_TITLE_MARKERS = (
    "just a moment",
    "attention required",
    "access denied",
    "cloudflare",
)

CHALLENGE_BODY_MARKERS = (
    "just a moment",
    "checking your browser",
    "verify you are human",
    "enable javascript and cookies to continue",
    "sorry, you have been blocked",
)


def send_ntfy_alert(topic: str) -> None:
    """Send an urgent push notification to the configured ntfy.sh topic."""
    url = f"https://ntfy.sh/{topic}"
    body = b"Sunidhi Chauhan & Sanjith Hegde tickets are open! Tap to book now."
    headers = {
        "Title": "Bengaluru Jatre Tickets LIVE!",
        "Priority": "urgent",
        "Tags": "ticket,rotating_light",
        "Click": TARGET_URL,
        "Content-Type": "text/plain; charset=utf-8",
    }
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            print(f"[ALERT SENT] ntfy.sh responded with HTTP {resp.status}.")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"Failed to send ntfy alert (HTTP {exc.code}): {detail}"
        ) from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Failed to reach ntfy.sh: {exc.reason}") from exc


def is_cloudflare_challenge(
    page, status_code: Optional[int]
) -> Tuple[bool, str]:
    """Return (True, reason) if the page shows a Cloudflare or anti-bot block."""
    title = (page.title() or "").strip()
    title_lower = title.lower()
    for marker in CHALLENGE_TITLE_MARKERS:
        if marker in title_lower:
            return True, f"page title matched '{marker}' ('{title}')"

    challenge_selectors = (
        "#challenge-running",
        "#challenge-form",
        ".cf-browser-verification",
        "iframe[src*='challenges.cloudflare.com']",
    )
    for selector in challenge_selectors:
        try:
            if page.locator(selector).count() > 0:
                return True, f"challenge element '{selector}' present"
        except Exception:
            pass

    body_text = ""
    try:
        body_text = page.locator("body").inner_text(timeout=5000) or ""
    except Exception:
        pass
    body_lower = body_text.lower()

    for marker in CHALLENGE_BODY_MARKERS:
        if marker in body_lower:
            return True, f"page body matched '{marker}'"

    if status_code in (403, 429, 503) and "bengaluru jatre" not in body_lower:
        return True, f"received HTTP {status_code} without event content"

    return False, ""


def find_booking_button(page) -> Optional[str]:
    """Return the label of a visible, enabled booking CTA if present."""
    candidates = page.locator("button, [role='button'], a").filter(
        has_text=BOOK_BUTTON_PATTERN
    )
    count = candidates.count()
    for idx in range(count):
        el = candidates.nth(idx)
        try:
            if not el.is_visible():
                continue
            if not el.is_enabled():
                continue
            if el.get_attribute("disabled") is not None:
                continue
            if (el.get_attribute("aria-disabled") or "").lower() == "true":
                continue
            label = " ".join((el.inner_text() or "").split())
            if BOOK_BUTTON_PATTERN.match(label):
                return label
        except Exception:
            continue
    return None


def check_availability() -> str:
    """Load the BookMyShow event page and return 'open', 'unavailable', or 'blocked'."""
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=USER_AGENT,
            viewport=VIEWPORT,
            locale="en-IN",
            timezone_id="Asia/Kolkata",
            extra_http_headers={"Accept-Language": "en-IN,en;q=0.9"},
        )
        page = context.new_page()
        try:
            print(f"[CHECK] Navigating to {TARGET_URL}")
            response = page.goto(
                TARGET_URL, wait_until="domcontentloaded", timeout=45000
            )
            status_code = response.status if response else None

            try:
                page.wait_for_load_state("networkidle", timeout=10000)
            except PlaywrightTimeoutError:
                pass
            page.wait_for_timeout(3000)

            blocked, reason = is_cloudflare_challenge(page, status_code)
            if blocked:
                print(
                    f"[BLOCKED] Challenge or block detected ({reason}; HTTP {status_code}). "
                    "Skipping alert to avoid false positives."
                )
                return "blocked"

            title = (page.title() or "").strip()
            button_label = find_booking_button(page)
            if button_label:
                print(
                    f"[OPEN] Tickets appear LIVE! Found enabled button '{button_label}' "
                    f"(HTTP {status_code}, title='{title}')."
                )
                return "open"

            print(
                f"[UNAVAILABLE] Tickets not open yet — no enabled 'Book' / 'Book tickets' / "
                f"'Book Now' button found (HTTP {status_code}, title='{title}')."
            )
            return "unavailable"
        finally:
            context.close()
            browser.close()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check BookMyShow ticket availability and send ntfy.sh alerts."
    )
    parser.add_argument(
        "--test-alert",
        action="store_true",
        help="Send a test ntfy.sh notification immediately without checking BookMyShow.",
    )
    args = parser.parse_args()

    ntfy_topic = os.environ.get("NTFY_TOPIC", "").strip()

    if args.test_alert:
        if not ntfy_topic:
            print(
                "[ERROR] NTFY_TOPIC environment variable is required for --test-alert.",
                file=sys.stderr,
            )
            return 1
        print("[TEST] Sending test alert via ntfy.sh...")
        send_ntfy_alert(ntfy_topic)
        return 0

    status = check_availability()
    if status == "open":
        if not ntfy_topic:
            print(
                "[ERROR] Tickets are OPEN, but NTFY_TOPIC environment variable is not set.",
                file=sys.stderr,
            )
            return 1
        send_ntfy_alert(ntfy_topic)

    return 0


if __name__ == "__main__":
    sys.exit(main())
