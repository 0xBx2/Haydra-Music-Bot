"""Create the assistant's SESSION_STRING on your own machine.

Run this on your PC, not on the server:

    python make_session.py

It asks for your API_ID / API_HASH (from my.telegram.org), then the phone
number of the assistant account, then the code Telegram sends to that
account. It prints one long line. Paste that line into .env as
SESSION_STRING and never post it anywhere.

Do not use a "session generator" bot in Telegram for this. Those bots receive
a full login to your account, which is the same as giving someone your
password.
"""

import asyncio

from pyrogram import Client


async def main() -> None:
    api_id = int(input("API_ID: ").strip())
    api_hash = input("API_HASH: ").strip()

    async with Client("make_session", api_id=api_id, api_hash=api_hash, in_memory=True) as app:
        me = await app.get_me()
        print(f"\nLogged in as {me.first_name} (id {me.id})")
        print("\nPaste this into .env as SESSION_STRING:\n")
        print(await app.export_session_string())


if __name__ == "__main__":
    asyncio.run(main())
