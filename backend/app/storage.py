
from contextlib import asynccontextmanager
from hashlib import sha256
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import HTTPException
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def make_pool():
    options = dict(row_factory=dict_row, connect_timeout=5)
    dsn = os.getenv("DATABASE_URL", "")
    if not dsn and not os.getenv("PGHOST"):
        options.update(
            host="127.0.0.1",
            port=int(os.environ.get("FURNITURE_PORT", 5433)),
            user="furniture_backend",
            dbname="furniture_store",
            password=os.getenv("BACKEND_PASSWORD", ""),
        )
    return ConnectionPool(
        dsn,
        kwargs=options,
        min_size=1,
        max_size=8,
        timeout=5,
        open=False,
        check=ConnectionPool.check_connection,
    )


pool = None


@asynccontextmanager
async def lifespan(app):
    global pool
    pool = make_pool()
    pool.open()
    try:
        yield
    finally:
        pool.close()


def conn():
    return pool.connection()


def claim_request(c, key, body):
    fingerprint = sha256(body.model_dump_json().encode()).hexdigest()
    inserted = c.execute(
        """
        INSERT INTO shop_api.order_requests(request_id,fingerprint)
        VALUES (%s,%s) ON CONFLICT DO NOTHING RETURNING request_id
    """,
        (key, fingerprint),
    ).fetchone()
    if inserted:
        return None
    existing = c.execute(
        """
        SELECT fingerprint,order_id FROM shop_api.order_requests WHERE request_id=%s
    """,
        (key,),
    ).fetchone()
    if existing["fingerprint"] != fingerprint:
        raise HTTPException(409, "Этот ключ уже использован для другого заказа")
    return existing["order_id"]
