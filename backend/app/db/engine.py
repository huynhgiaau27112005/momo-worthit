"""Build the async engine from DATABASE_URL, accepting Neon connection strings as pasted.

Neon's dashboard gives `postgresql://...?sslmode=require&channel_binding=require`, which
asyncpg can't take as-is. `normalize_database_url` rewrites it; `make_engine` also turns off
prepared-statement caching on Neon's pooled (`-pooler`) host, which runs PgBouncer in
transaction mode.
"""

from typing import Any
from uuid import uuid4

from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

_ASYNC_DRIVER = "postgresql+asyncpg"
# libpq-only query params asyncpg rejects
_DROP_PARAMS = ("channel_binding",)


def normalize_database_url(raw: str) -> str:
    url = make_url(raw.strip())
    if url.get_backend_name() in ("postgres", "postgresql"):
        url = url.set(drivername=_ASYNC_DRIVER)

    query = dict(url.query)
    if "sslmode" in query:
        query.setdefault("ssl", query.pop("sslmode"))
    for key in _DROP_PARAMS:
        query.pop(key, None)
    return url.set(query=query).render_as_string(hide_password=False)


def is_pooled(database_url: str) -> bool:
    host = make_url(database_url).host or ""
    return "-pooler." in host


def make_engine(database_url: str, **kwargs: Any) -> AsyncEngine:
    if is_pooled(database_url):
        connect_args = kwargs.setdefault("connect_args", {})
        connect_args.setdefault("statement_cache_size", 0)
        connect_args.setdefault("prepared_statement_cache_size", 0)
        connect_args.setdefault("prepared_statement_name_func", lambda: f"__asyncpg_{uuid4()}__")
    return create_async_engine(database_url, **kwargs)
