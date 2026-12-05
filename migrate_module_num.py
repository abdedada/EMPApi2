"""Add the optional module number column to existing databases."""
from sqlalchemy import inspect, text

from database import engine


def migrate_module_num() -> None:
    """Add ``modules.num`` when it is missing."""
    inspector = inspect(engine)
    if "modules" not in inspector.get_table_names():
        raise RuntimeError("Cannot migrate module number: modules table does not exist")

    column_names = {column["name"] for column in inspector.get_columns("modules")}
    if "num" not in column_names:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE modules ADD COLUMN num INTEGER"))


if __name__ == "__main__":
    migrate_module_num()
    print("Added nullable modules.num column.")
