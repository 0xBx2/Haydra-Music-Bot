"""Create the assistant's SESSION_STRING on your own machine.

Run this on your PC, not on the server:

    python make_session.py

It asks for your API_ID / API_HASH (from my.telegram.org), then the phone
number of the assistant account, then the code Telegram sends to that
account. By default it writes the session string to session_string.txt next
to this file, readable only by you, and prints just the path. Paste that
line into .env as SESSION_STRING and never post it anywhere.

    python make_session.py --print     # show it on screen instead of a file
    python make_session.py --out x.txt # write it somewhere else

Why not in a server panel console: console output is kept by the panel and
can be read by anyone who can open that server, so a session string printed
there is a login handed to whoever looks. On your own machine the only copy
is the file you write.

Do not use a "session generator" bot in Telegram for this. Those bots
receive a full login to your account, which is the same as giving someone
your password.
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import os
from pathlib import Path

from pyrogram import Client

WARNING = """\
! This line is a full login to the assistant account. Anyone who has it can
! use that account without a password and without a code. Put it straight
! into .env and nowhere else: not in a chat, not in a screenshot, not in the
! repo. If it leaks, change that account's password in Telegram, which ends
! every old session.
!
! السطر ده دخول كامل لحساب المساعد. اللي معاه يقدر يستخدم الحساب من غير
! باسورد ومن غير كود. حطه في .env وبس: مش في شات، مش في سكرين شوت، مش في
! الريبو. لو اتسرّب، غيّر باسورد الحساب من تليجرام، ده بيلغي كل الجلسات."""


def write_private(path: Path, line: str) -> Path:
    """اكتب السطر في ملف يقراه انت بس (600) من أول لحظة إنشائه."""
    path = Path(path)
    if path.parent and not path.parent.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
    # O_CREAT مع 0o600 معناها الملف بيتولد مقفول، مفيش لحظة يكون فيها مفتوح
    handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(handle, "w", encoding="utf-8") as stream:
        stream.write(line.strip() + "\n")
    try:
        path.chmod(0o600)
    except OSError:
        pass  # ويندوز ماعندهوش نفس الصلاحيات، ومش مشكلة هنا
    return path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create the assistant account's SESSION_STRING."
    )
    parser.add_argument(
        "--print",
        dest="show",
        action="store_true",
        help="print the session string on screen instead of writing a file",
    )
    parser.add_argument(
        "--out",
        default="session_string.txt",
        help="where to write it (default: session_string.txt next to this file)",
    )
    return parser.parse_args()


async def main() -> int:
    args = parse_args()

    api_id = input("API_ID: ").strip()
    if not api_id.isdigit():
        print("API_ID لازم يكون رقم من my.telegram.org.")
        return 1

    # getpass مابيطبعش اللي بتكتبه، عشان الهاش مايتشافش على الشاشة
    api_hash = getpass.getpass("API_HASH (مش هيظهر وانت بتكتب): ").strip()
    if not api_hash:
        print("API_HASH فاضي.")
        return 1

    async with Client("make_session", api_id=int(api_id), api_hash=api_hash,
                      in_memory=True) as app:
        me = await app.get_me()
        print(f"\nLogged in as {me.first_name} (id {me.id})")
        line = await app.export_session_string()

    print()
    print(WARNING)
    print()

    if args.show:
        print("SESSION_STRING:")
        print(line)
        return 0

    path = write_private(Path(args.out), line)
    print(f"SESSION_STRING اتكتب في: {path.resolve()}")
    print("افتح الملف، وخد السطر اللي جواه، وحطه في .env جنب SESSION_STRING=.")
    print("بعد ما تحطه، امسح الملف: rm session_string.txt")
    print("لو عايزه على الشاشة بدل الملف: python make_session.py --print")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
