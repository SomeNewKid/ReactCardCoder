"""Playwright screenshot capture for the website."""

from __future__ import annotations

import asyncio
from pathlib import Path

from playwright.async_api import async_playwright

VIEWPORT_WIDTH = 800
VIEWPORT_HEIGHT = 600
CARD_SELECTOR = "#card"
JPEG_QUALITY = 70


def capture_card_screenshots(
    *,
    url: str,
    output_dir: Path,
    card_selector: str = CARD_SELECTOR,
) -> tuple[Path, Path]:
    """Capture default and hover-state screenshots of the card page."""
    return asyncio.run(
        capture_card_screenshots_async(
            url=url,
            output_dir=output_dir,
            card_selector=card_selector,
        )
    )


async def capture_card_screenshots_async(
    *,
    url: str,
    output_dir: Path,
    card_selector: str = CARD_SELECTOR,
) -> tuple[Path, Path]:
    """Capture default and hover-state screenshots of the card page."""
    output_dir.mkdir(parents=True, exist_ok=True)
    front_path = output_dir / "card-front.jpg"
    hover_path = output_dir / "card-hover.jpg"

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        try:
            page = await browser.new_page(
                viewport={"width": VIEWPORT_WIDTH, "height": VIEWPORT_HEIGHT}
            )
            await page.goto(url, wait_until="networkidle")
            card = page.locator(card_selector)
            await card.wait_for(state="visible")
            await card.screenshot(path=front_path, type="jpeg", quality=JPEG_QUALITY)

            await card.hover()
            await page.wait_for_timeout(800)
            await card.screenshot(path=hover_path, type="jpeg", quality=JPEG_QUALITY)
        finally:
            await browser.close()

    return front_path, hover_path
