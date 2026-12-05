from sqlalchemy import inspect, text

from database import engine


DEFAULT_LYCEE_NAME = "Lycée principal"


def migrate_lycee():
    """Add lycee support while preserving all existing classes."""
    inspector = inspect(engine)
    if "lycees" not in inspector.get_table_names():
        raise RuntimeError("Could not create the lycees table")

    with engine.begin() as connection:
        lycee_exists = connection.execute(
            text("SELECT id FROM lycees WHERE nom = :nom"),
            {"nom": DEFAULT_LYCEE_NAME},
        ).first()
        if lycee_exists:
            default_id = lycee_exists[0]
        else:
            result = connection.execute(
                text("INSERT INTO lycees (nom) VALUES (:nom)"),
                {"nom": DEFAULT_LYCEE_NAME},
            )
            default_id = result.lastrowid

        columns = {
            column["name"]
            for column in inspect(connection).get_columns("classes")
        }
        if "lycee_id" not in columns:
            connection.execute(
                text("ALTER TABLE classes ADD COLUMN lycee_id INTEGER")
            )

        lycee_columns = {
            column["name"]
            for column in inspect(connection).get_columns("lycees")
        }
        if "affectation" not in lycee_columns:
            connection.execute(text(
                "ALTER TABLE lycees ADD COLUMN affectation "
                "VARCHAR NOT NULL DEFAULT 'permanent'"
            ))

        connection.execute(text(
            "UPDATE lycees SET created_at = CURRENT_TIMESTAMP "
            "WHERE created_at IS NULL"
        ))

        connection.execute(
            text("UPDATE classes SET lycee_id = :default_id WHERE lycee_id IS NULL"),
            {"default_id": default_id},
        )
        connection.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_classes_lycee_id "
                "ON classes (lycee_id)"
            )
        )

        duplicates = connection.execute(text(
            "SELECT 1 FROM classes "
            "WHERE lycee_id IS NOT NULL "
            "GROUP BY lycee_id, schoolYear_id, label, filiere "
            "HAVING COUNT(*) > 1 LIMIT 1"
        )).first()
        if duplicates is None:
            connection.execute(text(
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_classe_lycee_year "
                "ON classes (lycee_id, schoolYear_id, label, filiere)"
            ))


if __name__ == "__main__":
    migrate_lycee()
