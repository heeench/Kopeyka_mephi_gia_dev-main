"""Minimal Selenium smoke runner for local frontend checks."""
from __future__ import annotations

from argparse import ArgumentParser
from contextlib import suppress
from pathlib import Path
import sys
import time

from selenium import webdriver
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.common.by import By
from selenium.webdriver.safari.options import Options as SafariOptions


def parse_args() -> ArgumentParser:
    parser = ArgumentParser(description="Run a minimal Selenium smoke check against the frontend.")
    parser.add_argument("--url", default="http://localhost:5173/sign-in", help="Page URL to open")
    parser.add_argument("--wait", type=float, default=2.0, help="Seconds to wait for the page to settle")
    parser.add_argument(
        "--selector",
        default="body",
        help="CSS selector to verify after the page opens",
    )
    return parser


def main() -> int:
    args = parse_args().parse_args()
    options = SafariOptions()

    try:
        driver = webdriver.Safari(options=options)
    except WebDriverException as exc:
        print("Failed to start Safari WebDriver.")
        print("Make sure Safari is installed and 'Develop > Allow Remote Automation' is enabled.")
        print(f"Original error: {exc}")
        return 1

    try:
        driver.get(args.url)
        time.sleep(args.wait)
        element = driver.find_element(By.CSS_SELECTOR, args.selector)
        print(f"Opened: {driver.current_url}")
        print(f"Title: {driver.title}")
        print(f"Selector found: {args.selector}")
        print(f"Tag name: {element.tag_name}")
        return 0
    finally:
        with suppress(Exception):
            driver.quit()


if __name__ == "__main__":
    sys.exit(main())
