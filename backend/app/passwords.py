
from hashlib import scrypt
from secrets import compare_digest, token_bytes
from threading import BoundedSemaphore
import re

PREFIX = "scrypt:32768:8:3:"
FORMAT = re.compile(re.escape(PREFIX) + r"([0-9a-f]{32}):([0-9a-f]{64})")
slots = BoundedSemaphore(2)


def derive(password: str, salt: bytes) -> bytes:
    with slots:
        return scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=32768,
            r=8,
            p=3,
            maxmem=64 * 1024 * 1024,
            dklen=32,
        )


def hash_password(password: str) -> str:
    if not password:
        raise ValueError("Пустой пароль недопустим")
    salt = token_bytes(16)
    return PREFIX + salt.hex() + ":" + derive(password, salt).hex()


def verify_password(password: str, encoded: str) -> bool:
    match = FORMAT.fullmatch(encoded)
    if not match:
        return False
    salt, expected = map(bytes.fromhex, match.groups())
    return compare_digest(derive(password, salt), expected)
