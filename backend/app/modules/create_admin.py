"""Create a new administrator from a trusted operator terminal."""

import argparse
import warnings
from getpass import GetPassWarning, getpass

from pydantic import ValidationError
from pymongo.errors import DuplicateKeyError, PyMongoError

from app.db.mongodb import mongo_manager
from app.modules.accounts import create_account
from app.schemas.auth import UserRegisterRequest, UserRole


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True)
    parser.add_argument("--full-name", required=True)
    args = parser.parse_args()

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", GetPassWarning)
            password = getpass("New administrator password: ")
            confirmation = getpass("Confirm password: ")
    except (GetPassWarning, EOFError, KeyboardInterrupt):
        print("Run this command from a terminal that supports hidden password input.")
        return 1
    if password != confirmation:
        print("Passwords do not match.")
        return 1
    try:
        payload = UserRegisterRequest(full_name=args.full_name, email=args.email, password=password)
    except ValidationError:
        print("Enter a valid name and email and a password of 12 to 128 characters.")
        return 1
    try:
        create_account(mongo_manager.connect(), payload, UserRole.ADMIN)
    except DuplicateKeyError:
        print("An account already exists with this email.")
        return 1
    except PyMongoError:
        print("Administrator creation failed. Check the database connection and permissions.")
        return 1
    finally:
        mongo_manager.close()

    print("Administrator account created.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
