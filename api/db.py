import os

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

url = os.environ.get("DATABASE_URL") or URL.create(
    "postgresql+psycopg",
    username=os.environ["DB_USER"],
    password=os.environ["DB_PASSWORD"],
    host="db",
    database="mandarim",
)
engine = create_engine(url, pool_pre_ping=True, hide_parameters=True)


def run(conn, sql, **params):
    return conn.execute(text(sql), params)
