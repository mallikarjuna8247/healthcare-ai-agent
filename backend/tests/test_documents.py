
from datetime import date, time
from uuid import uuid4

import pytest

from app.models import Organization
from app.models.appointment import Appointment, AppointmentStatus
from app.models.document import Document, DocumentStatus
from app.models.user import Role, User


UPLOAD_URL = "/api/v1/documents/upload"
DOCUMENTS_URL = "/api/v1/documents"


@pytest.fixture
def mock_document_task(monkeypatch):
    from app.api.v1.routes import documents

    calls = []

    def mock_delay(*args, **kwargs):
        calls.append((args, kwargs))

    monkeypatch.setattr(
        documents.process_document_task,
        "delay",
        mock_delay,
    )

    return calls


@pytest.fixture
def upload_root(tmp_path, monkeypatch):
    from app.api.v1.routes import documents

    monkeypatch.setattr(documents, "UPLOAD_ROOT", tmp_path)
    return tmp_path



async def create_document(
    db_session,
    user,
    status=DocumentStatus.UPLOADED,
    filename="test.txt",
    patient_id=None,
):
    document = Document(
        uploaded_by_user_id=user.id,
        patient_id=patient_id,
        organization_id=user.organization_id,
        filename=f"{uuid4()}_{filename}",
        original_filename=filename,
        content_type="text/plain",
        file_size=100,
        storage_path=f"/tmp/{uuid4()}_{filename}",
        status=status,
        language="en",
        chunk_count=0,
        embedded_count=0,
        meta={},
    )

    db_session.add(document)
    await db_session.flush()

    return document

async def create_appointment(
    db_session,
    patient,
    doctor,
    status=AppointmentStatus.CONFIRMED,
    organization_id=None,
):
    appointment = Appointment(
        patient_id=patient.id,
        doctor_id=doctor.id,
        organization_id=organization_id or doctor.organization_id,
        appointment_date=date.today(),
        appointment_time=time(10, 0),
        reason="Synthetic medical consultation",
        status=status,
    )

    db_session.add(appointment)
    await db_session.flush()

    return appointment


@pytest.mark.asyncio
async def test_upload_txt_document(
    client,
    patient_headers,
    patient,
    upload_root,
    mock_document_task,
):
    response = await client.post(
        UPLOAD_URL,
        headers=patient_headers,
        files={
            "file": (
                "medical-notes.txt",
                b"This is synthetic medical document content.",
                "text/plain",
            )
        },
    )

    assert response.status_code == 202

    data = response.json()

    assert data["original_filename"] == "medical-notes.txt"
    assert data["content_type"] == "text/plain"
    assert data["status"] == DocumentStatus.UPLOADED.value
    assert data["uploaded_by_user_id"] == str(patient.id)

    saved_file = upload_root / str(patient.id) / data["filename"]

    assert saved_file.exists()
    assert saved_file.read_bytes() == (
        b"This is synthetic medical document content."
    )

    assert len(mock_document_task) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "filename,content_type",
    [
        ("report.pdf", "application/pdf"),
        (
            "report.docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ),
        ("report.txt", "text/plain"),
        ("report.csv", "text/csv"),
    ],
)
async def test_upload_supported_file_types(
    client,
    patient_headers,
    upload_root,
    mock_document_task,
    filename,
    content_type,
):
    response = await client.post(
        UPLOAD_URL,
        headers=patient_headers,
        files={
            "file": (filename, b"Synthetic document content.", content_type)
        },
    )

    assert response.status_code == 202
    assert response.json()["original_filename"] == filename


@pytest.mark.asyncio
async def test_upload_rejects_unsupported_extension(
    client,
    patient_headers,
    upload_root,
):
    response = await client.post(
        UPLOAD_URL,
        headers=patient_headers,
        files={
            "file": ("malware.exe", b"synthetic content", "application/octet-stream")
        },
    )

    assert response.status_code == 415


@pytest.mark.asyncio
async def test_upload_rejects_mismatched_content_type(
    client,
    patient_headers,
    upload_root,
):
    response = await client.post(
        UPLOAD_URL,
        headers=patient_headers,
        files={
            "file": ("report.pdf", b"synthetic content", "text/plain")
        },
    )

    assert response.status_code == 415


@pytest.mark.asyncio
async def test_upload_rejects_empty_file(
    client,
    patient_headers,
    upload_root,
):
    response = await client.post(
        UPLOAD_URL,
        headers=patient_headers,
        files={
            "file": ("empty.txt", b"", "text/plain")
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Uploaded file is empty"


@pytest.mark.asyncio
async def test_upload_sanitizes_path_traversal_filename(
    client,
    patient_headers,
    patient,
    upload_root,
    mock_document_task,
):
    response = await client.post(
        UPLOAD_URL,
        headers=patient_headers,
        files={
            "file": (
                "../../outside.txt",
                b"safe synthetic content",
                "text/plain",
            )
        },
    )

    assert response.status_code == 202

    data = response.json()

    assert data["original_filename"] == "outside.txt"

    saved_file = upload_root / str(patient.id) / data["filename"]

    assert saved_file.exists()
    assert saved_file.read_bytes() == b"safe synthetic content"


@pytest.mark.asyncio
async def test_upload_requires_authentication(
    client,
    upload_root,
):
    response = await client.post(
        UPLOAD_URL,
        files={
            "file": ("report.txt", b"content", "text/plain")
        },
    )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_upload_returns_503_when_task_cannot_be_queued(
    client,
    patient_headers,
    upload_root,
    monkeypatch,
):
    from app.api.v1.routes import documents

    def fail_to_queue(*args, **kwargs):
        raise RuntimeError("Synthetic queue failure")

    monkeypatch.setattr(
        documents.process_document_task,
        "delay",
        fail_to_queue,
    )

    response = await client.post(
        UPLOAD_URL,
        headers=patient_headers,
        files={
            "file": ("report.txt", b"synthetic content", "text/plain")
        },
    )

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Document saved, but processing could not be queued"
    )


@pytest.mark.asyncio
async def test_patient_can_list_own_documents(
    client,
    patient_headers,
    patient,
    db_session,
):
    await create_document(db_session, patient)

    response = await client.get(
        DOCUMENTS_URL,
        headers=patient_headers,
    )

    assert response.status_code == 200
    assert len(response.json()) == 1


@pytest.mark.asyncio
async def test_document_list_filters_by_status(
    client,
    patient_headers,
    patient,
    db_session,
):
    await create_document(
        db_session,
        patient,
        DocumentStatus.UPLOADED,
        "uploaded.txt",
    )

    await create_document(
        db_session,
        patient,
        DocumentStatus.COMPLETED,
        "completed.txt",
    )

    response = await client.get(
        DOCUMENTS_URL,
        params={"status": "completed"},
        headers=patient_headers,
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["status"] == "completed"


@pytest.mark.asyncio
async def test_document_list_supports_pagination(
    client,
    patient_headers,
    patient,
    db_session,
):
    for index in range(3):
        await create_document(
            db_session,
            patient,
            filename=f"document-{index}.txt",
        )

    response = await client.get(
        DOCUMENTS_URL,
        params={"skip": 0, "limit": 2},
        headers=patient_headers,
    )

    assert response.status_code == 200
    assert len(response.json()) == 2


@pytest.mark.asyncio
async def test_user_cannot_view_another_users_document(
    client,
    patient_headers,
    patient,
    doctor,
    db_session,
):
    document = await create_document(db_session, doctor)

    response = await client.get(
        f"{DOCUMENTS_URL}/{document.id}",
        headers=patient_headers,
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_user_gets_404_for_nonexistent_document(
    client,
    patient_headers,
):
    response = await client.get(
        f"{DOCUMENTS_URL}/{uuid4()}",
        headers=patient_headers,
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_document_status_progress(
    client,
    patient_headers,
    patient,
    db_session,
):
    document = await create_document(
        db_session,
        patient,
        DocumentStatus.COMPLETED,
    )

    response = await client.get(
        f"{DOCUMENTS_URL}/{document.id}/status",
        headers=patient_headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "completed"
    assert data["progress"] == 1.0


@pytest.mark.asyncio
async def test_user_can_delete_own_document(
    client,
    patient_headers,
    patient,
    db_session,
):
    document = await create_document(db_session, patient)

    response = await client.delete(
        f"{DOCUMENTS_URL}/{document.id}",
        headers=patient_headers,
    )

    assert response.status_code == 204


@pytest.mark.asyncio
async def test_user_cannot_delete_another_users_document(
    client,
    patient_headers,
    doctor,
    db_session,
):
    document = await create_document(db_session, doctor)

    response = await client.delete(
        f"{DOCUMENTS_URL}/{document.id}",
        headers=patient_headers,
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_doctor_can_upload_for_confirmed_patient(
    client,
    doctor,
    doctor_headers,
    patient,
    db_session,
    upload_root,
    mock_document_task,
):
    await create_appointment(
        db_session,
        patient,
        doctor,
        AppointmentStatus.CONFIRMED,
    )

    response = await client.post(
        UPLOAD_URL,
        headers=doctor_headers,
        data={"patient_id": str(patient.id)},
        files={
            "file": (
                "patient-report.txt",
                b"Synthetic patient medical report",
                "text/plain",
            )
        },
    )

    assert response.status_code == 202
    assert response.json()["patient_id"] == str(patient.id)
    assert response.json()["uploaded_by_user_id"] == str(doctor.id)


@pytest.mark.asyncio
async def test_doctor_can_upload_for_completed_patient(
    client,
    doctor,
    doctor_headers,
    patient,
    db_session,
    upload_root,
    mock_document_task,
):
    await create_appointment(
        db_session,
        patient,
        doctor,
        AppointmentStatus.COMPLETED,
    )

    response = await client.post(
        UPLOAD_URL,
        headers=doctor_headers,
        data={"patient_id": str(patient.id)},
        files={
            "file": (
                "completed-report.txt",
                b"Synthetic completed patient report",
                "text/plain",
            )
        },
    )

    assert response.status_code == 202
    assert response.json()["patient_id"] == str(patient.id)


@pytest.mark.asyncio
async def test_doctor_upload_requires_patient_id(
    client,
    doctor_headers,
    upload_root,
):
    response = await client.post(
        UPLOAD_URL,
        headers=doctor_headers,
        files={
            "file": (
                "report.txt",
                b"Synthetic report",
                "text/plain",
            )
        },
    )

    assert response.status_code == 400


@pytest.mark.asyncio
async def test_doctor_cannot_upload_for_pending_appointment(
    client,
    doctor,
    doctor_headers,
    patient,
    db_session,
    upload_root,
):
    await create_appointment(
        db_session,
        patient,
        doctor,
        AppointmentStatus.PENDING,
    )

    response = await client.post(
        UPLOAD_URL,
        headers=doctor_headers,
        data={"patient_id": str(patient.id)},
        files={
            "file": (
                "report.txt",
                b"Synthetic report",
                "text/plain",
            )
        },
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_doctor_cannot_upload_for_unassigned_patient(
    client,
    doctor_headers,
    patient,
    upload_root,
):
    response = await client.post(
        UPLOAD_URL,
        headers=doctor_headers,
        data={"patient_id": str(patient.id)},
        files={
            "file": (
                "report.txt",
                b"Synthetic report",
                "text/plain",
            )
        },
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_patient_cannot_upload_for_another_patient(
    client,
    patient,
    patient_headers,
    db_session,
    upload_root,
):
    another_patient = User(
        email=f"another_{uuid4().hex[:10]}@example.test",
        hashed_password="not-used",
        full_name="Another Test Patient",
        role=Role.PATIENT,
        organization_id=patient.organization_id,
        is_active=True,
        is_verified=True,
    )

    db_session.add(another_patient)
    await db_session.flush()

    response = await client.post(
        UPLOAD_URL,
        headers=patient_headers,
        data={"patient_id": str(another_patient.id)},
        files={
            "file": (
                "report.txt",
                b"Synthetic report",
                "text/plain",
            )
        },
    )

    assert response.status_code == 403



@pytest.mark.asyncio
async def test_hospital_admin_cannot_upload_patient_document(
    client,
    hospital_admin_headers,
    patient,
    upload_root,
):
    response = await client.post(
        UPLOAD_URL,
        headers=hospital_admin_headers,
        data={"patient_id": str(patient.id)},
        files={
            "file": (
                "report.txt",
                b"Synthetic report",
                "text/plain",
            )
        },
    )

    assert response.status_code == 403

@pytest.mark.asyncio
async def test_doctor_cannot_upload_for_patient_in_another_organization(
    client,
    doctor_headers,
    db_session,
    upload_root,
):
    other_org = Organization(
        name="Another Test Hospital",
        slug=f"other-hospital-{uuid4().hex[:10]}",
        description="Synthetic second organization",
    )

    db_session.add(other_org)
    await db_session.flush()

    other_patient = User(
        email=f"other_patient_{uuid4().hex[:10]}@example.test",
        hashed_password="not-used",
        full_name="Other Organization Patient",
        role=Role.PATIENT,
        organization_id=other_org.id,
        is_active=True,
        is_verified=True,
    )

    db_session.add(other_patient)
    await db_session.flush()

    response = await client.post(
        UPLOAD_URL,
        headers=doctor_headers,
        data={"patient_id": str(other_patient.id)},
        files={
            "file": (
                "report.txt",
                b"Synthetic report",
                "text/plain",
            )
        },
    )

    assert response.status_code == 404




@pytest.mark.asyncio
async def test_doctor_can_list_patient_uploaded_documents(
    client,
    doctor,
    doctor_headers,
    patient,
    db_session,
):
    await create_appointment(
        db_session,
        patient,
        doctor,
        AppointmentStatus.CONFIRMED,
    )

    document = await create_document(
        db_session,
        patient,
        patient_id=patient.id,
        filename="patient-report.txt",
    )

    response = await client.get(
        DOCUMENTS_URL,
        headers=doctor_headers,
    )

    assert response.status_code == 200
    assert any(
        item["id"] == str(document.id)
        for item in response.json()
    )


@pytest.mark.asyncio
async def test_doctor_can_view_patient_uploaded_document(
    client,
    doctor,
    doctor_headers,
    patient,
    db_session,
):
    await create_appointment(
        db_session,
        patient,
        doctor,
        AppointmentStatus.CONFIRMED,
    )

    document = await create_document(
        db_session,
        patient,
        patient_id=patient.id,
    )

    response = await client.get(
        f"{DOCUMENTS_URL}/{document.id}",
        headers=doctor_headers,
    )

    assert response.status_code == 200
    assert response.json()["id"] == str(document.id)
    assert response.json()["uploaded_by_user_id"] == str(patient.id)


@pytest.mark.asyncio
async def test_doctor_can_view_patient_uploaded_document_status(
    client,
    doctor,
    doctor_headers,
    patient,
    db_session,
):
    await create_appointment(
        db_session,
        patient,
        doctor,
        AppointmentStatus.COMPLETED,
    )

    document = await create_document(
        db_session,
        patient,
        status=DocumentStatus.COMPLETED,
        patient_id=patient.id,
    )

    response = await client.get(
        f"{DOCUMENTS_URL}/{document.id}/status",
        headers=doctor_headers,
    )

    assert response.status_code == 200
    assert response.json()["status"] == "completed"


@pytest.mark.asyncio
async def test_doctor_cannot_view_patient_document_without_eligible_appointment(
    client,
    doctor_headers,
    patient,
    db_session,
):
    document = await create_document(
        db_session,
        patient,
        patient_id=patient.id,
    )

    response = await client.get(
        f"{DOCUMENTS_URL}/{document.id}",
        headers=doctor_headers,
    )

    assert response.status_code == 404



