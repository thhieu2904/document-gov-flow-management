from decimal import Decimal
from unittest.mock import patch
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.security import hash_password
from app.evaluation_utils import (
    CRITERIA_GROUPS,
    PROGRESS_LEVELS,
    QUALITY_LEVELS,
    clean_note,
    get_criteria_group_info,
    get_progress_label,
    get_progress_score,
    get_quality_label,
    get_quality_score,
)
from app.main import app
from app.models import (
    AssignmentEvaluation,
    AssignmentReview,
    Department,
    Document,
    DocumentAssignment,
    Notification,
    User,
    now_utc,
)
from app.schemas import (
    AssignmentApproveRequest,
    AssignmentEvaluationPayload,
    AssignmentReturnRequest,
)


def create_user(db, email: str, role: str, full_name: str = "Test User", department_id: str | None = None) -> User:
    user = User(
        email=email.lower(),
        role=role,
        full_name=full_name,
        password_hash=hash_password("password123"),
        is_active=True,
        must_change_password=False,
        department_id=department_id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def get_token(client: TestClient, email: str) -> str:
    captcha_resp = client.get("/api/auth/captcha")
    assert captcha_resp.status_code == 200
    captcha_data = captcha_resp.json()

    response = client.post(
        "/api/auth/login",
        json={
            "email": email,
            "password": "password123",
            "captcha_token": captcha_data["captcha_token"],
            "captcha_answer": captcha_data["captcha_code"],
        },
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def test_catalog_and_validation():
    # 1. Criteria groups
    assert len(CRITERIA_GROUPS) == 4
    for i in range(1, 5):
        info = get_criteria_group_info(i)
        assert info["label"].startswith(f"Nhóm {i}")
        assert len(info["description"]) > 0

    with pytest.raises(HTTPException) as exc:
        get_criteria_group_info(0)
    assert exc.value.status_code == 400

    with pytest.raises(HTTPException) as exc:
        get_criteria_group_info(5)
    assert exc.value.status_code == 400

    # 2. Quality levels
    assert get_quality_score("excellent") == Decimal("1.00")
    assert get_quality_score("good") == Decimal("0.90")
    assert get_quality_score("completed") == Decimal("0.80")
    assert get_quality_score("not_met_1") == Decimal("0.75")
    assert get_quality_score("not_met_2") == Decimal("0.50")
    assert get_quality_score("not_met_3") == Decimal("0.25")
    assert get_quality_score("not_met_4_or_incomplete") == Decimal("0.00")
    assert get_quality_label("good") == "Tốt"

    with pytest.raises(HTTPException):
        get_quality_score("invalid_quality")

    # 3. Progress levels
    assert get_progress_score("excellent") == Decimal("1.00")
    assert get_progress_score("good") == Decimal("0.90")
    assert get_progress_score("late_1") == Decimal("0.75")
    assert get_progress_score("late_2") == Decimal("0.50")
    assert get_progress_score("late_3") == Decimal("0.25")
    assert get_progress_score("late_4_or_incomplete") == Decimal("0.00")
    assert get_progress_label("late_1") == "Chậm lần 1"

    # Progress should NOT accept 'completed' or 0.80
    assert "completed" not in PROGRESS_LEVELS
    with pytest.raises(HTTPException):
        get_progress_score("completed")

    # 4. Note validation
    assert clean_note("  Nội dung hợp lệ  ") == "Nội dung hợp lệ"
    with pytest.raises(HTTPException):
        clean_note("")
    with pytest.raises(HTTPException):
        clean_note("   ")
    with pytest.raises(HTTPException):
        clean_note("a" * 4001)

    # 4000 characters with surrounding whitespace is accepted and trimmed
    note_4000 = "a" * 4000
    note_4000_with_spaces = f"   {note_4000}   "
    assert clean_note(note_4000_with_spaces) == note_4000

    payload = AssignmentEvaluationPayload(
        criteria_group=1,
        quality_level="good",
        progress_level="good",
        note=note_4000_with_spaces,
    )
    assert payload.note == note_4000

    return_req = AssignmentReturnRequest(note=note_4000_with_spaces)
    assert return_req.note == note_4000

    with pytest.raises(ValidationError, match="Cần nhập lý do trả về"):
        AssignmentReturnRequest(note="   ")


def test_approve_atomic_success(db):
    dept = Department(name="Phòng Kế hoạch")
    db.add(dept)
    db.commit()

    manager = create_user(db, "mgr@example.com", "manager", full_name="Trưởng phòng", department_id=dept.id)
    staff = create_user(db, "staff@example.com", "staff", full_name="Chuyên viên A", department_id=dept.id)

    doc = Document(title="Văn bản thẩm định", department_id=dept.id, created_by=manager.id, status="in_progress")
    db.add(doc)
    db.commit()

    assignment = DocumentAssignment(
        document_id=doc.id,
        assigned_by=manager.id,
        assignee_id=staff.id,
        status="submitted",
        instruction="Soạn thảo dự thảo",
        result_note="Đã hoàn thành",
        submitted_at=now_utc(),
    )
    db.add(assignment)
    db.commit()

    with TestClient(app) as client:
        token = get_token(client, manager.email)
        headers = {"Authorization": f"Bearer {token}"}

        approve_payload = {
            "criteria_group": 3,
            "quality_level": "good",
            "progress_level": "late_1",
            "note": "Hoàn thành tốt nhưng nộp hơi muộn.",
        }

        resp = client.post(f"/api/assignments/{assignment.id}/approve", json=approve_payload, headers=headers)
        assert resp.status_code == 200

        # Verify assignment updated
        db.expire_all()
        refreshed_assignment = db.get(DocumentAssignment, assignment.id)
        assert refreshed_assignment.status == "approved"
        assert refreshed_assignment.completed_at is not None

        # Verify exactly 1 review created
        reviews = db.scalars(select(AssignmentReview).where(AssignmentReview.assignment_id == assignment.id)).all()
        assert len(reviews) == 1
        assert reviews[0].action == "approved"
        assert reviews[0].note == "Hoàn thành tốt nhưng nộp hơi muộn."
        assert reviews[0].reviewer_id == manager.id

        # Verify exactly 1 evaluation created
        evaluation = db.scalar(select(AssignmentEvaluation).where(AssignmentEvaluation.assignment_id == assignment.id))
        assert evaluation is not None
        assert evaluation.criteria_group == 3
        assert evaluation.quality_level == "good"
        assert evaluation.quality_score == Decimal("0.90")
        assert evaluation.progress_level == "late_1"
        assert evaluation.progress_score == Decimal("0.75")
        assert evaluation.note == "Hoàn thành tốt nhưng nộp hơi muộn."
        assert evaluation.evaluated_by == manager.id
        assert evaluation.updated_by == manager.id
        assert evaluation.assignee_id_snapshot == staff.id
        assert evaluation.assignee_name_snapshot == "Chuyên viên A"
        assert evaluation.department_id_snapshot == dept.id
        assert evaluation.department_name_snapshot == "Phòng Kế hoạch"

        # Verify document status updated to completed
        refreshed_doc = db.get(Document, doc.id)
        assert refreshed_doc.status == "completed"


def test_approve_permissions_and_validation_errors(db):
    dept1 = Department(name="Phòng 1")
    dept2 = Department(name="Phòng 2")
    db.add_all([dept1, dept2])
    db.commit()

    superadmin = create_user(db, "sa@example.com", "superadmin", full_name="Super Admin")
    mgr1 = create_user(db, "mgr1@example.com", "manager", full_name="Manager 1", department_id=dept1.id)
    mgr2 = create_user(db, "mgr2@example.com", "manager", full_name="Manager 2", department_id=dept2.id)
    staff = create_user(db, "staff1@example.com", "staff", full_name="Staff 1", department_id=dept1.id)

    doc = Document(title="Văn bản phòng 1", department_id=dept1.id, created_by=mgr1.id)
    db.add(doc)
    db.commit()

    assignment = DocumentAssignment(
        document_id=doc.id,
        assigned_by=mgr1.id,
        assignee_id=staff.id,
        status="submitted",
    )
    db.add(assignment)
    db.commit()

    with TestClient(app) as client:
        valid_payload = {
            "criteria_group": 2,
            "quality_level": "excellent",
            "progress_level": "excellent",
            "note": "Rất tốt",
        }

        # 1. Staff cannot approve -> 403
        staff_token = get_token(client, staff.email)
        resp = client.post(f"/api/assignments/{assignment.id}/approve", json=valid_payload, headers={"Authorization": f"Bearer {staff_token}"})
        assert resp.status_code == 403

        # 2. Manager from another department cannot approve -> 403
        mgr2_token = get_token(client, mgr2.email)
        resp = client.post(f"/api/assignments/{assignment.id}/approve", json=valid_payload, headers={"Authorization": f"Bearer {mgr2_token}"})
        assert resp.status_code == 403

        # 3. Payload with client-provided score or extra field -> 422
        mgr1_token = get_token(client, mgr1.email)
        invalid_extra_payload = {**valid_payload, "quality_score": 0.99}
        resp = client.post(f"/api/assignments/{assignment.id}/approve", json=invalid_extra_payload, headers={"Authorization": f"Bearer {mgr1_token}"})
        assert resp.status_code == 422

        # Invalid catalog values must not mutate workflow state.
        invalid_level_payload = {**valid_payload, "quality_level": "invalid"}
        resp = client.post(f"/api/assignments/{assignment.id}/approve", json=invalid_level_payload, headers={"Authorization": f"Bearer {mgr1_token}"})
        assert resp.status_code == 422

        db.expire_all()
        unchanged_assignment = db.get(DocumentAssignment, assignment.id)
        assert unchanged_assignment.status == "submitted"
        assert unchanged_assignment.completed_at is None
        assert db.scalar(select(AssignmentReview).where(AssignmentReview.assignment_id == assignment.id)) is None
        assert db.scalar(select(AssignmentEvaluation).where(AssignmentEvaluation.assignment_id == assignment.id)) is None

        # 4. Superadmin can approve any department
        sa_token = get_token(client, superadmin.email)
        resp = client.post(f"/api/assignments/{assignment.id}/approve", json=valid_payload, headers={"Authorization": f"Bearer {sa_token}"})
        assert resp.status_code == 200

        # 5. Cannot re-approve an already approved assignment -> 400
        resp = client.post(f"/api/assignments/{assignment.id}/approve", json=valid_payload, headers={"Authorization": f"Bearer {sa_token}"})
        assert resp.status_code == 400


def test_return_does_not_create_evaluation(db):
    dept = Department(name="Phòng Tổ chức")
    db.add(dept)
    db.commit()

    manager = create_user(db, "mgr_org@example.com", "manager", department_id=dept.id)
    staff = create_user(db, "staff_org@example.com", "staff", department_id=dept.id)

    doc = Document(title="Văn bản tổ chức", department_id=dept.id, created_by=manager.id)
    db.add(doc)
    db.commit()

    assignment = DocumentAssignment(
        document_id=doc.id,
        assigned_by=manager.id,
        assignee_id=staff.id,
        status="submitted",
    )
    db.add(assignment)
    db.commit()

    with TestClient(app) as client:
        token = get_token(client, manager.email)
        headers = {"Authorization": f"Bearer {token}"}

        # Empty note rejected
        resp = client.post(f"/api/assignments/{assignment.id}/return", json={"note": "   "}, headers=headers)
        assert resp.status_code == 422
        assert "Cần nhập lý do trả về" in str(resp.json()["detail"])

        # Valid return
        resp = client.post(f"/api/assignments/{assignment.id}/return", json={"note": "Thiếu số liệu năm 2025"}, headers=headers)
        assert resp.status_code == 200

        db.expire_all()
        refreshed = db.get(DocumentAssignment, assignment.id)
        assert refreshed.status == "returned"

        # Check review created but no evaluation
        reviews = db.scalars(select(AssignmentReview).where(AssignmentReview.assignment_id == assignment.id)).all()
        assert len(reviews) == 1
        assert reviews[0].action == "returned"
        assert reviews[0].note == "Thiếu số liệu năm 2025"

        evaluation = db.scalar(select(AssignmentEvaluation).where(AssignmentEvaluation.assignment_id == assignment.id))
        assert evaluation is None


def test_legacy_create_and_edit_evaluation(db):
    dept = Department(name="Phòng Nghiệp vụ")
    db.add(dept)
    db.commit()

    manager = create_user(db, "mgr_nv@example.com", "manager", full_name="Quản lý NV", department_id=dept.id)
    staff = create_user(db, "staff_nv@example.com", "staff", full_name="Chuyên viên NV", department_id=dept.id)

    doc = Document(title="Văn bản cũ", department_id=dept.id, created_by=manager.id, status="completed")
    db.add(doc)
    db.commit()

    # Legacy approved assignment without evaluation
    legacy_assignment = DocumentAssignment(
        document_id=doc.id,
        assigned_by=manager.id,
        assignee_id=staff.id,
        status="approved",
        completed_at=now_utc(),
    )
    db.add(legacy_assignment)
    db.commit()

    with TestClient(app) as client:
        mgr_token = get_token(client, manager.email)
        headers = {"Authorization": f"Bearer {mgr_token}"}

        # 1. PUT to create retroactive evaluation on approved assignment
        create_payload = {
            "criteria_group": 1,
            "quality_level": "good",
            "progress_level": "good",
            "note": "Đánh giá bổ sung cho văn bản cũ",
        }
        resp = client.put(f"/api/assignments/{legacy_assignment.id}/evaluation", json=create_payload, headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["criteria_group"] == 1
        assert data["quality_score"] == 0.9
        assert data["progress_score"] == 0.9
        assert data["assignee_name_snapshot"] == "Chuyên viên NV"
        initial_id = data["id"]
        initial_evaluated_at = data["evaluated_at"]

        # 2. PUT to edit existing evaluation
        update_payload = {
            "criteria_group": 2,
            "quality_level": "excellent",
            "progress_level": "good",
            "note": "Chỉnh sửa sau khi rà soát lại",
        }
        resp = client.put(f"/api/assignments/{legacy_assignment.id}/evaluation", json=update_payload, headers=headers)
        assert resp.status_code == 200
        updated_data = resp.json()
        assert updated_data["id"] == initial_id
        assert updated_data["criteria_group"] == 2
        assert updated_data["quality_score"] == 1.0
        assert updated_data["evaluated_at"] == initial_evaluated_at
        assert updated_data["note"] == "Chỉnh sửa sau khi rà soát lại"

        # Workflow status should NOT change
        db.expire_all()
        refreshed_assignment = db.get(DocumentAssignment, legacy_assignment.id)
        assert refreshed_assignment.status == "approved"
        refreshed_doc = db.get(Document, doc.id)
        assert refreshed_doc.status == "completed"

        # 3. Cannot PUT on non-approved assignment
        draft_assignment = DocumentAssignment(document_id=doc.id, assigned_by=manager.id, assignee_id=staff.id, status="pending")
        db.add(draft_assignment)
        db.commit()

        resp = client.put(f"/api/assignments/{draft_assignment.id}/evaluation", json=create_payload, headers=headers)
        assert resp.status_code == 400


def test_visibility_restrictions(db):
    dept = Department(name="Phòng Chung")
    db.add(dept)
    db.commit()

    manager = create_user(db, "mgr_view@example.com", "manager", department_id=dept.id)
    staff_a = create_user(db, "staff_a@example.com", "staff", full_name="Staff A", department_id=dept.id)
    staff_b = create_user(db, "staff_b@example.com", "staff", full_name="Staff B", department_id=dept.id)

    doc = Document(title="Văn bản chung", department_id=dept.id, created_by=manager.id)
    db.add(doc)
    db.commit()

    assign_a = DocumentAssignment(document_id=doc.id, assigned_by=manager.id, assignee_id=staff_a.id, status="approved", completed_at=now_utc())
    assign_b = DocumentAssignment(document_id=doc.id, assigned_by=manager.id, assignee_id=staff_b.id, status="approved", completed_at=now_utc())
    db.add_all([assign_a, assign_b])
    db.commit()

    eval_a = AssignmentEvaluation(
        assignment_id=assign_a.id,
        criteria_group=1,
        quality_level="good",
        quality_score=Decimal("0.90"),
        progress_level="good",
        progress_score=Decimal("0.90"),
        note="Đánh giá A",
        evaluated_by=manager.id,
        updated_by=manager.id,
        evaluated_at=now_utc(),
        updated_at=now_utc(),
        assignee_id_snapshot=staff_a.id,
        assignee_name_snapshot="Staff A",
    )
    eval_b = AssignmentEvaluation(
        assignment_id=assign_b.id,
        criteria_group=2,
        quality_level="excellent",
        quality_score=Decimal("1.00"),
        progress_level="excellent",
        progress_score=Decimal("1.00"),
        note="Đánh giá B",
        evaluated_by=manager.id,
        updated_by=manager.id,
        evaluated_at=now_utc(),
        updated_at=now_utc(),
        assignee_id_snapshot=staff_b.id,
        assignee_name_snapshot="Staff B",
    )
    db.add_all([eval_a, eval_b])
    db.commit()

    with TestClient(app) as client:
        # 1. Manager sees evaluations for both assignments
        mgr_token = get_token(client, manager.email)
        resp = client.get(f"/api/documents/{doc.id}", headers={"Authorization": f"Bearer {mgr_token}"})
        assert resp.status_code == 200
        assignments_mgr = resp.json()["assignments"]
        item_a = next(x for x in assignments_mgr if x["id"] == assign_a.id)
        item_b = next(x for x in assignments_mgr if x["id"] == assign_b.id)
        assert item_a["evaluation"] is not None
        assert item_b["evaluation"] is not None

        # 2. Staff A sees evaluation for assign_a, but evaluation for assign_b is None
        staff_a_token = get_token(client, staff_a.email)
        resp = client.get(f"/api/documents/{doc.id}", headers={"Authorization": f"Bearer {staff_a_token}"})
        assert resp.status_code == 200
        assignments_staff_a = resp.json()["assignments"]
        item_a_for_staff = next(x for x in assignments_staff_a if x["id"] == assign_a.id)
        item_b_for_staff = next(x for x in assignments_staff_a if x["id"] == assign_b.id)
        assert item_a_for_staff["evaluation"] is not None
        assert item_a_for_staff["evaluation"]["note"] == "Đánh giá A"
        assert item_b_for_staff["evaluation"] is None


def test_document_deletion_cascades_evaluation(db):
    dept = Department(name="Phòng Xóa")
    db.add(dept)
    db.commit()

    manager = create_user(db, "mgr_del@example.com", "manager", department_id=dept.id)
    staff = create_user(db, "staff_del@example.com", "staff", department_id=dept.id)

    doc = Document(title="Văn bản xóa", department_id=dept.id, created_by=manager.id)
    db.add(doc)
    db.commit()

    assignment = DocumentAssignment(document_id=doc.id, assigned_by=manager.id, assignee_id=staff.id, status="approved", completed_at=now_utc())
    db.add(assignment)
    db.commit()

    evaluation = AssignmentEvaluation(
        assignment_id=assignment.id,
        criteria_group=1,
        quality_level="good",
        quality_score=Decimal("0.90"),
        progress_level="good",
        progress_score=Decimal("0.90"),
        note="Đánh giá",
        evaluated_by=manager.id,
        updated_by=manager.id,
        evaluated_at=now_utc(),
        updated_at=now_utc(),
        assignee_id_snapshot=staff.id,
        assignee_name_snapshot="Staff Del",
    )
    db.add(evaluation)
    db.commit()

    doc_id = doc.id
    assignment_id = assignment.id
    evaluation_id = evaluation.id

    with TestClient(app) as client:
        mgr_token = get_token(client, manager.email)
        resp = client.delete(f"/api/documents/{doc_id}", headers={"Authorization": f"Bearer {mgr_token}"})
        assert resp.status_code == 204

        # Verify evaluation and assignment are deleted
        db.expire_all()
        assert db.get(Document, doc_id) is None
        assert db.get(DocumentAssignment, assignment_id) is None
        assert db.get(AssignmentEvaluation, evaluation_id) is None


def test_approve_database_error_rollback(db):
    dept = Department(name="Phòng Rollback")
    db.add(dept)
    db.commit()

    manager = create_user(db, "mgr_rb@example.com", "manager", department_id=dept.id)
    staff = create_user(db, "staff_rb@example.com", "staff", department_id=dept.id)

    doc = Document(title="Văn bản rollback", department_id=dept.id, created_by=manager.id, status="in_progress")
    db.add(doc)
    db.commit()

    assignment = DocumentAssignment(
        document_id=doc.id,
        assigned_by=manager.id,
        assignee_id=staff.id,
        status="submitted",
        instruction="Xử lý",
        result_note="Đã nộp",
        submitted_at=now_utc(),
    )
    db.add(assignment)
    db.commit()

    approve_payload = {
        "criteria_group": 1,
        "quality_level": "good",
        "progress_level": "good",
        "note": "Đồng ý",
    }

    # Simulate IntegrityError during db.commit() in approve endpoint
    with patch("app.api.assignments.Session.commit", side_effect=IntegrityError("duplicate", params=None, orig=Exception("Simulated error"))):
        with TestClient(app) as client:
            token = get_token(client, manager.email)
            resp = client.post(f"/api/assignments/{assignment.id}/approve", json=approve_payload, headers={"Authorization": f"Bearer {token}"})
            assert resp.status_code == 409
            assert "đang được xử lý đồng thời" in resp.json()["detail"]

    # Verify rollback: assignment status is still submitted, no evaluation created
    db.expire_all()
    refreshed_assignment = db.get(DocumentAssignment, assignment.id)
    assert refreshed_assignment.status == "submitted"
    assert refreshed_assignment.completed_at is None
    eval_record = db.scalar(select(AssignmentEvaluation).where(AssignmentEvaluation.assignment_id == assignment.id))
    assert eval_record is None
    review_record = db.scalar(select(AssignmentReview).where(AssignmentReview.assignment_id == assignment.id))
    assert review_record is None
    notification_record = db.scalar(select(Notification).where(Notification.assignment_id == assignment.id))
    assert notification_record is None
    refreshed_doc = db.get(Document, doc.id)
    assert refreshed_doc.status == "in_progress"


def test_concurrent_evaluation_creation(db):
    dept = Department(name="Phòng Concurrent")
    db.add(dept)
    db.commit()

    manager = create_user(db, "mgr_cc@example.com", "manager", department_id=dept.id)
    staff = create_user(db, "staff_cc@example.com", "staff", department_id=dept.id)

    doc = Document(title="Văn bản concurrent", department_id=dept.id, created_by=manager.id, status="completed")
    db.add(doc)
    db.commit()

    assignment = DocumentAssignment(
        document_id=doc.id,
        assigned_by=manager.id,
        assignee_id=staff.id,
        status="approved",
        completed_at=now_utc(),
    )
    db.add(assignment)
    db.commit()

    payload = {
        "criteria_group": 1,
        "quality_level": "good",
        "progress_level": "good",
        "note": "Đánh giá",
    }

    # Exercise the API path taken by the request that loses a concurrent insert.
    with patch("app.api.assignments.Session.commit", side_effect=IntegrityError("duplicate", params=None, orig=Exception("Unique violation"))):
        with TestClient(app) as client:
            token = get_token(client, manager.email)
            resp = client.put(f"/api/assignments/{assignment.id}/evaluation", json=payload, headers={"Authorization": f"Bearer {token}"})
            assert resp.status_code == 409
            assert "Đánh giá bị trùng lặp hoặc đang được cập nhật đồng thời" in resp.json()["detail"]

    db.expire_all()
    assert db.scalar(select(AssignmentEvaluation).where(AssignmentEvaluation.assignment_id == assignment.id)) is None

    # Verify the database guard itself keeps the committed winner and rejects
    # a second evaluation for the same assignment.
    winner = AssignmentEvaluation(
        assignment_id=assignment.id,
        criteria_group=1,
        quality_level="good",
        quality_score=Decimal("0.90"),
        progress_level="good",
        progress_score=Decimal("0.90"),
        note="Đánh giá thắng race",
        evaluated_by=manager.id,
        updated_by=manager.id,
        evaluated_at=now_utc(),
        updated_at=now_utc(),
        assignee_id_snapshot=staff.id,
        assignee_name_snapshot=staff.full_name,
        department_id_snapshot=dept.id,
        department_name_snapshot=dept.name,
    )
    db.add(winner)
    db.commit()

    loser = AssignmentEvaluation(
        assignment_id=assignment.id,
        criteria_group=2,
        quality_level="excellent",
        quality_score=Decimal("1.00"),
        progress_level="excellent",
        progress_score=Decimal("1.00"),
        note="Đánh giá thua race",
        evaluated_by=manager.id,
        updated_by=manager.id,
        evaluated_at=now_utc(),
        updated_at=now_utc(),
        assignee_id_snapshot=staff.id,
        assignee_name_snapshot=staff.full_name,
        department_id_snapshot=dept.id,
        department_name_snapshot=dept.name,
    )
    db.add(loser)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()

    evaluations = db.scalars(select(AssignmentEvaluation).where(AssignmentEvaluation.assignment_id == assignment.id)).all()
    assert [item.id for item in evaluations] == [winner.id]


def test_put_evaluation_permissions(db):
    dept1 = Department(name="Phòng 1 Eval")
    dept2 = Department(name="Phòng 2 Eval")
    db.add_all([dept1, dept2])
    db.commit()

    mgr1 = create_user(db, "mgr1_eval@example.com", "manager", department_id=dept1.id)
    mgr2 = create_user(db, "mgr2_eval@example.com", "manager", department_id=dept2.id)
    staff1 = create_user(db, "staff1_eval@example.com", "staff", department_id=dept1.id)

    doc = Document(title="Văn bản phòng 1", department_id=dept1.id, created_by=mgr1.id, status="completed")
    db.add(doc)
    db.commit()

    assignment = DocumentAssignment(
        document_id=doc.id,
        assigned_by=mgr1.id,
        assignee_id=staff1.id,
        status="approved",
        completed_at=now_utc(),
    )
    db.add(assignment)
    db.commit()

    payload = {
        "criteria_group": 1,
        "quality_level": "good",
        "progress_level": "good",
        "note": "Đánh giá bổ sung",
    }

    with TestClient(app) as client:
        # 1. Staff cannot call PUT /evaluation -> 403
        staff_token = get_token(client, staff1.email)
        resp = client.put(f"/api/assignments/{assignment.id}/evaluation", json=payload, headers={"Authorization": f"Bearer {staff_token}"})
        assert resp.status_code == 403
        assert "Bạn không có quyền duyệt việc này" in resp.json()["detail"]

        # 2. Manager from another department cannot call PUT /evaluation -> 403
        mgr2_token = get_token(client, mgr2.email)
        resp = client.put(f"/api/assignments/{assignment.id}/evaluation", json=payload, headers={"Authorization": f"Bearer {mgr2_token}"})
        assert resp.status_code == 403
        assert "Bạn không có quyền duyệt việc này" in resp.json()["detail"]

        # 3. Manager of the department can call PUT /evaluation -> 200
        mgr1_token = get_token(client, mgr1.email)
        resp = client.put(f"/api/assignments/{assignment.id}/evaluation", json=payload, headers={"Authorization": f"Bearer {mgr1_token}"})
        assert resp.status_code == 200


def test_superadmin_visibility_all_evaluations(db):
    dept1 = Department(name="Phòng A")
    dept2 = Department(name="Phòng B")
    db.add_all([dept1, dept2])
    db.commit()

    superadmin = create_user(db, "sa_vis@example.com", "superadmin", full_name="Super Admin Vis")
    mgr1 = create_user(db, "mgr_a@example.com", "manager", department_id=dept1.id)
    mgr2 = create_user(db, "mgr_b@example.com", "manager", department_id=dept2.id)
    staff1 = create_user(db, "staff_a_vis@example.com", "staff", full_name="Staff A", department_id=dept1.id)
    staff2 = create_user(db, "staff_b_vis@example.com", "staff", full_name="Staff B", department_id=dept2.id)

    doc1 = Document(title="Văn bản A", department_id=dept1.id, created_by=mgr1.id)
    doc2 = Document(title="Văn bản B", department_id=dept2.id, created_by=mgr2.id)
    db.add_all([doc1, doc2])
    db.commit()

    assign1 = DocumentAssignment(document_id=doc1.id, assigned_by=mgr1.id, assignee_id=staff1.id, status="approved", completed_at=now_utc())
    assign2 = DocumentAssignment(document_id=doc2.id, assigned_by=mgr2.id, assignee_id=staff2.id, status="approved", completed_at=now_utc())
    db.add_all([assign1, assign2])
    db.commit()

    eval1 = AssignmentEvaluation(
        assignment_id=assign1.id,
        criteria_group=1,
        quality_level="good",
        quality_score=Decimal("0.90"),
        progress_level="good",
        progress_score=Decimal("0.90"),
        note="Đánh giá phòng A",
        evaluated_by=mgr1.id,
        updated_by=mgr1.id,
        evaluated_at=now_utc(),
        updated_at=now_utc(),
        assignee_id_snapshot=staff1.id,
        assignee_name_snapshot="Staff A",
        department_id_snapshot=dept1.id,
        department_name_snapshot="Phòng A",
    )
    eval2 = AssignmentEvaluation(
        assignment_id=assign2.id,
        criteria_group=2,
        quality_level="excellent",
        quality_score=Decimal("1.00"),
        progress_level="excellent",
        progress_score=Decimal("1.00"),
        note="Đánh giá phòng B",
        evaluated_by=mgr2.id,
        updated_by=mgr2.id,
        evaluated_at=now_utc(),
        updated_at=now_utc(),
        assignee_id_snapshot=staff2.id,
        assignee_name_snapshot="Staff B",
        department_id_snapshot=dept2.id,
        department_name_snapshot="Phòng B",
    )
    db.add_all([eval1, eval2])
    db.commit()

    with TestClient(app) as client:
        sa_token = get_token(client, superadmin.email)
        headers = {"Authorization": f"Bearer {sa_token}"}

        # Superadmin can view doc1 and see eval1
        resp1 = client.get(f"/api/documents/{doc1.id}", headers=headers)
        assert resp1.status_code == 200
        doc1_data = resp1.json()
        assert len(doc1_data["assignments"]) == 1
        assert doc1_data["assignments"][0]["evaluation"] is not None
        assert doc1_data["assignments"][0]["evaluation"]["note"] == "Đánh giá phòng A"
        assert doc1_data["my_permissions"]["can_review"] is True

        # Superadmin can view doc2 and see eval2
        resp2 = client.get(f"/api/documents/{doc2.id}", headers=headers)
        assert resp2.status_code == 200
        doc2_data = resp2.json()
        assert len(doc2_data["assignments"]) == 1
        assert doc2_data["assignments"][0]["evaluation"] is not None
        assert doc2_data["assignments"][0]["evaluation"]["note"] == "Đánh giá phòng B"
        assert doc2_data["my_permissions"]["can_review"] is True


def test_edit_evaluation_preserves_immutable_fields(db):
    dept = Department(name="Phòng Thẩm định")
    db.add(dept)
    db.commit()

    mgr1 = create_user(db, "mgr_orig@example.com", "manager", full_name="Trưởng phòng Cũ", department_id=dept.id)
    mgr2 = create_user(db, "mgr_edit@example.com", "manager", full_name="Trưởng phòng Mới", department_id=dept.id)
    staff = create_user(db, "staff_imm@example.com", "staff", full_name="Chuyên viên Bất biến", department_id=dept.id)

    doc = Document(title="Văn bản bất biến", department_id=dept.id, created_by=mgr1.id, status="completed")
    db.add(doc)
    db.commit()

    sub_time = now_utc()
    comp_time = now_utc()
    eval_time = now_utc()

    assignment = DocumentAssignment(
        document_id=doc.id,
        assigned_by=mgr1.id,
        assignee_id=staff.id,
        status="approved",
        submitted_at=sub_time,
        completed_at=comp_time,
    )
    db.add(assignment)
    db.commit()

    evaluation = AssignmentEvaluation(
        assignment_id=assignment.id,
        criteria_group=1,
        quality_level="good",
        quality_score=Decimal("0.90"),
        progress_level="good",
        progress_score=Decimal("0.90"),
        note="Đánh giá ban đầu",
        evaluated_by=mgr1.id,
        updated_by=mgr1.id,
        evaluated_at=eval_time,
        updated_at=eval_time,
        assignee_id_snapshot=staff.id,
        assignee_name_snapshot="Chuyên viên Bất biến",
        department_id_snapshot=dept.id,
        department_name_snapshot="Phòng Thẩm định",
    )
    db.add(evaluation)
    db.commit()
    db.refresh(assignment)
    db.refresh(evaluation)
    db.refresh(doc)

    orig_sub_time = assignment.submitted_at
    orig_comp_time = assignment.completed_at
    orig_assignment_updated_at = assignment.updated_at
    orig_eval_time = evaluation.evaluated_at
    orig_eval_id = evaluation.id
    doc_created_at = doc.created_at
    doc_updated_at = doc.updated_at
    doc_completed_at = doc.completed_at

    with TestClient(app) as client:
        mgr2_token = get_token(client, mgr2.email)
        update_payload = {
            "criteria_group": 4,
            "quality_level": "excellent",
            "progress_level": "excellent",
            "note": "Đã cập nhật sau khi đánh giá lại toàn diện",
        }

        resp = client.put(f"/api/assignments/{assignment.id}/evaluation", json=update_payload, headers={"Authorization": f"Bearer {mgr2_token}"})
        assert resp.status_code == 200

        db.expire_all()
        refreshed_assignment = db.get(DocumentAssignment, assignment.id)
        refreshed_eval = db.get(AssignmentEvaluation, evaluation.id)
        refreshed_doc = db.get(Document, doc.id)

        # 1. Assignment workflow timestamps and status remain untouched
        assert refreshed_assignment.status == "approved"
        assert refreshed_assignment.submitted_at == orig_sub_time
        assert refreshed_assignment.completed_at == orig_comp_time
        assert refreshed_assignment.updated_at == orig_assignment_updated_at

        # 2. Document timestamps remain untouched
        assert refreshed_doc.created_at == doc_created_at
        assert refreshed_doc.updated_at == doc_updated_at
        assert refreshed_doc.completed_at == doc_completed_at

        # 3. Evaluated_by and evaluated_at remain original
        assert refreshed_eval.id == orig_eval_id
        assert refreshed_eval.evaluated_by == mgr1.id
        assert refreshed_eval.evaluated_at == orig_eval_time

        # 4. Snapshots remain immutable
        assert refreshed_eval.assignee_id_snapshot == staff.id
        assert refreshed_eval.assignee_name_snapshot == "Chuyên viên Bất biến"
        assert refreshed_eval.department_id_snapshot == dept.id
        assert refreshed_eval.department_name_snapshot == "Phòng Thẩm định"

        # 5. Only mutable fields updated
        assert refreshed_eval.updated_by == mgr2.id
        assert refreshed_eval.criteria_group == 4
        assert refreshed_eval.quality_level == "excellent"
        assert refreshed_eval.quality_score == Decimal("1.00")
        assert refreshed_eval.progress_level == "excellent"
        assert refreshed_eval.progress_score == Decimal("1.00")
        assert refreshed_eval.note == "Đã cập nhật sau khi đánh giá lại toàn diện"
