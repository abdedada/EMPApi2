from pydantic import AliasChoices, AliasPath, BaseModel, EmailStr, Field, field_validator, model_validator
from enum import Enum
from typing import Optional
from datetime import datetime, time
from typing import List, Any, Literal


# User Schemas
class UserBase(BaseModel):
    """Schéma de base pour les utilisateurs"""
    username: str
    email: EmailStr


class UserCreate(UserBase):
    """Schéma pour créer un utilisateur"""
    password: str


class UserUpdate(BaseModel):
    """Schéma pour mettre à jour un utilisateur"""
    email: Optional[EmailStr] = None
    password: Optional[str] = None


class User(UserBase):
    """Schéma pour retourner un utilisateur"""
    id: int
    is_active: bool

    class Config:
        from_attributes = True


class UserLogin(BaseModel):
    """Schéma pour le login"""
    username: str
    password: str


class Token(BaseModel):
    """Schéma pour le token JWT"""
    access_token: str
    refresh_token: str
    token_type: str
    expires_in: int


class RefreshTokenRequest(BaseModel):
    """Schéma pour renouveler un token d'accès"""
    refresh_token: str


class TokenData(BaseModel):
    """Schéma pour les données du token"""
    username: Optional[str] = None


# ==================== SCHÉMAS ÉDUCATIFS ====================

# SchoolYear Schemas
class SchoolYearBase(BaseModel):
    """Schéma de base pour une année scolaire"""
    label: str
    startAt: datetime
    endAt: datetime
    enabled: bool = True
    current: bool = False

    @model_validator(mode="after")
    def validate_date_range(self):
        if self.startAt >= self.endAt:
            raise ValueError("endAt must be later than startAt")
        return self


class SchoolYearCreate(SchoolYearBase):
    """Schéma pour créer une année scolaire"""
    pass


class SchoolYearUpdate(BaseModel):
    """Schéma pour mettre à jour une année scolaire"""
    label: Optional[str] = None
    startAt: Optional[datetime] = None
    endAt: Optional[datetime] = None
    enabled: Optional[bool] = None
    current: Optional[bool] = None


class SchoolYear(SchoolYearBase):
    """Schéma pour retourner une année scolaire"""
    id: int
    created_at: datetime
    sessions: List["SchoolYearSession"] = Field(default_factory=list)

    class Config:
        from_attributes = True


# SchoolYearSession Schemas
class SchoolYearSessionBase(BaseModel):
    """Schéma de base pour une session d'année scolaire."""
    number: int = Field(ge=1, le=2)
    startAt: datetime
    endAt: datetime
    status: Literal["a_venir", "en_cours", "cloturee"] = "a_venir"

    @model_validator(mode="after")
    def validate_date_range(self):
        if self.startAt >= self.endAt:
            raise ValueError("endAt must be later than startAt")
        return self


class SchoolYearSessionCreate(SchoolYearSessionBase):
    pass


class SchoolYearSessionUpdate(BaseModel):
    number: Optional[int] = Field(default=None, ge=1, le=2)
    startAt: Optional[datetime] = None
    endAt: Optional[datetime] = None
    status: Optional[Literal["a_venir", "en_cours", "cloturee"]] = None


class SchoolYearSession(SchoolYearSessionBase):
    id: int
    schoolYear_id: int
    created_at: datetime

    class Config:
        from_attributes = True


class SessionControlCreate(BaseModel):
    number: Optional[int] = Field(default=None, ge=1, le=4)
    seance_id: int
    mode: Literal["application", "papier", "pratique"] = Field(
        validation_alias=AliasChoices("mode", "type")
    )
    evaluation_id: Optional[int] = None
    title: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("title", "titre"),
    )

    @model_validator(mode="after")
    def require_evaluation_for_application(self):
        if self.mode == "application" and self.evaluation_id is None:
            raise ValueError("evaluation_id is required for application controls")
        if self.mode != "application" and self.evaluation_id is not None:
            raise ValueError("evaluation_id is only valid for application controls")
        return self


class SessionControlUpdate(BaseModel):
    title: Optional[str] = None


class SessionControl(BaseModel):
    id: int
    session_id: int
    classe_id: int
    seance_id: int
    number: int
    mode: Literal["application", "papier", "pratique"]
    evaluation_id: Optional[int] = None
    title: Optional[str] = None
    date: datetime
    created_at: datetime

    class Config:
        from_attributes = True


class ControlGradeUpdate(BaseModel):
    score: Optional[float] = Field(default=None, ge=0, le=20)
    remark: Optional[str] = None


class ControlGrade(BaseModel):
    id: int
    control_id: int
    student_id: int
    score: Optional[float] = Field(ge=0, le=20)
    remark: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class SessionParticipationGradeUpsert(BaseModel):
    score: float = Field(ge=0, le=20)
    remark: Optional[str] = None


class SessionParticipationGrade(BaseModel):
    id: int
    session_id: int
    student_id: int
    score: float = Field(ge=0, le=20)
    remark: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


SchoolYear.model_rebuild()


# Classe Schemas
class LyceeBase(BaseModel):
    nom: str
    affectation: Literal["permanent", "temporaire"]


class LyceeCreate(LyceeBase):
    pass


class LyceeUpdate(BaseModel):
    nom: Optional[str] = None
    affectation: Optional[Literal["permanent", "temporaire"]] = None


class Lycee(LyceeBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


class ClasseBase(BaseModel):
    """Schéma de base pour une classe"""
    label: str
    filiere: str
    schoolYear_id: int
    lycee_id: Optional[int] = None


class ClasseCreate(ClasseBase):
    """Schéma pour créer une classe"""
    pass


class ClasseUpdate(BaseModel):
    """Schéma pour mettre à jour une classe"""
    label: Optional[str] = None
    filiere: Optional[str] = None
    schoolYear_id: Optional[int] = None
    lycee_id: Optional[int] = None


class Classe(ClasseBase):
    """Schéma pour retourner une classe"""
    id: int
    lycee_id: int
    lycee: Optional[Lycee] = None
    created_at: datetime

    class Config:
        from_attributes = True


# Module Schemas
class ModuleBase(BaseModel):
    """Schéma de base pour un module"""
    titre: str
    num: Optional[int] = None


class ModuleCreate(ModuleBase):
    """Schéma pour créer un module"""
    pass


class ModuleUpdate(BaseModel):
    """Schéma pour mettre à jour un module"""
    titre: Optional[str] = None
    num: Optional[int] = None


class Module(ModuleBase):
    """Schéma pour retourner un module"""
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


# Chapitre Schemas
class ChapitreBase(BaseModel):
    """Schéma de base pour un chapitre"""
    num: int
    titre: str
    module_id: int


class ChapitreCreate(ChapitreBase):
    """Schéma pour créer un chapitre"""
    pass


class ChapitreUpdate(BaseModel):
    """Schéma pour mettre à jour un chapitre"""
    num: Optional[int] = None
    titre: Optional[str] = None
    module_id: Optional[int] = None


class Chapitre(ChapitreBase):
    """Schéma pour retourner un chapitre"""
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


# Question Schemas
class QuestionType(str, Enum):
    QCM = "QCM"
    VRAI_FAUX = "vrai/faux"
    TEXTE = "texte"
    REPONSE_COURTE = "reponse_courte"
    QUESTION_OUVERTE = "question_ouverte"
    TEXTE_A_TROUS = "texte_a_trous"
    ASSOCIATION = "association"
    ORDONNANCEMENT = "ordonnancement"


class QuestionBase(BaseModel):
    """Schéma de base pour une question"""
    enonce: str
    type: QuestionType
    content: Optional[dict] = None
    chapitre_id: int
    points: float = 1.0


class QuestionCreate(QuestionBase):
    """Schéma pour créer une question"""
    pass


class QuestionUpdate(BaseModel):
    """Schéma pour mettre à jour une question"""
    enonce: Optional[str] = None
    type: Optional[QuestionType] = None
    content: Optional[dict] = None
    chapitre_id: Optional[int] = None
    points: Optional[float] = None


class Question(QuestionBase):
    """Schéma pour retourner une question"""
    type: str
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


# Evaluation Schemas
class EvaluationBase(BaseModel):
    """Schéma de base pour une évaluation"""
    num: str
    date: datetime
    classe_id: int
    module_id: int
    session_id: Optional[int] = None
    duree: int
    type: str
    nbr_questions: int
    opned: bool = False


class EvaluationCreate(EvaluationBase):
    """Schéma pour créer une évaluation"""
    access_code: str = Field(pattern=r"^[0-9]{4}$")


class EvaluationUpdate(BaseModel):
    """Schéma pour mettre à jour une évaluation"""
    num: Optional[str] = None
    date: Optional[datetime] = None
    classe_id: Optional[int] = None
    module_id: Optional[int] = None
    session_id: Optional[int] = None
    duree: Optional[int] = None
    type: Optional[str] = None
    nbr_questions: Optional[int] = None
    opned: Optional[bool] = None
    access_code: Optional[str] = Field(default=None, pattern=r"^[0-9]{4}$")

    @field_validator("access_code")
    @classmethod
    def validate_access_code(cls, value):
        if value is None:
            raise ValueError("Le code d'accès doit contenir exactement 4 chiffres")
        return value


class Evaluation(EvaluationBase):
    """Schéma pour retourner une évaluation"""
    id: int
    session_id: int
    created_at: datetime

    class Config:
        from_attributes = True


class EvaluationOuverte(Evaluation):
    """Évaluation publique avec le libellé de sa classe."""
    classe_nom: str = Field(validation_alias=AliasPath("classe", "label"))


class EvaluationQuestionsSet(BaseModel):
    """Schéma pour définir les questions d'une évaluation"""
    question_ids: List[int]


# Student Schemas
class StudentBase(BaseModel):
    """Schéma de base pour un étudiant"""
    num: str
    idMassar: Optional[str] = None
    nom: str
    sexe: Optional[str] = None  # M ou F
    classe_id: int
    photo: Optional[str] = None
    enabled: bool = True


class StudentCreate(StudentBase):
    """Schéma pour créer un étudiant"""
    pass


class StudentUpdate(BaseModel):
    """Schéma pour mettre à jour un étudiant"""
    num: Optional[str] = None
    idMassar: Optional[str] = None
    nom: Optional[str] = None
    sexe: Optional[str] = None
    classe_id: Optional[int] = None
    photo: Optional[str] = None
    enabled: Optional[bool] = None


class Student(StudentBase):
    """Schéma pour retourner un étudiant"""
    id: int
    created_at: datetime
    changeEnabledAt: datetime
    nombre_absences: int
    somme_notes_participation: float

    class Config:
        from_attributes = True


# Reponse Schemas
class ReponseBase(BaseModel):
    """Schéma de base pour une réponse"""
    evaluation_id: int
    student_id: int
    content: Optional[dict] = None
    score: Optional[float] = None
    submittedAt: Optional[datetime] = None
    durationUsed: Optional[int] = None


class ReponseCreate(ReponseBase):
    """Schéma pour créer une réponse"""
    pass


class ReponseExamenCreate(BaseModel):
    """Démarrage d'une tentative d'examen."""
    evaluation_id: int = Field(gt=0)
    student_id: int = Field(gt=0)


class ReponseAutosave(BaseModel):
    """Données d'une sauvegarde automatique ou d'une soumission."""
    content: dict[str, Any]
    durationUsed: int = Field(ge=0)


class ReponseUpdate(BaseModel):
    """Schéma pour mettre à jour une réponse"""
    content: Optional[dict] = None
    score: Optional[float] = None
    submittedAt: Optional[datetime] = None
    durationUsed: Optional[int] = None


class Reponse(ReponseBase):
    """Schéma pour retourner une réponse"""
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


# ==================== SCHÉMAS PRÉSENCE ET PARTICIPATION ====================

# Timetable Schemas
class TimetableBase(BaseModel):
    """Schéma de base pour un emploi du temps"""
    schoolYear_id: int
    startAt: datetime
    endAt: datetime


class TimetableCreate(TimetableBase):
    """Schéma pour créer un emploi du temps"""
    pass


class TimetableUpdate(BaseModel):
    """Schéma pour mettre à jour un emploi du temps"""
    schoolYear_id: Optional[int] = None
    startAt: Optional[datetime] = None
    endAt: Optional[datetime] = None


class Timetable(TimetableBase):
    """Schéma pour retourner un emploi du temps"""
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


# TimeTableLine Schemas
class TimeTableLineBase(BaseModel):
    """Schéma de base pour une ligne d'emploi du temps"""
    timetable_id: int
    classe_id: int
    startAt: time  # Format HH:MM:SS (ex: "09:00:00") — Pydantic parse automatiquement
    endAt: time    # Format HH:MM:SS (ex: "11:00:00")
    day: int      # 1=lundi, 2=mardi, ..., 7=dimanche


class TimeTableLineCreate(TimeTableLineBase):
    """Schéma pour créer une ligne d'emploi du temps"""
    pass


class TimeTableLineUpdate(BaseModel):
    """Schéma pour mettre à jour une ligne d'emploi du temps"""
    timetable_id: Optional[int] = None
    classe_id: Optional[int] = None
    startAt: Optional[time] = None
    endAt: Optional[time] = None
    day: Optional[int] = None


class TimeTableLine(TimeTableLineBase):
    """Schéma pour retourner une ligne d'emploi du temps"""
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


# Seance Schemas
class SeanceBase(BaseModel):
    """Schéma de base pour une séance"""
    timetable_line_id: int
    session_id: Optional[int] = None
    date: datetime
    realise: bool = False
    contenu: Optional[str] = None


class SeanceCreate(SeanceBase):
    """Schéma pour créer une séance"""
    pass


class SeanceUpdate(BaseModel):
    """Schéma pour mettre à jour une séance"""
    timetable_line_id: Optional[int] = None
    session_id: Optional[int] = None
    date: Optional[datetime] = None
    realise: Optional[bool] = None
    contenu: Optional[str] = None


class Seance(SeanceBase):
    """Schéma pour retourner une séance"""
    id: int
    session_id: int
    created_at: datetime

    class Config:
        from_attributes = True


# Group Schemas
class GroupBase(BaseModel):
    """Schéma de base pour un groupe stable"""
    nom: str
    classe_id: int


class GroupCreate(GroupBase):
    pass


class GroupUpdate(BaseModel):
    nom: Optional[str] = None


class Group(GroupBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


class GroupStudent(BaseModel):
    id: int
    group_id: Optional[int]
    student_id: int
    seance_id: int

    class Config:
        from_attributes = True


# NoteGroupe Schemas
class NoteGroupeBase(BaseModel):
    group_id: int
    seance_id: int
    note: float
    remarques: Optional[str] = None


class NoteGroupeCreate(NoteGroupeBase):
    pass


class NoteGroupeUpdate(BaseModel):
    note: Optional[float] = None
    remarques: Optional[str] = None


class NoteGroupe(NoteGroupeBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


# Sequence Schemas
def _normalize_sequence_type(value):
    if value == "activite_preparatif":
        return "activité préparatif"
    return value


class SequenceBase(BaseModel):
    seance_id: int
    type: Literal[
        "cours",
        "exercice",
        "tp",
        "evaluation",
        "activité préparatif",
        "autre",
    ]
    duree: int = Field(gt=0)
    contenu: str
    chapitre_id: int

    @field_validator("type", mode="before")
    @classmethod
    def normalize_type(cls, value):
        return _normalize_sequence_type(value)


class SequenceCreate(SequenceBase):
    pass


class SequenceUpdate(BaseModel):
    seance_id: Optional[int] = None
    type: Optional[
        Literal[
            "cours",
            "exercice",
            "tp",
            "evaluation",
            "activité préparatif",
            "autre",
        ]
    ] = None
    duree: Optional[int] = Field(default=None, gt=0)
    contenu: Optional[str] = None
    chapitre_id: Optional[int] = None

    @field_validator("type", mode="before")
    @classmethod
    def normalize_type(cls, value):
        return _normalize_sequence_type(value)


class Sequence(SequenceBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


# Absence Schemas
class AbsenceBase(BaseModel):
    """Schéma de base pour une absence"""
    student_id: int
    seance_id: int
    raison: Optional[str] = None


class AbsenceCreate(AbsenceBase):
    """Schéma pour créer une absence"""
    pass


class AbsenceUpdate(BaseModel):
    """Schéma pour mettre à jour une absence"""
    student_id: Optional[int] = None
    seance_id: Optional[int] = None
    raison: Optional[str] = None


class Absence(AbsenceBase):
    """Schéma pour retourner une absence"""
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


# Participation Schemas
class ParticipationBase(BaseModel):
    """Schéma de base pour une participation"""
    student_id: int
    seance_id: int
    note: Optional[float] = None
    remarques: Optional[str] = None


class ParticipationCreate(ParticipationBase):
    """Schéma pour créer une participation"""
    pass


class ParticipationUpdate(BaseModel):
    """Schéma pour mettre à jour une participation"""
    student_id: Optional[int] = None
    seance_id: Optional[int] = None
    note: Optional[float] = None
    remarques: Optional[str] = None


class Participation(ParticipationBase):
    """Schéma pour retourner une participation"""
    id: int
    created_at: datetime

    class Config:
        from_attributes = True
