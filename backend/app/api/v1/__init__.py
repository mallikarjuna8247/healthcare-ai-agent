"""API v1 router."""

from fastapi import APIRouter

from app.api.v1.routes import (
    appointments,
    auth,
    chat,
    clinical_notes,
    conversations,
    departments,  # New
    doctor_departments,
    documents,
    doctors,
    medications,
    patient_assignments,
    patients,
    system,
)

api_router = APIRouter()

api_router.include_router(system.router, prefix="/system", tags=["system"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(conversations.router, prefix="/conversations", tags=["conversations"])
api_router.include_router(chat.router, prefix="/chat", tags=["chat"])
api_router.include_router(documents.router, prefix="/documents", tags=["documents"])
api_router.include_router(
    medications.router,
    prefix="/medications",
    tags=["medications"],
)

api_router.include_router(
    appointments.router,
    prefix="/appointments",
    tags=["appointments"],
)

api_router.include_router(
    patients.router,
    prefix="/patients",
    tags=["patients"],
)

api_router.include_router(
    clinical_notes.router,
    prefix="/clinical-notes",
    tags=["clinical-notes"],
)

api_router.include_router(
    doctors.router,
    prefix="/doctors",
    tags=["doctors"],
)

api_router.include_router(
    departments.router,
    prefix="/departments",
    tags=["departments"],
)

api_router.include_router(
    doctor_departments.router,
    tags=["doctor-departments"],
)

api_router.include_router(
    patient_assignments.router,
    prefix="/patient-assignments",
    tags=["patient-assignments"],
)