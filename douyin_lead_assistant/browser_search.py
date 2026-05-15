from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, asdict
from pathlib import Path
from urllib.parse import urljoin

from .core import douyin_search_url


@dataclass
class VideoCandidate:
    title: str
    url: str
    author: str = ""
    source_keyword: str = ""


async def search_videos_with_browser(keyword: str, user_data_dir: Path, max_items: int = 20, headless: bool = False) -> list[VideoCandidate]:
    """Open Douyin search page with a persistent local browser profile.

    The user logs in manually. This function does not bypass login, CAPTCHA, slider,
    rate limits, or any anti-abuse mechanism. It only extracts visible public links
    already rendered in the browser.
    """
    from playwright.async_api import async_playwright

    url = douyin_search_url(keyword)
    user_data_dir.mkdir(parents=True, exist_ok=True)

    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=str(user_data_dir),
            headless=headless,
            viewport={"width": 1400, "height": 900},
            locale="zh-CN",
        )
        page = context.pages[0] if context.pages else await context.new_page()
        await page.goto(url, wait_until="domcontentloaded", timeout=60000)
        print("已打开搜索页。如果未登录，请在浏览器里手动登录。登录完成后回到终端等待提取。")
        await page.wait_for_timeout(8000)
        # Gentle scroll to render visible search results only.
        for _ in range(3):
            await page.mouse.wheel(0, 900)
            await page.wait_for_timeout(1500)

        anchors = await page.eval_on_selector_all(
            "a[href]",
            """els => els.map(a => ({href: a.href, text: (a.innerText || a.title || '').trim()}))""",
        )
        await context.close()

    candidates: list[VideoCandidate] = []
    seen: set[str] = set()
    for a in anchors:
        href = a.get("href", "")
        text = re.sub(r"\s+", " ", a.get("text", "")).strip()
        if not href:
            continue
        if not _looks_like_video_url(href):
            continue
        href = urljoin("https://www.douyin.com", href)
        if href in seen:
            continue
        seen.add(href)
        candidates.append(VideoCandidate(title=text[:120], url=href, source_keyword=keyword))
        if len(candidates) >= max_items:
            break
    return candidates


def _looks_like_video_url(url: str) -> bool:
    patterns = ["/video/", "/note/", "modal_id=", "aweme_id="]
    return "douyin.com" in url and any(p in url for p in patterns)


def save_video_candidates(candidates: list[VideoCandidate], output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps([asdict(x) for x in candidates], ensure_ascii=False, indent=2), encoding="utf-8")
    return output_path


def run_browser_search(keyword: str, user_data_dir: Path, output_path: Path, max_items: int = 20, headless: bool = False) -> Path:
    candidates = asyncio.run(search_videos_with_browser(keyword, user_data_dir, max_items=max_items, headless=headless))
    return save_video_candidates(candidates, output_path)
