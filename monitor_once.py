import asyncio
import json
import os
import re
from pathlib import Path
from bs4 import BeautifulSoup
import httpx
from aiogram import Bot

BOT_TOKEN = os.environ["BOT_TOKEN"]
TARGET_CHAT_ID = int(os.environ["TARGET_CHAT_ID"])

CHANNELS = [
    
    "DelaemVmecte",
    "ru_schools_armenia",
    "mama_alanya",
    "family_in_dubai",
    "stambuls",
    "Stambul_Tursia",
    "erevanmoms",
    "moscowmommies"
    ""

    # добавляй сюда нужные каналы без @
]
KEYWORD_RE = re.compile(
    r"\b(?:ищу|нужен|посовет\w*|порекоменд\w*|есть)\s+репетитор\w*\s+по\s+(?:математик\w*|английск\w*)\b",
    re.IGNORECASE,
)
STATE_FILE = Path("state.json")


def load_state() -> dict[str, int]:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {}


def save_state(state: dict[str, int]) -> None:
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


async def fetch_posts(client: httpx.AsyncClient, username: str) -> list[dict]:
    username = username.lstrip("@")
    resp = await client.get(
        f"https://t.me/s/{username}",
        headers={"User-Agent": "Mozilla/5.0"},
    )
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    posts = []
    for widget in soup.select(".tgme_widget_message"):
        data_post = widget.get("data-post", "")
        m = re.search(r"/(\d+)$", data_post)
        if not m:
            continue
        text_el = widget.select_one(".tgme_widget_message_text")
        text = text_el.get_text("\n", strip=True) if text_el else ""
        posts.append({
            "id": int(m.group(1)),
            "text": text,
            "url": f"https://t.me/{data_post}",
        })
    return sorted(posts, key=lambda x: x["id"])


async def main():
    bot = Bot(token=BOT_TOKEN)
    state = load_state()
    changed = False

    async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
        try:
            for ch in CHANNELS:
                try:
                    posts = await fetch_posts(client, ch)
                    if not posts:
                        continue

                    last_id = state.get(ch)
                    if last_id is None:
                        state[ch] = posts[-1]["id"]
                        changed = True
                        continue

                    new_posts = [p for p in posts if p["id"] > last_id]
                    for post in new_posts:
                        if post["text"] and KEYWORD_RE.search(post["text"]):
                            msg = (
                                f"🔔 Совпадение в @{ch}\n\n"
                                f"{post['text'][:600]}\n\n"
                                f"🔗 {post['url']}"
                            )
                            await bot.send_message(TARGET_CHAT_ID, msg, disable_web_page_preview=True)

                    if new_posts:
                        state[ch] = new_posts[-1]["id"]
                        changed = True
                except Exception as e:
                    print(f"[{ch}] ошибка: {e}")
        finally:
            await bot.session.close()

    if changed:
        save_state(state)


if __name__ == "__main__":
    asyncio.run(main())
