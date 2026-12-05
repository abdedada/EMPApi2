"""Add the evaluation opening flag to existing databases."""

from sqlalchemy import inspect, text

from database import engine


def migrate_evaluation_opned() -> None:
    """Add ``evaluations.opned`` with a closed default when it is missing."""
    inspector = inspect(engine)
    if "evaluations" not in inspector.get_table_names():
        raise RuntimeError(
            "Cannot migrate evaluation opening flag: evaluations table does not exist"
        )

    column_names = {
        column["name"] for column in inspector.get_columns("evaluations")
    }
    if "opned" not in column_names:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "ALTER TABLE evaluations ADD COLUMN opned "
                    "BOOLEAN NOT NULL DEFAULT FALSE"
                )
            )


if __name__ == "__main__":
    migrate_evaluation_opned()
    print("Added evaluations.opned column.")
