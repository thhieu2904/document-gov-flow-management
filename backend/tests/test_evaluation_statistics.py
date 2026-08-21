from datetime import datetime, timezone
from decimal import Decimal

from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.main import app
from app.models import AssignmentEvaluation, Department, Document, DocumentAssignment, User


PASSWORD = "password123"


def make_user(db, name: str, email: str, role: str, department_id: str | None = None) -> User:
    user = User(
        full_name=name,
        email=email,
        role=role,
        department_id=department_id,
        password_hash=hash_password(PASSWORD),
        is_active=True,
        must_change_password=False,
    )
    db.add(user)
    db.flush()
    return user


def get_token(client: TestClient, email: str) -> str:
    captcha = client.get("/api/auth/captcha").json()
    response = client.post(
        "/api/auth/login",
        json={
            "email": email,
            "password": PASSWORD,
            "captcha_token": captcha["captcha_token"],
            "captcha_answer": captcha["captcha_code"],
        },
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def add_evaluation(
    db,
    *,
    department: Department,
    assignee: User,
    evaluator: User,
    code: str,
    title: str,
    evaluated_at: datetime,
    criteria_group: int,
    quality_level: str,
    quality_score: str,
    progress_level: str,
    progress_score: str,
) -> AssignmentEvaluation:
    document = Document(
        code=code,
        title=title,
        status="completed",
        department_id=department.id,
        completed_at=evaluated_at,
    )
    db.add(document)
    db.flush()
    assignment = DocumentAssignment(
        document_id=document.id,
        assignee_id=assignee.id,
        assigned_by=evaluator.id,
        status="approved",
        submitted_at=evaluated_at,
        completed_at=evaluated_at,
    )
    db.add(assignment)
    db.flush()
    evaluation = AssignmentEvaluation(
        assignment_id=assignment.id,
        criteria_group=criteria_group,
        quality_level=quality_level,
        quality_score=Decimal(quality_score),
        progress_level=progress_level,
        progress_score=Decimal(progress_score),
        note=f"Đánh giá {code}",
        evaluated_by=evaluator.id,
        updated_by=evaluator.id,
        evaluated_at=evaluated_at,
        updated_at=evaluated_at,
        assignee_id_snapshot=assignee.id,
        assignee_name_snapshot=assignee.full_name,
        department_id_snapshot=department.id,
        department_name_snapshot=department.name,
    )
    db.add(evaluation)
    db.flush()
    return evaluation


def seed_statistics(db):
    department_a = Department(name="Phòng Thống kê A")
    department_b = Department(name="Phòng Thống kê B")
    db.add_all([department_a, department_b])
    db.flush()

    superadmin = make_user(db, "Quản trị thống kê", "stats.admin@example.com", "superadmin")
    manager_a = make_user(db, "Quản lý A", "stats.manager.a@example.com", "manager", department_a.id)
    manager_b = make_user(db, "Quản lý B", "stats.manager.b@example.com", "manager", department_b.id)
    staff_a = make_user(db, "Chuyên viên A", "stats.staff.a@example.com", "staff", department_a.id)
    staff_b = make_user(db, "Chuyên viên B", "stats.staff.b@example.com", "staff", department_b.id)

    add_evaluation(
        db,
        department=department_a,
        assignee=staff_a,
        evaluator=manager_a,
        code="TK-A-01",
        title="Sản phẩm A lần 1",
        evaluated_at=datetime(2026, 8, 1, 3, 0, tzinfo=timezone.utc),
        criteria_group=1,
        quality_level="good",
        quality_score="0.90",
        progress_level="good",
        progress_score="0.90",
    )
    add_evaluation(
        db,
        department=department_a,
        assignee=staff_a,
        evaluator=manager_a,
        code="TK-A-02",
        title="Sản phẩm A lần 2",
        evaluated_at=datetime(2026, 8, 5, 3, 0, tzinfo=timezone.utc),
        criteria_group=2,
        quality_level="excellent",
        quality_score="1.00",
        progress_level="late_1",
        progress_score="0.75",
    )
    add_evaluation(
        db,
        department=department_b,
        assignee=staff_b,
        evaluator=manager_b,
        code="TK-B-01",
        title="Sản phẩm B lần 1",
        evaluated_at=datetime(2026, 8, 10, 3, 0, tzinfo=timezone.utc),
        criteria_group=2,
        quality_level="completed",
        quality_score="0.80",
        progress_level="late_2",
        progress_score="0.50",
    )
    db.commit()
    return {
        "department_a": department_a,
        "department_b": department_b,
        "superadmin": superadmin,
        "manager_a": manager_a,
        "manager_b": manager_b,
        "staff_a": staff_a,
        "staff_b": staff_b,
    }


def test_superadmin_statistics_summary_filters_and_pagination(db):
    data = seed_statistics(db)
    with TestClient(app) as client:
        token = get_token(client, data["superadmin"].email)
        headers = {"Authorization": f"Bearer {token}"}

        response = client.get("/api/evaluation-statistics?size=2", headers=headers)
        assert response.status_code == 200
        payload = response.json()
        assert payload["scope"] == "all"
        assert payload["summary"] == {
            "total": 3,
            "average_quality_score": 0.9,
            "average_progress_score": 0.72,
        }
        assert payload["total"] == 3
        assert len(payload["items"]) == 2
        assert payload["items"][0]["document_code"] == "TK-B-01"
        assert sum(row["total"] for row in payload["criteria_groups"]) == 3

        response = client.get(
            f"/api/evaluation-statistics?department_id={data['department_b'].id}",
            headers=headers,
        )
        assert response.status_code == 200
        assert response.json()["summary"]["total"] == 1
        assert response.json()["items"][0]["assignee_name_snapshot"] == "Chuyên viên B"

        response = client.get("/api/evaluation-statistics?criteria_group=2&quality_level=excellent", headers=headers)
        assert response.status_code == 200
        assert response.json()["summary"]["total"] == 1
        assert response.json()["items"][0]["document_code"] == "TK-A-02"


def test_manager_and_staff_statistics_are_scope_limited(db):
    data = seed_statistics(db)
    with TestClient(app) as client:
        manager_token = get_token(client, data["manager_a"].email)
        manager_headers = {"Authorization": f"Bearer {manager_token}"}

        response = client.get("/api/evaluation-statistics", headers=manager_headers)
        assert response.status_code == 200
        assert response.json()["scope"] == "department"
        assert response.json()["summary"]["total"] == 2
        assert {item["department_id_snapshot"] for item in response.json()["items"]} == {data["department_a"].id}

        response = client.get(
            f"/api/evaluation-statistics?department_id={data['department_b'].id}",
            headers=manager_headers,
        )
        assert response.status_code == 403

        staff_token = get_token(client, data["staff_a"].email)
        staff_headers = {"Authorization": f"Bearer {staff_token}"}
        response = client.get("/api/evaluation-statistics", headers=staff_headers)
        assert response.status_code == 200
        assert response.json()["scope"] == "self"
        assert response.json()["summary"]["total"] == 2
        assert {item["assignee_id_snapshot"] for item in response.json()["items"]} == {data["staff_a"].id}

        response = client.get(
            f"/api/evaluation-statistics?assignee_id={data['staff_b'].id}",
            headers=staff_headers,
        )
        assert response.status_code == 403


def test_statistics_date_filters_and_invalid_queries(db):
    data = seed_statistics(db)
    with TestClient(app) as client:
        token = get_token(client, data["superadmin"].email)
        headers = {"Authorization": f"Bearer {token}"}

        response = client.get(
            "/api/evaluation-statistics?date_from=2026-08-05&date_to=2026-08-05",
            headers=headers,
        )
        assert response.status_code == 200
        assert response.json()["summary"]["total"] == 1
        assert response.json()["items"][0]["document_code"] == "TK-A-02"

        response = client.get("/api/evaluation-statistics?quality_level=unknown", headers=headers)
        assert response.status_code == 422

        response = client.get(
            "/api/evaluation-statistics?date_from=2026-08-10&date_to=2026-08-01",
            headers=headers,
        )
        assert response.status_code == 422
