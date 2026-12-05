from sqlalchemy import inspect, text

from database import SessionLocal, engine
import models


def migrate_school_year_sessions():
    """Create missing academic-year sessions and attach existing records to them."""
    inspector = inspect(engine)
    with engine.begin() as connection:
        session_columns = {
            column["name"]
            for column in inspector.get_columns("school_year_sessions")
        }
        if "status" not in session_columns:
            connection.execute(
                text(
                    "ALTER TABLE school_year_sessions ADD COLUMN status "
                    "VARCHAR NOT NULL DEFAULT 'a_venir'"
                )
            )

        connection.execute(
            text(
                "UPDATE school_year_sessions SET status = 'cloturee' "
                "WHERE status = 'en_cours' AND id NOT IN ("
                "SELECT MIN(id) FROM school_year_sessions WHERE status = 'en_cours')"
            )
        )
        in_progress_index = next(
            index
            for index in models.SchoolYearSession.__table__.indexes
            if index.name == "uq_school_year_one_session_in_progress"
        )
        in_progress_index.create(connection, checkfirst=True)

        evaluation_columns = {
            column["name"] for column in inspector.get_columns("evaluations")
        }
        if "session_id" not in evaluation_columns:
            connection.execute(
                text(
                    "ALTER TABLE evaluations ADD COLUMN session_id "
                    "INTEGER REFERENCES school_year_sessions(id)"
                )
            )

        seance_columns = {
            column["name"] for column in inspector.get_columns("seances")
        }
        if "session_id" not in seance_columns:
            connection.execute(
                text(
                    "ALTER TABLE seances ADD COLUMN session_id "
                    "INTEGER REFERENCES school_year_sessions(id)"
                )
            )

    with SessionLocal() as db:
        school_years = db.query(models.SchoolYear).all()
        for school_year in school_years:
            middle_at = school_year.startAt + (
                school_year.endAt - school_year.startAt
            ) / 2
            existing_numbers = {session.number for session in school_year.sessions}
            if 1 not in existing_numbers:
                school_year.sessions.append(
                    models.SchoolYearSession(
                        number=1,
                        startAt=school_year.startAt,
                        endAt=middle_at,
                    )
                )
            if 2 not in existing_numbers:
                school_year.sessions.append(
                    models.SchoolYearSession(
                        number=2,
                        startAt=middle_at,
                        endAt=school_year.endAt,
                    )
                )
        db.flush()

        sessions_by_year = {
            school_year.id: {
                session.number: session for session in school_year.sessions
            }
            for school_year in school_years
        }

        for evaluation in db.query(models.Evaluation).filter(
            models.Evaluation.session_id.is_(None)
        ):
            school_year_id = evaluation.classe.schoolYear_id
            sessions = sessions_by_year[school_year_id]
            session_two = sessions[2]
            evaluation.session_id = (
                session_two.id
                if evaluation.date.date() >= session_two.startAt.date()
                else sessions[1].id
            )

        for seance in db.query(models.Seance).filter(models.Seance.session_id.is_(None)):
            school_year_id = seance.timeTableLine.timetable.schoolYear_id
            sessions = sessions_by_year[school_year_id]
            session_two = sessions[2]
            seance.session_id = (
                session_two.id
                if seance.date.date() >= session_two.startAt.date()
                else sessions[1].id
            )

        db.commit()
