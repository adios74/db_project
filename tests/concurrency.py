
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import monotonic, sleep
from uuid import uuid4

import psycopg
from dotenv import load_dotenv
from psycopg.types.json import Jsonb


def connect():
    return psycopg.connect(
        host="127.0.0.1",
        port=int(os.getenv("FURNITURE_PORT", "5433")),
        dbname=os.getenv("SHOP_TEST_DB", "furniture_store"),
        user="furniture_backend",
        password=os.environ["BACKEND_PASSWORD"],
        options="-c statement_timeout=10000 -c default_transaction_isolation=read\\ committed",
    )


def run():
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    if os.getenv("SHOP_TEST") != "1":
        raise SystemExit("Используйте тестовую БД и задайте SHOP_TEST=1")
    with connect() as a, connect() as b:
        sku = "RACE-" + uuid4().hex
        a.execute(
            "SELECT * FROM furniture.import_products(%s)",
            (
                Jsonb(
                    [
                        dict(
                            category_id=1,
                            sku=sku,
                            name="Конкурентный резерв",
                            price=500,
                        )
                    ]
                ),
            ),
        )
        pid = a.execute(
            "SELECT product_id FROM furniture.products WHERE sku=%s", (sku,)
        ).fetchone()[0]
        a.execute("SELECT furniture.receive_supply(1,%s,%s,1,250)", (pid, sku))
        a.commit()
        items = Jsonb([dict(product_id=pid, quantity=1)])
        sql = "SELECT furniture.place_order(%s,%s)"
        for commit in (True, False):
            first = a.execute(sql, (1, items)).fetchone()[0]
            with ThreadPoolExecutor(1) as pool:
                second = pool.submit(b.execute, sql, (2, items))
                try:
                    deadline = monotonic() + 5
                    while not a.execute(
                        "SELECT pg_backend_pid()=ANY(pg_blocking_pids(%s))",
                        (b.info.backend_pid,),
                    ).fetchone()[0]:
                        if monotonic() > deadline or second.done():
                            raise AssertionError("Ожидание блокировки не зафиксировано")
                        sleep(0.025)
                    if commit:
                        a.commit()
                    else:
                        a.rollback()
                except BaseException:
                    a.rollback()
                    raise
                if commit:
                    try:
                        second.result()
                    except psycopg.Error as error:
                        assert error.sqlstate == "P2001", error.sqlstate
                        b.rollback()
                    else:
                        raise AssertionError("Двойная продажа")
                    winner = first
                else:
                    winner = second.result().fetchone()[0]
                    b.commit()
                stock = (
                    "SELECT available_qty FROM furniture.products WHERE product_id=%s"
                )
                assert a.execute(stock, (pid,)).fetchone()[0] == 0
                a.execute("SELECT furniture.finish_order(%s,true)", (winner,))
                assert a.execute(stock, (pid,)).fetchone()[0] == 1
                a.commit()
                print(
                    "COMMIT → P2001" if commit else "ROLLBACK → второй резерв успешен"
                )
        a.execute(
            "UPDATE furniture.products SET active=false WHERE product_id=%s", (pid,)
        )


if __name__ == "__main__":
    run()
