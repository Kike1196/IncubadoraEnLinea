"""PostgreSQL connection URL normalization for Render and Neon."""
from sqlalchemy.engine import URL, make_url


def normalized_database_url(value: str) -> URL:
    url = make_url(value)
    if url.drivername == "postgres":
        url = url.set(drivername="postgresql")
    if url.get_backend_name() != "postgresql":
        raise ValueError("DATABASE_URL debe apuntar a PostgreSQL.")
    if url.host and url.host.endswith(".neon.tech") and "sslmode" not in url.query:
        url = url.update_query_dict({"sslmode": "require"})
    return url
