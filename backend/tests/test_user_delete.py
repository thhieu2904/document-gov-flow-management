import os
import time
from datetime import datetime, timezone, timedelta
import pytest
from unittest.mock import patch, ANY
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text, inspect
from alembic.config import Config
from alembic import command as alembic_command

from app.core.config import settings
from app.core.deps import require_superadmin
from app.core.security import hash_password
from app.main import app
from decimal import Decimal
from app.models import (
    AssignmentEvaluation,
    Department,
    User,
    Document,
    DocumentAssignment,
    AssignmentReview,
    DocumentComment,
    DocumentAttachment,
    Notification,
    EmailLog,
    KpiPeriod,
    KpiIndicator,
    KpiResult,
)


# Determine if real postgres is configured and reachable for migration tests
REAL_POSTGRES_URL = os.getenv("TEST_POSTGRES_URL", "")
is_postgres_available = False

if REAL_POSTGRES_URL and REAL_POSTGRES_URL.startswith("postgresql"):
    try:
        # Fast connection check
        test_engine = create_engine(REAL_POSTGRES_URL, connect_args={"connect_timeout": 2})
        with test_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        is_postgres_available = True
        test_engine.dispose()
    except Exception:
        is_postgres_available = False


def create_test_user(db, email: str, role: str, full_name: str = "Test User", department_id: str | None = None) -> User:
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


def get_token(client, email: str) -> str:
    # 1. Fetch captcha challenge
    captcha_resp = client.get("/api/auth/captcha")
    assert captcha_resp.status_code == 200
    captcha_data = captcha_resp.json()

    # 2. Login using password and captcha
    response = client.post(
        "/api/auth/login",
        json={
            "email": email,
            "password": "password123",
            "captcha_token": captcha_data["captcha_token"],
            "captcha_answer": captcha_data["captcha_code"],
        }
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def test_delete_user_permissions(db):
    superadmin = create_test_user(db, "superadmin@example.com", "superadmin")
    manager = create_test_user(db, "manager@example.com", "manager")
    staff = create_test_user(db, "staff@example.com", "staff")

    with TestClient(app) as client:
        # 1. Manager calls DELETE -> receives 403
        mgr_token = get_token(client, manager.email)
        response = client.delete(
            f"/api/users/{staff.id}",
            headers={"Authorization": f"Bearer {mgr_token}"},
        )
        assert response.status_code == 403

        # 2. Superadmin cannot delete themselves -> receives 400
        sa_token = get_token(client, superadmin.email)
        response = client.delete(
            f"/api/users/{superadmin.id}",
            headers={"Authorization": f"Bearer {sa_token}"},
        )
        assert response.status_code == 400
        assert "Không thể tự xóa" in response.json()["detail"]


def test_delete_last_superadmin_blocked(db):
    superadmin1 = create_test_user(db, "sa1@example.com", "superadmin")
    superadmin2 = create_test_user(db, "sa2@example.com", "superadmin")

    with TestClient(app) as client:
        sa1_token = get_token(client, superadmin1.email)
        # Delete first superadmin -> succeeds since sa2 still exists
        response = client.delete(
            f"/api/users/{superadmin2.id}",
            headers={"Authorization": f"Bearer {sa1_token}"},
        )
        assert response.status_code == 204

        # Override require_superadmin to represent a DIFFERENT superadmin user
        # so it doesn't trigger the self-deletion block when deleting superadmin1.
        app.dependency_overrides[require_superadmin] = lambda: User(id="different-sa-id", role="superadmin")

        # Delete remaining superadmin1 -> blocked (400)
        response = client.delete(
            f"/api/users/{superadmin1.id}",
        )
        assert response.status_code == 400
        assert "quản trị viên cuối cùng" in response.json()["detail"]

        # Clear override
        app.dependency_overrides.pop(require_superadmin, None)


def test_delete_user_no_data(db):
    superadmin = create_test_user(db, "superadmin@example.com", "superadmin")
    staff = create_test_user(db, "staff@example.com", "staff")
    staff_id = staff.id

    with TestClient(app) as client:
        sa_token = get_token(client, superadmin.email)
        response = client.delete(
            f"/api/users/{staff_id}",
            headers={"Authorization": f"Bearer {sa_token}"},
        )
        assert response.status_code == 204

        # Commit test session transaction to see changes from client
        db.commit()

        # Check user is deleted
        deleted_user = db.get(User, staff_id)
        assert deleted_user is None


@patch("app.api.users.send_and_log_task")
@patch("app.api.documents.send_and_log_task")
def test_delete_user_with_data_cascades_null(mock_doc_send, mock_user_send, db, tmp_path, monkeypatch):
    # Safe monkeypatch settings mutation so they don't leak to other tests
    monkeypatch.setattr(settings, "email_enabled", True)
    monkeypatch.setattr(settings, "local_storage_path", str(tmp_path))

    # Create department first (staff must have a department)
    dept = Department(name="Test Department", is_active=True)
    db.add(dept)
    db.commit()
    db.refresh(dept)

    superadmin = create_test_user(db, "superadmin@example.com", "superadmin")
    staff = create_test_user(db, "staff@example.com", "staff", department_id=dept.id)
    staff_id = staff.id

    # Create a real file on temp disk to verify downloadability
    file_dir = tmp_path / "documents"
    file_dir.mkdir(parents=True, exist_ok=True)
    file_path = file_dir / "file.pdf"
    file_path.write_bytes(b"hello world PDF content")

    # Create document by staff (exercises documents.created_by)
    doc = Document(
        title="Test Document",
        code="DOC001",
        created_by=staff_id,
        status="in_progress",
    )
    db.add(doc)
    db.commit()

    # Create assignment assigned/managed by staff (exercises assigned_by, assignee_id)
    assignment = DocumentAssignment(
        document_id=doc.id,
        assigned_by=staff_id,
        assignee_id=staff_id,
        status="pending",
    )
    db.add(assignment)
    db.commit()

    # Create comment by staff (exercises user_id)
    comment = DocumentComment(
        document_id=doc.id,
        assignment_id=assignment.id,
        user_id=staff_id,
        content="I am working on it",
    )
    db.add(comment)
    db.commit()

    # Create attachment uploaded by staff (exercises uploaded_by)
    attachment = DocumentAttachment(
        document_id=doc.id,
        assignment_id=assignment.id,
        uploaded_by=staff_id,
        storage_provider="local",
        storage_key="documents/file.pdf",
        original_name="file.pdf",
        mime_type="application/pdf",
    )
    db.add(attachment)
    db.commit()

    # Create review reviewed by staff (exercises reviewer_id)
    review = AssignmentReview(
        assignment_id=assignment.id,
        reviewer_id=staff_id,
        action="approved",
        note="Looks good",
    )
    db.add(review)
    db.commit()

    # Create email log recipient is staff (exercises recipient_user_id)
    email_log = EmailLog(
        log_key="test_log_key_1",
        event_type="account_created",
        recipient_user_id=staff_id,
        recipient_email="staff@example.com",
        subject="Welcome",
    )
    db.add(email_log)
    db.commit()

    # Create KPI period created by staff (exercises created_by)
    kpi_period = KpiPeriod(
        month=7,
        year=2026,
        name="July 2026",
        created_by=staff_id,
    )
    db.add(kpi_period)
    db.commit()

    # Create KPI indicator & result updated by staff (exercises updated_by)
    kpi_indicator = KpiIndicator(
        number=1,
        name="Indicator 1",
        department_id=dept.id,
    )
    db.add(kpi_indicator)
    db.commit()

    kpi_result = KpiResult(
        period_id=kpi_period.id,
        indicator_id=kpi_indicator.id,
        department_id=dept.id,
        updated_by=staff_id,
        percentage=100.0,
        status="entered",
    )
    db.add(kpi_result)
    db.commit()

    # Create evaluation evaluated/updated by staff (exercises evaluated_by, updated_by)
    evaluation = AssignmentEvaluation(
        assignment_id=assignment.id,
        criteria_group=2,
        quality_level="good",
        quality_score=Decimal("0.90"),
        progress_level="good",
        progress_score=Decimal("0.90"),
        note="Sản phẩm hoàn thành đúng yêu cầu",
        evaluated_by=staff_id,
        updated_by=staff_id,
        assignee_id_snapshot=staff_id,
        assignee_name_snapshot="Staff Old Name",
        department_id_snapshot=dept.id,
        department_name_snapshot=dept.name,
    )
    db.add(evaluation)
    db.commit()

    # Create notification for staff
    notification = Notification(
        user_id=staff_id,
        title="New task",
        message="Please check this out",
    )
    db.add(notification)
    db.commit()

    with TestClient(app) as client:
        sa_token = get_token(client, superadmin.email)

        # Verify file is downloadable BEFORE user deletion
        response_before = client.get(
            f"/api/attachments/{attachment.id}/download",
            headers={"Authorization": f"Bearer {sa_token}"},
        )
        assert response_before.status_code == 200
        assert response_before.content == b"hello world PDF content"

        # 1. Delete user
        response = client.delete(
            f"/api/users/{staff_id}",
            headers={"Authorization": f"Bearer {sa_token}"},
        )
        assert response.status_code == 204

        # Commit test session transaction to see changes from client
        db.commit()

        # Verify file is STILL downloadable AFTER user deletion
        response_after = client.get(
            f"/api/attachments/{attachment.id}/download",
            headers={"Authorization": f"Bearer {sa_token}"},
        )
        assert response_after.status_code == 200
        assert response_after.content == b"hello world PDF content"

        # 2. Verify notifications are deleted
        notifs = db.scalars(select(Notification).where(Notification.user_id == staff_id)).all()
        assert len(notifs) == 0

        # 3. Verify ALL 9 foreign keys in other records are set to NULL
        db_doc = db.get(Document, doc.id)
        assert db_doc.created_by is None

        db_assignment = db.get(DocumentAssignment, assignment.id)
        assert db_assignment.assignee_id is None
        assert db_assignment.assigned_by is None
        assert db_assignment.assignee is None

        db_comment = db.get(DocumentComment, comment.id)
        assert db_comment.user_id is None

        db_attachment = db.get(DocumentAttachment, attachment.id)
        assert db_attachment.uploaded_by is None

        db_review = db.get(AssignmentReview, review.id)
        assert db_review.reviewer_id is None

        db_email_log = db.get(EmailLog, email_log.id)
        assert db_email_log.recipient_user_id is None

        db_kpi_period = db.get(KpiPeriod, kpi_period.id)
        assert db_kpi_period.created_by is None

        db_kpi_result = db.get(KpiResult, kpi_result.id)
        assert db_kpi_result.updated_by is None

        # Verify AssignmentEvaluation foreign keys set to NULL and snapshot preserved
        db_eval = db.get(AssignmentEvaluation, evaluation.id)
        assert db_eval is not None
        assert db_eval.evaluated_by is None
        assert db_eval.updated_by is None
        assert db_eval.assignee_id_snapshot == staff_id
        assert db_eval.assignee_name_snapshot == "Staff Old Name"
        assert db_eval.department_id_snapshot == dept.id
        assert db_eval.department_name_snapshot == "Test Department"

        # Verify Document still exists
        assert db_doc is not None
        assert db_doc.status == "draft"  # sync_document_status makes it draft since no active assignments exist

        # 4. Verify recreating user with same email works
        response = client.post(
            "/api/users",
            headers={"Authorization": f"Bearer {sa_token}"},
            json={
                "email": "staff@example.com",
                "role": "staff",
                "full_name": "New Staff",
                "password": "password123",
                "is_active": True,
                "department_id": dept.id,
            },
        )
        assert response.status_code == 200
        new_user_id = response.json()["id"]

        # Verify account created email scheduled
        mock_user_send.assert_any_call(
            log_key=f"account_created:{new_user_id}",
            event_type="account_created",
            recipient_email="staff@example.com",
            subject=ANY,
            html=ANY,
            recipient_user_id=new_user_id,
        )

        # 5. Verify re-assigning to new user schedules assignment email
        response = client.post(
            f"/api/documents/{doc.id}/assign",
            headers={"Authorization": f"Bearer {sa_token}"},
            json={
                "assignee_ids": [new_user_id],
                "instruction": "Test again",
                "due_at": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
                "priority": "normal",
            },
        )
        assert response.status_code == 200
        new_assignment_id = response.json()[0]["id"]

        mock_doc_send.assert_any_call(
            log_key=f"assignment_created:{new_assignment_id}:{new_user_id}",
            event_type="assignment_created",
            recipient_email="staff@example.com",
            subject=ANY,
            html=ANY,
            document_id=doc.id,
            assignment_id=new_assignment_id,
            recipient_user_id=new_user_id,
        )


@pytest.mark.skipif(not is_postgres_available, reason="PostgreSQL database is not reachable")
def test_postgres_migration_upgrade(monkeypatch):
    # 1. Create a temporary database name
    base_url, db_name = REAL_POSTGRES_URL.rsplit("/", 1)
    admin_db_url = f"{base_url}/postgres"
    temp_db_name = f"test_migration_{int(time.time())}"

    admin_engine = create_engine(admin_db_url, isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as conn:
        conn.execute(text(f"CREATE DATABASE {temp_db_name}"))

    temp_db_url = f"{base_url}/{temp_db_name}"
    temp_engine = None

    try:
        # 2. Run Alembic upgrade up to 0003
        alembic_cfg = Config("alembic.ini")
        alembic_cfg.set_main_option("sqlalchemy.url", temp_db_url)
        # alembic/env.py intentionally sources the runtime URL from settings,
        # so point settings at the isolated database for every upgrade in this
        # test. The monkeypatch fixture restores it after the test.
        monkeypatch.setattr(settings, "database_url", temp_db_url)

        alembic_command.upgrade(alembic_cfg, "0003")

        # Verify 0003 does not have SET NULL on key foreign keys
        temp_engine = create_engine(temp_db_url)

        def get_fk_ondelete(engine, table_name, column_name):
            inspector = inspect(engine)
            fkeys = inspector.get_foreign_keys(table_name)
            for fk in fkeys:
                if column_name in fk["constrained_columns"]:
                    return fk.get("options", {}).get("ondelete")
            return None

        # Verify created_by on documents in 0003 does not have 'SET NULL'
        ondelete_0003 = get_fk_ondelete(temp_engine, "documents", "created_by")
        assert ondelete_0003 != "SET NULL"

        # 3. Upgrade to 0004
        alembic_command.upgrade(alembic_cfg, "0004")

        # Verify all 9 foreign keys have ON DELETE SET NULL and are nullable
        targets = [
            ("documents", "created_by"),
            ("document_assignments", "assigned_by"),
            ("document_assignments", "assignee_id"),
            ("assignment_reviews", "reviewer_id"),
            ("document_comments", "user_id"),
            ("document_attachments", "uploaded_by"),
            ("email_logs", "recipient_user_id"),
            ("kpi_periods", "created_by"),
            ("kpi_results", "updated_by"),
        ]

        inspector = inspect(temp_engine)
        for table, col in targets:
            ondelete = get_fk_ondelete(temp_engine, table, col)
            assert ondelete == "SET NULL", f"Foreign key on {table}.{col} does not have ON DELETE SET NULL in 0004"

            # Check column is nullable
            columns = inspector.get_columns(table)
            col_meta = next(c for c in columns if c["name"] == col)
            assert col_meta["nullable"] is True, f"Column {table}.{col} is not nullable in 0004"

        # 4. Upgrade to 0005
        alembic_command.upgrade(alembic_cfg, "0005")
        eval_targets = [
            ("assignment_evaluations", "evaluated_by"),
            ("assignment_evaluations", "updated_by"),
        ]
        inspector_0005 = inspect(temp_engine)
        for table, col in eval_targets:
            ondelete = get_fk_ondelete(temp_engine, table, col)
            assert ondelete == "SET NULL", f"Foreign key on {table}.{col} does not have ON DELETE SET NULL in 0005"
            columns = inspector_0005.get_columns(table)
            col_meta = next(c for c in columns if c["name"] == col)
            assert col_meta["nullable"] is True, f"Column {table}.{col} is not nullable in 0005"

    finally:
        # 5. Clean up temp database
        if temp_engine:
            temp_engine.dispose()
        with admin_engine.connect() as conn:
            conn.execute(text(f"""
                SELECT pg_terminate_backend(pg_stat_activity.pid)
                FROM pg_stat_activity
                WHERE pg_stat_activity.datname = '{temp_db_name}'
                  AND pid <> pg_backend_pid();
            """))
            conn.execute(text(f"DROP DATABASE {temp_db_name}"))
        admin_engine.dispose()
