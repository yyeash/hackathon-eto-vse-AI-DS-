"""Pydantic schemas and strict Enums for test_branch FastAPI backend."""
from __future__ import annotations

from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, Field


class ClinicTitle(str, Enum):
    DIRECTOR = "Руководитель"
    DOCTOR = "Врач"
    ADMIN = "Администратор"
    ORTHODONTIST = "Ортодонт"
    DENTIST = "Стоматолог"
    PEDIATRIC_DENTIST = "Детский стоматолог"
    ASSISTANT = "Ассистент врача"


class ContactOutcome(str, Enum):
    BOOKED = "booked"
    DECLINED = "declined"
    NO_ANSWER = "no_answer"


class ProfileType(str, Enum):
    YOUNG_MOTHER = "young_mother"
    ELDERLY = "elderly"
    BUSY_PRO = "busy_pro"
    UNFINISHED_TREATMENT = "unfinished_treatment"


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


class FirstVisitInput(BaseModel):
    visit_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    service_name: str = Field(..., min_length=2, max_length=200)
    doctor: str = Field(default="Дежурный врач", min_length=2, max_length=120)
    amount: float = Field(default=0.0, ge=0.0, le=5_000_000.0)
    comment: str = Field(default="", max_length=1000)


class PatientCreateRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    gender: Literal["Женский", "Мужской"]
    age: int = Field(..., ge=1, le=120)
    phone: str = Field(..., min_length=5, max_length=32)
    first_visit: Optional[FirstVisitInput] = None


class OfferGenerateRequest(BaseModel):
    patient_id: int = Field(..., ge=1)
    profile_type: Optional[ProfileType] = None
    trigger_code: Optional[str] = Field(default=None, max_length=64)
    variant_index: int = Field(default=0, ge=0, le=100)


class ContactStatusPatchRequest(BaseModel):
    status: ContactOutcome
    appointment_date: Optional[str] = Field(default=None, max_length=64)
    admin_notes: Optional[str] = Field(default=None, max_length=1000)


class StaffCreateRequest(BaseModel):
    full_name: str = Field(..., min_length=3, max_length=150)
    clinic_title: ClinicTitle
    age: int = Field(..., ge=18, le=90)
    gender: Literal["Женский", "Мужской"]
