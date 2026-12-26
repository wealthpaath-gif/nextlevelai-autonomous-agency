"""2-Way Conversational AI Discord Bot for NextLevel AI HQ (Groq/Gemini + Hermes Commands)."""

from __future__ import annotations

import os

from core.config import AgencyConfig
from departments.discord_bot import handle_discord_command
from departments.viral_agency import _call_free_llm


def generate_conversational_reply(user_message: str, channel_name: str = "general") -> str:
    """Handle both !commands and natural AI chat like Antigravity inside Discord."""
    text = user_message.strip()
    if text.startswith("!"):
        return handle_discord_command(text)

    cfg = AgencyConfig()
    system_context = (
        f"You are Hermes, the AI Director for {cfg.brand_name} (India-based Hinglish, "
        f"target {cfg.target_followers_per_platform:,}/platform by {cfg.target_deadline}). "
        f"Current Discord channel: #{channel_name}. "
        "Keep WealthPaath (English) and NextLevel AI (Hinglish) strictly separate. "
        "Reply naturally in helpful, concise Hinglish like a smart AI teammate. "
        "If the user asks to generate a reel/short or check status, tell them you can trigger "
        "`!generate`, `!topic <topic>`, `!style <fast|deep>`, `!affiliate <id> <url>`, or `!status`."
    )
    reply = _call_free_llm(f"{system_context}\n\nUser: {text}\nHermes:")
    if reply:
        return reply[:1900]
    return (
        "Hermes online hai! Commands use kar sakte ho: "
        "`!status`, `!generate`, `!topic <topic>`, `!style <fast|deep>`, `!affiliate <id> <url>`."
    )


def run_discord_bot() -> None:
    """Start 2-way Discord gateway bot using DISCORD_BOT_TOKEN."""
    import discord

    token = os.getenv("DISCORD_BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("DISCORD_BOT_TOKEN is missing in environment.")

    intents = discord.Intents.default()
    intents.message_content = True
    client = discord.Client(intents=intents)

    @client.event
    async def on_ready() -> None:
        print(f"Hermes 2-Way Discord Bot logged in as {client.user}")

    @client.event
    async def on_message(message: discord.Message) -> None:
        if message.author == client.user or message.author.bot:
            return
        ch_name = getattr(message.channel, "name", "dm")
        reply = generate_conversational_reply(message.content, channel_name=ch_name)
        await message.reply(reply[:1900], mention_author=False)

    client.run(token)


if __name__ == "__main__":
    run_discord_bot()
