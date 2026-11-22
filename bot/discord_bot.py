"""Discord bot. Free. Needs a bot token and the Message Content intent."""

import asyncio
from datetime import datetime, timedelta, timezone

from check import (
    check_claim,
    format_reply,
    is_assistant_request,
    is_small_talk,
    is_training_request,
)
from messages import DEMO, HELP_TRIGGERS, START

IST = timezone(timedelta(hours=5, minutes=30))
CHECKING = "Checking…"

REACTIONS = {
    "true": "👍",
    "false": "👎",
    "misleading": "🤔",
    "unverified": "👀",
    "chat": "👋",
}


def _answer(text, session=""):
    cleaned = (text or "").strip()
    lowered = cleaned.lower()
    if lowered in HELP_TRIGGERS:
        return START, "👋"
    if lowered == "/demo":
        return DEMO, "👋"
    result = check_claim(cleaned, session=session)
    return format_reply(result), REACTIONS.get(result.get("verdict"), "👀")


def _is_quick(text):
    lowered = (text or "").strip().lower()
    if lowered in HELP_TRIGGERS or lowered == "/demo":
        return True
    return (
        is_small_talk(text)
        and not is_assistant_request(text)
        and not is_training_request(text)
    )


def run(token):
    try:
        import discord
    except ImportError:
        print("Discord library is missing. Run: python -m pip install -r bot/requirements.txt")
        return

    intents = discord.Intents.default()
    intents.message_content = True
    client = discord.Client(intents=intents)

    @client.event
    async def on_ready():
        print(
            f"Discord bot is running as {client.user}. Mention it or DM it.",
        )
        print(
            "NermaiPar Discord online at",
            datetime.now(IST).strftime("%Y-%m-%d %H:%M IST"),
        )

    @client.event
    async def on_message(message):
        if message.author.bot:
            return
        mentioned = client.user in message.mentions if client.user else False
        is_dm = message.guild is None
        if not mentioned and not is_dm:
            return
        text = message.content
        if client.user:
            text = text.replace(f"<@{client.user.id}>", " ").replace(f"<@!{client.user.id}>", " ")
        text = text.strip()
        session = str(message.author.id)
        if _is_quick(text):
            reply, emoji = _answer(text, session=session)
            await message.reply(reply[:1900], mention_author=False)
            if emoji:
                try:
                    await message.add_reaction(emoji)
                except (discord.HTTPException, discord.Forbidden):
                    pass
            return
        pending = await message.reply(CHECKING, mention_author=False)
        reply, emoji = _answer(text, session=session)
        body = reply[:1900] if reply else "Done."
        try:
            await pending.edit(content=body)
        except discord.HTTPException:
            await message.reply(body[:1900], mention_author=False)
        if emoji:
            try:
                await message.add_reaction(emoji)
            except (discord.HTTPException, discord.Forbidden):
                pass

    asyncio.run(client.start(token))