"""Add an access code to evaluations in existing databases."""

from sqlalchemy import inspect, text

from database import engine


def migrate_evaluation_access_code() -> None:
    """Add the nullable access-code column when it is missing."""
    inspector = inspect(engine)
    if "evaluations" not in inspector.get_table_names():
        raise RuntimeError(
            "Cannot migrate evaluation access code: evaluations table does not exist"
        )

    column_names = {
        column["name"] for column in inspector.get_columns("evaluations")
    }
    if "access_code" not in column_names:
        with engine.begin() as connection:
            connection.execute(
                text("ALTER TABLE evaluations ADD COLUMN access_code VARCHAR(4)")
            )


if __name__ == "__main__":
    migrate_evaluation_access_code()
    print("Added evaluations.access_code column.")
