from pathlib import Path
import os

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.db.base import Base
from app.models import conversation  # noqa: F401

config = context.config

# Read DATABASE_URL from the process environment, or from the repository-root
# .env without importing application settings (Alembic stays independent of Pydantic).
root_env = Path(__file__).resolve().parents[2] / ".env"
if root_env.exists():
    for line in root_env.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            if key.strip() == "DATABASE_URL" and "DATABASE_URL" not in os.environ:
                os.environ["DATABASE_URL"] = value.strip().strip("\"'")

database_url = os.environ.get("DATABASE_URL", "postgresql+psycopg://postgres:change_me@localhost:5432/what_can_i_do")
config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
target_metadata = Base.metadata


def run_migrations_offline():
    context.configure(url=database_url, target_metadata=target_metadata, literal_binds=True, dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    connectable = engine_from_config(config.get_section(config.config_ini_section, {}), prefix="sqlalchemy.", poolclass=pool.NullPool, connect_args={"connect_timeout": 5})
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

