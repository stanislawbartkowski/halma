"""Set a new password for an account, for someone who forgot theirs: uv run reset_password.py NAME

This also logs the account out everywhere. The server can keep running.
"""

import argparse
import getpass

from accounts import MIN_PASSWORD, hasher
from storage import Storage


def main() -> None:
    parser = argparse.ArgumentParser(description="Set a new password for a Halma account.")
    parser.add_argument("name")
    name = parser.parse_args().name

    storage = Storage()
    user = storage.find_user(name)
    if user is None:
        raise SystemExit(f"There is no account with the name {name}")
    password = getpass.getpass(f"New password for {user.name}: ")
    if len(password) < MIN_PASSWORD:
        raise SystemExit(f"A password needs at least {MIN_PASSWORD} characters")
    if getpass.getpass("The same again: ") != password:
        raise SystemExit("The passwords are different, so nothing was changed")
    storage.change_password(user.id, hasher.hash(password))
    print("Done")


if __name__ == "__main__":
    main()
