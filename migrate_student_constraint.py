"""Remove the obsolete per-class student-number uniqueness constraint."""
import re

from sqlalchemy import inspect

from database import engine


def migrate_student_constraint():
    """Allow duplicate student numbers; idMassar remains the unique identifier."""
    connection = engine.raw_connection()
    try:
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys = OFF")
        indexes = cursor.execute("PRAGMA index_list(students)").fetchall()
        obsolete = []
        for index in indexes:
            name = index[1]
            unique = index[2]
            origin = index[3] if len(index) > 3 else None
            columns = [
                column[2]
                for column in cursor.execute(
                    f'PRAGMA index_info("{name.replace(chr(34), chr(34) * 2)}")'
                ).fetchall()
            ]
            if unique and len(columns) == 2 and set(columns) == {"num", "classe_id"}:
                obsolete.append((name, origin))

        inline_constraint = any(origin == "u" for _, origin in obsolete)
        if inline_constraint:
            _rebuild_students_without_constraint(cursor, obsolete)
        else:
            for name, _ in obsolete:
                escaped_name = name.replace('"', '""')
                cursor.execute(f'DROP INDEX "{escaped_name}"')

        connection.commit()
        cursor.execute("PRAGMA foreign_keys = ON")
    except Exception:
        connection.rollback()
        connection.cursor().execute("PRAGMA foreign_keys = ON")
        raise
    finally:
        connection.close()
    with engine.connect() as check:
        if any(
            index["unique"] and set(index["column_names"]) == {"num", "classe_id"}
            for index in inspect(check).get_indexes("students")
        ):
            raise RuntimeError("Could not remove obsolete student number constraint")


def _rebuild_students_without_constraint(cursor, obsolete_indexes):
    schema = cursor.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='students'"
    ).fetchone()
    if not schema or not schema[0]:
        raise RuntimeError("Cannot find the students table definition")
    if cursor.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='students_new'"
    ).fetchone():
        raise RuntimeError("A temporary students_new table already exists")

    table_sql = schema[0]
    table_sql, renamed = re.subn(
        r"^CREATE TABLE\s+(?:[\"`]?students[\"`]?)",
        "CREATE TABLE students_new",
        table_sql,
        count=1,
        flags=re.IGNORECASE,
    )
    if not renamed:
        raise RuntimeError("Cannot prepare the students table for migration")

    identifier = r'(?:["`])?'
    column = identifier + r"num" + identifier
    class_column = identifier + r"classe_id" + identifier
    constraint = re.compile(
        r",\s*(?:CONSTRAINT\s+(?:[\"`]\w+[\"`]|[A-Za-z_]\w*)\s+)?"
        r"UNIQUE\s*\(\s*" + column + r"\s*,\s*" + class_column + r"\s*\)",
        re.IGNORECASE,
    )
    table_sql, removed = constraint.subn("", table_sql, count=1)
    if not removed:
        raise RuntimeError("Cannot locate the inline student number constraint")

    indexes_and_triggers = cursor.execute(
        "SELECT type, sql FROM sqlite_master "
        "WHERE tbl_name='students' AND type IN ('index', 'trigger') AND sql IS NOT NULL"
    ).fetchall()
    obsolete_names = {name for name, _ in obsolete_indexes}
    retained_sql = [
        sql for kind, sql in indexes_and_triggers
        if kind == "trigger" or not any(
            name in sql for name in obsolete_names
        )
    ]
    columns = [
        row[1] for row in cursor.execute("PRAGMA table_info(students)").fetchall()
    ]
    quoted_columns = ", ".join(f'"{name.replace(chr(34), chr(34) * 2)}"' for name in columns)

    cursor.execute(table_sql)
    cursor.execute(
        f"INSERT INTO students_new ({quoted_columns}) "
        f"SELECT {quoted_columns} FROM students"
    )
    cursor.execute("DROP TABLE students")
    cursor.execute("ALTER TABLE students_new RENAME TO students")
    for sql in retained_sql:
        cursor.execute(sql)


if __name__ == "__main__":
    migrate_student_constraint()
    print("Removed obsolete student number constraint.")
