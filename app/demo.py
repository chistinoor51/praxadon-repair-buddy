from contextlib import contextmanager
from pathlib import Path
import re
from time import time


DEMO_CAP = 24
DEMO_DURATION = 4 * 60 * 60
CLEANUP_GRACE = 3 * 60
DEMO_PREFIX = "repairbuddy_demo_"
DEMO_NAME = re.compile(r"repairbuddy_demo_([0-9]{10})_([a-f0-9]{16})")
SEED_ROOT = Path(__file__).resolve().parent.parent
SEED_SCHEMA = re.compile(r"^([ \t]*(?:CREATE DATABASE IF NOT EXISTS|USE)\s+)praxadon_repair_buddy\b", re.I | re.M)


class DemoError(RuntimeError):
    pass


def demo_expiry(name):
    match = DEMO_NAME.fullmatch(name) if isinstance(name, str) else None
    return int(match.group(1)) if match else None


@contextmanager
def schema_lock(connection):
    with connection.cursor() as cursor:
        cursor.execute("SELECT GET_LOCK('praxadon_repairbuddy_demo_v1', 4) AS acquired")
        if cursor.fetchone()["acquired"] != 1:
            raise DemoError("Demo setup is busy. Try again in a moment.")
        try:
            yield cursor
        finally:
            cursor.execute("SELECT RELEASE_LOCK('praxadon_repairbuddy_demo_v1')")


def active_schemas(cursor, now):
    cursor.execute("SELECT SCHEMA_NAME AS name FROM information_schema.SCHEMATA WHERE LEFT(SCHEMA_NAME, %s) = %s",
                   (len(DEMO_PREFIX), DEMO_PREFIX))
    active = {}
    for row in cursor.fetchall():
        name = row["name"]
        expires = demo_expiry(name)
        if expires is None:
            continue
        if expires + CLEANUP_GRACE <= now:
            cursor.execute(f"DROP DATABASE `{name}`")
        else:
            active[name] = expires
    return active


def seed_sources(name):
    if demo_expiry(name) is None:
        raise DemoError("Invalid demo database name.")
    for script, expected in (("tables.sql", 2), ("data.sql", 1)):
        raw = (SEED_ROOT / script).read_text(encoding="utf-8-sig")
        rewritten, count = SEED_SCHEMA.subn(lambda match: f"{match[1]}`{name}`", raw)
        if count != expected:
            raise DemoError(f"The {script} file uses an unexpected database name.")
        yield rewritten


def private_schema(connection, browser_key):
    if not re.fullmatch(r"[a-f0-9]{16}", browser_key):
        raise DemoError("Invalid demo session.")
    with schema_lock(connection) as cursor:
        now = int(time())
        active = active_schemas(cursor, now)
        for name, expires in active.items():
            if name.endswith(f"_{browser_key}") and expires > now:
                return name
        if len(active) >= DEMO_CAP:
            raise DemoError("The demo is full. Try again later when a session expires.")
        name = f"{DEMO_PREFIX}{now + DEMO_DURATION}_{browser_key}"
        scripts = list(seed_sources(name))
        try:
            for script in scripts:
                cursor.execute(script)
                while cursor.nextset():
                    pass
        except Exception:
            connection.rollback()
            cursor.execute(f"DROP DATABASE IF EXISTS `{name}`")
            raise
        return name


def prune(connection):
    with schema_lock(connection) as cursor:
        return len(active_schemas(cursor, int(time())))
