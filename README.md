# Healthcare AI Assistant

**An AI-powered, multi-agent healthcare assistance platform designed to connect patients, doctors, and hospitals through intelligent, secure, and context-aware healthcare services.**

## Overview

Healthcare AI Assistant is a cloud-ready AI healthcare platform designed to improve healthcare accessibility, support clinical workflows, and simplify hospital operations using Generative AI, Retrieval-Augmented Generation (RAG), and multi-agent architecture.

The platform aims to provide different AI-powered experiences for patients, doctors, and healthcare organizations through specialized AI agents that collaborate to deliver relevant information and assistance.

The solution is being developed with a modular architecture, using Python, FastAPI, React, PostgreSQL with pgvector, LangGraph, and AWS Bedrock.

## Vision

To build an intelligent healthcare assistant that helps patients access healthcare information, supports doctors with clinical information retrieval, and assists hospitals in streamlining healthcare workflows.

## Key Objectives

- Provide AI-powered healthcare assistance to patients.
- Help doctors retrieve relevant medical knowledge and patient information.
- Support hospitals with intelligent administrative and operational workflows.
- Enable secure document processing and healthcare knowledge retrieval.
- Build specialized AI agents that collaborate through a central orchestration layer.
- Design for future interoperability with healthcare standards such as HL7 FHIR R4 and India's Ayushman Bharat Digital Mission (ABDM).

## Target Users

### 1. Patients
- Healthcare information assistance.
- General health education and guidance.
- Assistance in understanding medical documents.
- Support with appointment-related workflows.
- Preparation of questions for healthcare consultations.

### 2. Doctors
- Medical document and knowledge retrieval.
- Clinical literature search and summarization.
- Patient information summarization.
- Clinical workflow assistance.
- Decision-support information for review by qualified clinicians.

### 3. Hospitals and Healthcare Organizations
- Healthcare document management.
- Administrative workflow assistance.
- Knowledge-base management.
- Operational information retrieval.
- Integration with healthcare information systems.

## Proposed AI Agent Architecture

The platform follows a multi-agent architecture orchestrated using LangGraph.

| Agent | Responsibility |
|---|---|
| Patient Assistant Agent | Patient-facing healthcare information and assistance |
| Doctor Assistant Agent | Medical knowledge retrieval and clinical workflow support |
| Hospital Assistant Agent | Hospital operations and administrative assistance |
| Document Intelligence Agent | Healthcare document processing and information extraction |
| Knowledge Retrieval Agent | Context-aware retrieval using RAG and vector search |
| Orchestrator Agent | Coordinates agent execution and manages workflows |

Agents will be introduced incrementally as the platform develops.

## Technology Stack

### Frontend
- React
- TypeScript
- Vite

### Backend
- Python 3.12
- FastAPI
- Pydantic
- SQLAlchemy 2.x
- Alembic

### AI and Generative AI
- AWS Bedrock
- Amazon Titan Text Embeddings V2
- LangGraph
- Retrieval-Augmented Generation (RAG)
- Multi-agent orchestration

### Database and Vector Search
- PostgreSQL
- pgvector
- AsyncPG

### Cloud and Infrastructure
- Amazon Web Services (AWS)
- Docker
- Docker Compose
- AWS ECS Fargate (planned)
- Amazon RDS (planned)
- Amazon S3 (planned)
- AWS Secrets Manager (planned)
- Amazon CloudWatch (planned)

## High-Level Architecture

```text
                 Users
                   |
       +-----------+-----------+
       |           |           |
    Patients     Doctors    Hospitals
       |           |           |
       +-----------+-----------+
                   |
             React Frontend
                   |
              FastAPI API
                   |
          LangGraph Orchestrator
                   |
       +-----------+-----------+
       |           |           |
    Patient      Doctor     Hospital
     Agent       Agent       Agent
       |           |           |
       +-----------+-----------+
                   |
          Knowledge Retrieval
                   |
          RAG / Vector Search
                   |
          PostgreSQL + pgvector
                   |
             AWS Bedrock
```

## Security, Privacy, and Responsible AI

Healthcare information requires strong privacy and security controls. Security and responsible AI are core design principles of this project.

Planned capabilities include:

- Role-based access control for patients, doctors, and hospital users.
- Authentication and authorization.
- Secure handling of healthcare information.
- Audit logging for sensitive operations.
- Consent-aware access to patient information.
- Secure cloud credential and secret management.
- Human clinical review for clinical decisions.
- Data minimization and privacy-aware processing.

**Important:** This platform is intended to support healthcare information access and clinical workflows. It is not intended to independently diagnose conditions, prescribe medication, or replace qualified healthcare professionals


# Backend Test Coverage & Regression Checklist

## 1. Current Test Baseline

**Baseline date:** December 20, 2026

| Metric | Result |
|---|---:|
| Total tests collected | 126 |
| Passed | 126 |
| Failed | 0 |
| Warnings | 105 |
| Execution time | 5.67 seconds |
| Overall result | PASS |

The backend regression suite must be executed after every significant code change.

### Run the complete test suite

From the project root:

```powershell
docker compose exec backend pytest -v
```

Run with a concise summary:

```powershell
docker compose exec backend pytest -q
```

Run a specific test file:

```powershell
docker compose exec backend pytest tests/test_chat.py -v
```

Run an individual test:

```powershell
docker compose exec backend pytest tests/test_chat.py::test_chat_streaming -v
```

---

## 2. Test Case Inventory

### 2.1 Appointment Management — `tests/test_appointments.py`

**Coverage: 16 tests**

- [ ] `test_patient_cannot_view_another_patients_appointment`
- [ ] `test_unassigned_doctor_cannot_view_appointment`
- [ ] `test_hospital_admin_cannot_access_another_organization`
- [ ] `test_hospital_admin_cannot_assign_doctor_from_another_org`
- [ ] `test_patient_cannot_confirm_appointment`
- [ ] `test_patient_cannot_edit_confirmed_appointment`
- [ ] `test_patient_creates_appointment`
- [ ] `test_non_patient_cannot_create_appointment`
- [ ] `test_patient_can_list_own_appointments`
- [ ] `test_patient_can_update_pending_appointment`
- [ ] `test_patient_can_cancel_pending_appointment`
- [ ] `test_appointment_cannot_be_confirmed_without_doctor`
- [ ] `test_hospital_admin_can_assign_doctor`
- [ ] `test_assigned_doctor_can_confirm_appointment`
- [ ] `test_patient_can_create_appointment_with_doctor`
- [ ] `test_patient_cannot_select_doctor_from_another_org`

### 2.2 Authentication — `tests/test_auth.py`

**Coverage: 3 tests**

- [ ] `test_register_user`
- [ ] `test_login_user`
- [ ] `test_invalid_login`

### 2.3 Chat API and Authorization — `tests/test_chat.py`

**Coverage: 12 tests**

- [ ] `test_chat_non_streaming`
- [ ] `test_chat_streaming`
- [ ] `test_anonymous_chat`
- [ ] `test_doctor_can_access_patient_with_eligible_appointment[confirmed]`
- [ ] `test_doctor_can_access_patient_with_eligible_appointment[completed]`
- [ ] `test_doctor_cannot_access_patient_without_eligible_appointment[pending]`
- [ ] `test_doctor_cannot_access_patient_without_eligible_appointment[cancelled]`
- [ ] `test_doctor_cannot_access_patient_assigned_to_another_doctor`
- [ ] `test_doctor_cannot_access_patient_from_another_organization`
- [ ] `test_doctor_assistant_requires_patient_id`
- [ ] `test_patient_cannot_use_doctor_assistant`

### 2.4 Clinical Notes — `tests/test_clinical_notes.py`

**Coverage: 13 tests**

- [ ] `test_doctor_can_create_clinical_note`
- [ ] `test_patient_cannot_create_clinical_note`
- [ ] `test_hospital_admin_cannot_create_clinical_note`
- [ ] `test_doctor_cannot_create_note_for_unassigned_patient`
- [ ] `test_doctor_cannot_create_note_with_empty_content`
- [ ] `test_doctor_cannot_create_note_with_invalid_type`
- [ ] `test_doctor_can_list_clinical_notes`
- [ ] `test_doctor_can_filter_notes_by_patient`
- [ ] `test_doctor_cannot_filter_notes_for_unassigned_patient`
- [ ] `test_doctor_can_paginate_clinical_notes`
- [ ] `test_patient_cannot_list_clinical_notes`
- [ ] `test_doctor_without_organization_cannot_access_notes`
- [ ] `test_doctor_only_sees_own_clinical_notes`

### 2.5 Doctor Agent — `tests/test_doctor_agent.py`

**Coverage: 2 tests**

- [ ] `test_doctor_agent_preserves_authorized_patient_context`
- [ ] `test_doctor_agent_rejects_missing_patient_context`

### 2.6 Doctor Directory — `tests/test_doctors.py`

**Coverage: 7 tests**

- [ ] `test_patient_can_list_organization_doctors`
- [ ] `test_inactive_doctors_are_excluded`
- [ ] `test_doctors_from_other_organizations_are_excluded`
- [ ] `test_doctor_cannot_list_doctors`
- [ ] `test_hospital_admin_cannot_list_doctors`
- [ ] `test_system_admin_cannot_list_doctors`
- [ ] `test_patient_without_organization_gets_empty_list`

### 2.7 Document Processing — `tests/test_document_processor.py`

**Coverage: 10 tests**

- [ ] `test_extract_text_from_txt`
- [ ] `test_extract_text_rejects_unsupported_type`
- [ ] `test_extract_text_from_docx`
- [ ] `test_extract_text_from_pdf`
- [ ] `test_chunk_text_returns_empty_for_empty_input`
- [ ] `test_chunk_text_skips_short_content`
- [ ] `test_chunk_text_creates_single_chunk`
- [ ] `test_chunk_text_creates_overlapping_chunks`
- [ ] `test_chunk_text_preserves_metadata`
- [ ] `test_chunk_text_records_word_positions`

### 2.8 Document Processing Integration — `tests/test_document_processor_integration.py`

**Coverage: 6 tests**

- [ ] `test_process_document_success`
- [ ] `test_process_document_marks_failed_on_extraction_error`
- [ ] `test_process_document_raises_when_document_not_found`
- [ ] `test_process_document_marks_failed_on_embedding_error`
- [ ] `test_process_document_marks_failed_on_vector_store_error`
- [ ] `test_process_document_rolls_back_partial_chunk_inserts`

### 2.9 Document Upload and Access Control — `tests/test_documents.py`

**Coverage: 18 tests**

- [ ] `test_upload_txt_document`
- [ ] `test_upload_supported_file_types[report.pdf-application/pdf]`
- [ ] `test_upload_supported_file_types[report.docx-application/vnd.openxmlformats-officedocument.wordprocessingml.document]`
- [ ] `test_upload_supported_file_types[report.txt-text/plain]`
- [ ] `test_upload_supported_file_types[report.csv-text/csv]`
- [ ] `test_upload_rejects_unsupported_extension`
- [ ] `test_upload_rejects_mismatched_content_type`
- [ ] `test_upload_rejects_empty_file`
- [ ] `test_upload_sanitizes_path_traversal_filename`
- [ ] `test_upload_requires_authentication`
- [ ] `test_upload_returns_503_when_task_cannot_be_queued`
- [ ] `test_patient_can_list_own_documents`
- [ ] `test_document_list_filters_by_status`
- [ ] `test_document_list_supports_pagination`
- [ ] `test_user_cannot_view_another_users_document`
- [ ] `test_user_gets_404_for_nonexistent_document`
- [ ] `test_document_status_progress`
- [ ] `test_user_can_delete_own_document`
- [ ] `test_user_cannot_delete_another_users_document`
- [ ] `test_doctor_can_upload_for_confirmed_patient`
- [ ] `test_doctor_can_upload_for_completed_patient`
- [ ] `test_doctor_upload_requires_patient_id`
- [ ] `test_doctor_cannot_upload_for_pending_appointment`
- [ ] `test_doctor_cannot_upload_for_unassigned_patient`
- [ ] `test_patient_cannot_upload_for_another_patient`
- [ ] `test_hospital_admin_cannot_upload_patient_document`
- [ ] `test_doctor_cannot_upload_for_patient_in_another_organization`

### 2.10 Test Database Fixtures — `tests/test_fixture_smoke.py`

**Coverage: 1 test**

- [ ] `test_test_database_fixtures`

### 2.11 Patient Management — `tests/test_patients.py`

**Coverage: 9 tests**

- [ ] `test_doctor_can_list_assigned_patients`
- [ ] `test_doctor_cannot_list_unassigned_patients`
- [ ] `test_patient_cannot_list_patients`
- [ ] `test_hospital_admin_cannot_list_patients`
- [ ] `test_doctor_without_organization_cannot_list_patients`
- [ ] `test_doctor_can_get_assigned_patient`
- [ ] `test_doctor_cannot_get_unassigned_patient`
- [ ] `test_doctor_cannot_get_patient_from_another_organization`
- [ ] `test_doctor_cannot_get_nonexistent_patient`

### 2.12 RAG Tool — `tests/test_rag_tool.py`

**Coverage: 3 tests**

- [ ] `test_tool_node_injects_trusted_patient_context`
- [ ] `test_tool_node_rejects_missing_patient_context`
- [ ] `test_llm_cannot_supply_patient_identifiers`

### 2.13 Vector Store — `tests/test_vector_store.py`

**Coverage: 13 tests**

- [ ] `test_add_chunks_rejects_embedding_count_mismatch`
- [ ] `test_add_chunks_returns_zero_for_empty_chunks`
- [ ] `test_add_chunks_propagates_embedding_failure`
- [ ] `test_add_chunks_successfully_inserts_chunks`
- [ ] `test_add_chunks_does_not_insert_on_embedding_mismatch`
- [ ] `test_similarity_search_returns_results`
- [ ] `test_similarity_search_returns_empty_list`
- [ ] `test_similarity_search_applies_filters`
- [ ] `test_delete_document_chunks`
- [ ] `test_delete_document_chunks_returns_zero`
- [ ] `test_get_document_chunk_count`
- [ ] `test_update_document_progress`
- [ ] `test_similarity_search_requires_patient_id`

### 2.14 Vector Store and PostgreSQL Integration — `tests/test_vector_store_integration.py`

**Coverage: 4 tests**

- [ ] `test_real_postgres_chunk_insertion_and_similarity_search`
- [ ] `test_similarity_search_excludes_other_org_and_incomplete_documents`
- [ ] `test_similarity_search_prevents_cross_patient_access`
- [ ] `test_real_rag_tool_retrieves_only_authorized_patient_documents`

---

## 3. Critical Security Rules

The following rules must remain enforced as the application evolves.

### Patient data isolation

- [ ] A patient can access only their own records.
- [ ] A doctor can access only patients assigned to that doctor.
- [ ] A doctor must have a CONFIRMED or COMPLETED appointment to access patient records.
- [ ] PENDING and CANCELLED appointments must not grant access.
- [ ] Cross-organization access must be rejected.
- [ ] RAG retrieval must always include an authorized patient_id.
- [ ] Missing patient context must fail closed.
- [ ] The LLM must never choose or override patient_id.
- [ ] Retrieved documents must belong to the authorized patient.
- [ ] Citations must reference the documents actually retrieved.

### Document access

- [ ] Patients can upload documents only for themselves.
- [ ] Doctors can upload documents only for eligible assigned patients.
- [ ] Unauthorized users cannot access, download, or delete another user's documents.
- [ ] Unsupported file formats and invalid uploads must be rejected.

### Appointment access

- [ ] Patients cannot confirm appointments.
- [ ] Only authorized doctors can confirm eligible appointments.
- [ ] Hospital administrators must remain within their organization.
- [ ] Doctors cannot access appointments assigned to another doctor.

---

## 4. Rules for Adding New Test Cases

Whenever a new feature or API endpoint is introduced:

1. Add positive test cases for expected successful behavior.
2. Add negative test cases for invalid input.
3. Add authorization tests for each applicable role.
4. Add cross-patient and cross-organization isolation tests where relevant.
5. Add database integration tests for functionality that depends on PostgreSQL or pgvector.
6. Add regression tests for previously fixed bugs.
7. Update this README test inventory.
8. Run the complete backend regression suite before merging changes.

### Test naming convention

Use descriptive names:

```python
def test_doctor_can_access_confirmed_patient():
    ...

def test_doctor_cannot_access_unassigned_patient():
    ...

def test_rag_retrieval_excludes_other_patient_documents():
    ...
```

---

## 5. Future Test Coverage Areas

These are planned coverage areas, not claims that tests already exist.

- [ ] Full API → Doctor Agent → ToolNode → RAG → PostgreSQL → Citation integration.
- [ ] Doctor access to patient-uploaded reports.
- [ ] Patient and doctor frontend-to-backend workflows.
- [ ] Document download authorization.
- [ ] Document deletion authorization for doctors and patients.
- [ ] Conversation ownership and isolation.
- [ ] Streaming error handling and partial-response behavior.
- [ ] LLM provider failure and retry handling.
- [ ] Background document-processing reliability.
- [ ] Embedding provider failure and recovery.
- [ ] Audit logging for patient record access.
- [ ] API rate limiting and abuse protection.
- [ ] Production database migration testing.
- [ ] End-to-end authentication and session expiry.
- [ ] Performance and concurrent request testing.

---

## 6. Regression Release Checklist

Before considering a backend release ready:

- [ ] All existing tests pass.
- [ ] All newly added tests pass.
- [ ] No unexpected test skips.
- [ ] Database migrations execute successfully.
- [ ] Patient data isolation is verified.
- [ ] Doctor authorization is verified.
- [ ] RAG retrieval is patient-scoped.
- [ ] No secrets or API keys are committed.
- [ ] Docker containers start successfully.
- [ ] Frontend can communicate with backend APIs.
- [ ] Critical application workflows are manually verified.

**Important:** The 126 tests represent the December 20, 2026 baseline. Update the test inventory and baseline count whenever tests are added, removed, or renamed. The README checklist is documentation; the actual pytest suite remains the source of truth.



### Additional Document Access & Authorization Tests

1. **`test_doctor_can_list_patient_uploaded_documents`**
   - Verifies that an authorized doctor can list medical documents uploaded by an assigned patient.
   - Ensures patient-associated documents are accessible even when the doctor is not the original uploader.

2. **`test_doctor_can_view_patient_uploaded_document`**
   - Verifies that an authorized doctor can retrieve an individual medical document uploaded by their assigned patient.
   - Confirms that the original uploader's identity is preserved.

3. **`test_doctor_can_view_patient_uploaded_document_status`**
   - Verifies that an authorized doctor can access the processing status of a patient-uploaded medical document.
   - Confirms that document status and processing progress are returned correctly.

4. **`test_doctor_cannot_view_patient_document_without_eligible_appointment`**
   - Verifies that a doctor cannot access a patient's medical document without a confirmed or completed appointment.
   - Ensures unauthorized document access is rejected with HTTP 404.

