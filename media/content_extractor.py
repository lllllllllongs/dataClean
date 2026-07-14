"""Page extraction: httpx -> Playwright (wait for anti-bot redirect)"""
import re
import os
import httpx
from playwright.async_api import async_playwright

BROWSER_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}


async def extract_page(url: str) -> dict | None:
    print(f"  [extract] {url[:80]}")

    # ---- Try httpx ----
    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True,
                                      headers=BROWSER_HEADERS, http2=True) as client:
            resp = await client.get(url)
            html = resp.text
        if html and len(html) > 500:
            result = _parse_html(html, url)
            if result and len(result["text"]) >= 200:
                print(f"  [httpx] OK: {len(result['text'])} chars")
                return result
        print(f"  [httpx] Got {len(html)} chars, need browser")
    except Exception as e:
        print(f"  [httpx] Failed: {e}")

    # ---- Playwright: wait for anti-bot redirect ----
    print(f"  [pw] Launching browser...")
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                viewport={"width": 1280, "height": 800},
                locale="zh-CN",
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
            )
            page = await context.new_page()
            # Block heavy resources
            await page.route("**/*.{png,jpg,jpeg,gif,svg,mp4,webm,mp3,woff2,css,ttf,woff}", lambda r: r.abort())

            print(f"  [pw] Navigating...")
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            print(f"  [pw] Initial title: {(await page.title())[:60]}")

            # Wait for anti-bot page to resolve (Sina Visitor System auto-redirects)
            for attempt in range(8):
                await page.wait_for_timeout(2000)
                title = (await page.title()) or ""
                url_now = page.url
                print(f"  [pw] Attempt {attempt+1}: title='{title[:60]}' url='{url_now[:80]}'")

                # Check if we got past the anti-bot wall
                if "Visitor" not in title and "验证" not in title:
                    print(f"  [pw] Anti-bot passed!")
                    break

            # Scroll for lazy content
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight/2)")
            await page.wait_for_timeout(500)
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await page.wait_for_timeout(1000)

            html = await page.content()
            print(f"  [pw] Final HTML: {len(html)} chars")
            await browser.close()

            result = _parse_html(html, url)
            if result:
                print(f"  [pw] Parsed: {len(result['text'])} chars")
                return result
            print(f"  [pw] Parse failed")

    except Exception as e:
        print(f"  [pw] Error: {e}")

    return None


def _parse_html(html: str, url: str = "") -> dict | None:
    if not html or len(html) < 200:
        return None

    title = ""
    for pattern in [
        r'<title[^>]*>(.*?)</title>',
        r'<meta\s+property="og:title"\s+content="([^"]+)"',
    ]:
        m = re.search(pattern, html, re.I | re.S)
        if m:
            title = re.sub(r"<[^>]+>", "", m.group(1)).strip()
            title = re.sub(r"\s*[-|_]\s*.+$", "", title)
            if len(title) > 3: break

    for tag in ["script","style","nav","footer","header","iframe","noscript","svg"]:
        html = re.sub(rf"<{tag}[\s\S]*?</{tag}>", "", html, flags=re.I)

    text_blocks = []
    for m in re.finditer(
        r"<(?:p|article|div|section|h[1-6]|li|span|blockquote|pre|td|dd)[^>]*>(.*?)</(?:p|article|div|section|h[1-6]|li|span|blockquote|pre|td|dd)>",
        html, re.I | re.S
    ):
        block = re.sub(r"<[^>]+>", "", m.group(1)).strip()
        block = re.sub(r"\s+", " ", block)
        if len(block) > 15 and not block.startswith("{"):
            text_blocks.append(block)

    text = "\n\n".join(text_blocks)

    if len(text) < 200:
        body_m = re.search(r"<body[\s\S]*?</body>", html, re.I)
        if body_m:
            body = body_m.group(0)
            for tag in ["script","style","nav","footer","header","iframe","noscript","svg"]:
                body = re.sub(rf"<{tag}[\s\S]*?</{tag}>", "", body, flags=re.I)
            body = re.sub(r"<[^>]+>", " ", body)
            body = re.sub(r"\s+", " ", body).strip()
            if len(body) > len(text):
                text = body

    if not text or len(text) < 100:
        return None

    return {"title": title or "Untitled", "description": text[:500], "text": text, "images": [], "duration": 0.0}