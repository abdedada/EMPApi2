"""Compatibility entry point for the student-number constraint migration."""
from migrate_student_constraint import migrate_student_constraint


if __name__ == "__main__":
    migrate_student_constraint()
    print("Removed obsolete student number constraint.")
