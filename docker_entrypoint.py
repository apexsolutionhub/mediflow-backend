"""Start the API only after one container finishes schema migration.

MySQL cannot roll back a half-finished migration. If two containers migrate at
once, or Swarm restarts the container while migrate is still creating tables,
the next start fails with "table already exists" and the site returns Bad Gateway.
"""

import os
import subprocess
import sys
import time

import pymysql

LOCK_NAME = "mediflow_migrate"
LOCK_WAIT_SECONDS = 600
CONNECT_ATTEMPTS = 60


def env(name, default=""):
    return os.environ.get(name, default)


def connect():
    last_error = None
    for attempt in range(1, CONNECT_ATTEMPTS + 1):
        try:
            return pymysql.connect(
                host=env("DB_HOST", "127.0.0.1"),
                port=int(env("DB_PORT", "3306")),
                user=env("DB_USER", "root"),
                password=env("DB_PASSWORD", ""),
                database=env("DB_NAME", "Clinical_DB"),
                charset="utf8mb4",
                autocommit=True,
            )
        except pymysql.MySQLError as exc:
            last_error = exc
            print(f"Waiting for MySQL ({attempt}/{CONNECT_ATTEMPTS}): {exc}", flush=True)
            time.sleep(2)
    raise SystemExit(f"MySQL did not become ready: {last_error}")


def run_manage(*args):
    subprocess.check_call([sys.executable, "manage.py", *args])


def main():
    connection = connect()
    try:
        with connection.cursor() as cursor:
            print("Waiting for the schema migration lock.", flush=True)
            cursor.execute("SELECT GET_LOCK(%s, %s)", (LOCK_NAME, LOCK_WAIT_SECONDS))
            locked = cursor.fetchone()[0]
            if locked != 1:
                raise SystemExit("Could not get the schema migration lock.")
            print("Schema migration lock acquired.", flush=True)
            try:
                run_manage("migrate", "--noinput")
                run_manage("collectstatic", "--noinput")
            finally:
                cursor.execute("SELECT RELEASE_LOCK(%s)", (LOCK_NAME,))
                print("Schema migration lock released.", flush=True)
    finally:
        connection.close()

    os.execvp(
        "gunicorn",
        [
            "gunicorn",
            "config.wsgi:application",
            "--bind",
            "0.0.0.0:8000",
            "--workers",
            "3",
            "--access-logfile",
            "-",
            "--error-logfile",
            "-",
        ],
    )


if __name__ == "__main__":
    main()
