import argparse
import os
import sys
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from pathlib import Path

from sqlalchemy import inspect, select
from sqlalchemy.engine import make_url


sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.core.config import settings
from app.core.database import get_engine, get_session_local
from app.core.security import hash_password
from app.evaluation_utils import PROGRESS_LEVELS, QUALITY_LEVELS
from app.models import (
    AssignmentEvaluation,
    Department,
    Document,
    DocumentAssignment,
    User,
    VN_TZ,
)


CONFIRMATION = "SEED_PHASE2_LOCAL"
DEFAULT_PASSWORD = "Phase2Demo@2026"


@dataclass(frozen=True)
class EvaluationSeed:
    code: str
    title: str
    department_key: str
    staff_key: str
    manager_key: str
    days_ago: int
    criteria_group: int
    quality_level: str
    progress_level: str
    note: str


EVALUATION_SEEDS = (
    EvaluationSeed(
        code="DEMO-TK-OPS-01",
        title="Tổng hợp tiến độ xử lý hồ sơ tuần",
        department_key="ops",
        staff_key="staff_ops",
        manager_key="manager_ops",
        days_ago=1,
        criteria_group=1,
        quality_level="excellent",
        progress_level="excellent",
        note="Hoàn thành đầy đủ, trình bày rõ ràng và nộp sớm hơn kế hoạch.",
    ),
    EvaluationSeed(
        code="DEMO-TK-OPS-02",
        title="Rà soát quy trình tiếp nhận văn bản",
        department_key="ops",
        staff_key="staff_ops",
        manager_key="manager_ops",
        days_ago=3,
        criteria_group=2,
        quality_level="good",
        progress_level="good",
        note="Kết quả đúng yêu cầu, cần chuẩn hóa thêm cách đặt tên biểu mẫu.",
    ),
    EvaluationSeed(
        code="DEMO-TK-OPS-03",
        title="Đề xuất xử lý hồ sơ liên phòng ban",
        department_key="ops",
        staff_key="staff_ops",
        manager_key="manager_ops",
        days_ago=5,
        criteria_group=3,
        quality_level="completed",
        progress_level="late_1",
        note="Đã hoàn thành nội dung chính nhưng nộp chậm lần đầu.",
    ),
    EvaluationSeed(
        code="DEMO-TK-FIN-01",
        title="Đối chiếu số liệu quyết toán",
        department_key="finance",
        staff_key="staff_finance",
        manager_key="manager_finance",
        days_ago=7,
        criteria_group=4,
        quality_level="not_met_1",
        progress_level="late_2",
        note="Cần bổ sung nguồn đối chiếu và điều chỉnh một số số liệu.",
    ),
    EvaluationSeed(
        code="DEMO-TK-FIN-02",
        title="Tổng hợp báo cáo tài chính tháng",
        department_key="finance",
        staff_key="staff_finance",
        manager_key="manager_finance",
        days_ago=10,
        criteria_group=2,
        quality_level="not_met_2",
        progress_level="late_3",
        note="Báo cáo phải chỉnh sửa lần hai và hoàn thành chậm so với kế hoạch.",
    ),
    EvaluationSeed(
        code="DEMO-TK-FIN-03",
        title="Kiểm tra dự toán nhiệm vụ mới",
        department_key="finance",
        staff_key="staff_finance",
        manager_key="manager_finance",
        days_ago=14,
        criteria_group=3,
        quality_level="good",
        progress_level="late_4_or_incomplete",
        note="Chất lượng chuyên môn tốt nhưng tiến độ chưa đáp ứng yêu cầu.",
    ),
)


def require_local_confirmation(confirmation: str) -> None:
    if confirmation != CONFIRMATION:
        raise RuntimeError(f"Phải truyền --confirm {CONFIRMATION} để chạy seed.")
    if os.getenv("ALLOW_PHASE2_DEMO_SEED", "").lower() != "true":
        raise RuntimeError("Phải đặt ALLOW_PHASE2_DEMO_SEED=true để chạy seed.")

    database_url = make_url(settings.database_url)
    if database_url.get_backend_name() != "postgresql":
        raise RuntimeError("Seed Phase 2 chỉ hỗ trợ PostgreSQL.")
    if database_url.host not in {"postgres", "localhost", "127.0.0.1"}:
        raise RuntimeError(f"Từ chối seed database host không phải local/Compose: {database_url.host}")


def upsert_department(db, *, name: str, description: str) -> Department:
    department = db.scalar(select(Department).where(Department.name == name))
    if department is None:
        department = Department(name=name)
        db.add(department)
    department.description = description
    department.is_active = True
    db.flush()
    return department


def upsert_user(
    db,
    *,
    email: str,
    full_name: str,
    role: str,
    department: Department | None,
    position: str,
    password: str,
) -> User:
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email)
        db.add(user)
    user.supabase_user_id = None
    user.password_hash = hash_password(password)
    user.full_name = full_name
    user.role = role
    user.department_id = department.id if department and role != "superadmin" else None
    user.position_label = position
    user.is_active = True
    user.must_change_password = False
    db.flush()
    return user


def evaluated_at_for(days_ago: int) -> datetime:
    local_date = datetime.now(VN_TZ).date() - timedelta(days=days_ago)
    return datetime.combine(local_date, time(hour=9), tzinfo=VN_TZ).astimezone(timezone.utc)


def upsert_evaluation(
    db,
    *,
    seed: EvaluationSeed,
    departments: dict[str, Department],
    users: dict[str, User],
) -> AssignmentEvaluation:
    department = departments[seed.department_key]
    assignee = users[seed.staff_key]
    evaluator = users[seed.manager_key]
    evaluated_at = evaluated_at_for(seed.days_ago)

    document = db.scalar(
        select(Document).where(Document.code == seed.code, Document.title == seed.title)
    )
    if document is None:
        document = Document(code=seed.code, title=seed.title)
        db.add(document)
    document.summary = "Dữ liệu demo phục vụ kiểm tra báo cáo thống kê đánh giá Phase 2."
    document.priority = "normal"
    document.status = "completed"
    document.issued_at = evaluated_at - timedelta(days=7)
    document.due_at = evaluated_at - timedelta(days=1)
    document.created_by = evaluator.id
    document.department_id = department.id
    document.completed_at = evaluated_at
    db.flush()

    assignment = db.scalar(
        select(DocumentAssignment).where(
            DocumentAssignment.document_id == document.id,
            DocumentAssignment.assignee_id == assignee.id,
        )
    )
    if assignment is None:
        assignment = DocumentAssignment(document_id=document.id, assignee_id=assignee.id)
        db.add(assignment)
    assignment.assigned_by = evaluator.id
    assignment.instruction = f"Hoàn thiện sản phẩm: {seed.title}."
    assignment.result_note = f"Đã hoàn thành {seed.code}."
    assignment.priority = "normal"
    assignment.status = "approved"
    assignment.due_at = document.due_at
    assignment.started_at = evaluated_at - timedelta(days=4)
    assignment.submitted_at = evaluated_at - timedelta(hours=2)
    assignment.completed_at = evaluated_at
    db.flush()

    evaluation = db.scalar(
        select(AssignmentEvaluation).where(AssignmentEvaluation.assignment_id == assignment.id)
    )
    if evaluation is None:
        evaluation = AssignmentEvaluation(assignment_id=assignment.id)
        db.add(evaluation)
    evaluation.criteria_group = seed.criteria_group
    evaluation.quality_level = seed.quality_level
    evaluation.quality_score = QUALITY_LEVELS[seed.quality_level]["score"]
    evaluation.progress_level = seed.progress_level
    evaluation.progress_score = PROGRESS_LEVELS[seed.progress_level]["score"]
    evaluation.note = seed.note
    evaluation.evaluated_by = evaluator.id
    evaluation.updated_by = evaluator.id
    evaluation.evaluated_at = evaluated_at
    evaluation.updated_at = evaluated_at
    evaluation.assignee_id_snapshot = assignee.id
    evaluation.assignee_name_snapshot = assignee.full_name
    evaluation.department_id_snapshot = department.id
    evaluation.department_name_snapshot = department.name
    db.flush()
    return evaluation


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Bổ sung dữ liệu demo local để kiểm tra thống kê đánh giá Phase 2."
    )
    parser.add_argument("--confirm", required=True)
    args = parser.parse_args()

    settings.validate_runtime()
    require_local_confirmation(args.confirm)
    if "assignment_evaluations" not in inspect(get_engine()).get_table_names():
        raise RuntimeError("Chưa có bảng assignment_evaluations. Hãy chạy alembic upgrade head trước.")

    password = os.getenv("DEMO_SEED_PASSWORD", DEFAULT_PASSWORD)
    session_factory = get_session_local()
    with session_factory() as db:
        departments = {
            "ops": upsert_department(
                db,
                name="Demo Phase 2 - Vận hành",
                description="Phòng ban demo cho báo cáo thống kê đánh giá.",
            ),
            "finance": upsert_department(
                db,
                name="Demo Phase 2 - Tài chính",
                description="Phòng ban demo thứ hai để kiểm tra phân quyền.",
            ),
        }
        users = {
            "admin": upsert_user(
                db,
                email="demo.phase2.admin@example.com",
                full_name="Quản trị demo Phase 2",
                role="superadmin",
                department=None,
                position="Quản trị toàn hệ thống",
                password=password,
            ),
            "manager_ops": upsert_user(
                db,
                email="demo.phase2.manager.ops@example.com",
                full_name="Quản lý demo Vận hành",
                role="manager",
                department=departments["ops"],
                position="Quản lý phòng",
                password=password,
            ),
            "manager_finance": upsert_user(
                db,
                email="demo.phase2.manager.finance@example.com",
                full_name="Quản lý demo Tài chính",
                role="manager",
                department=departments["finance"],
                position="Quản lý phòng",
                password=password,
            ),
            "staff_ops": upsert_user(
                db,
                email="demo.phase2.staff.ops@example.com",
                full_name="Chuyên viên demo Vận hành",
                role="staff",
                department=departments["ops"],
                position="Chuyên viên",
                password=password,
            ),
            "staff_finance": upsert_user(
                db,
                email="demo.phase2.staff.finance@example.com",
                full_name="Chuyên viên demo Tài chính",
                role="staff",
                department=departments["finance"],
                position="Chuyên viên",
                password=password,
            ),
        }

        evaluations = [
            upsert_evaluation(db, seed=seed, departments=departments, users=users)
            for seed in EVALUATION_SEEDS
        ]
        db.commit()

    print("Đã seed dữ liệu thống kê đánh giá Phase 2 mà không xóa dữ liệu hiện có.")
    print(f"Số phòng ban demo: {len(departments)}")
    print(f"Số tài khoản demo: {len(users)}")
    print(f"Số đánh giá demo: {len(evaluations)}")
    print(f"Mật khẩu chung: {password}")
    print("Superadmin: demo.phase2.admin@example.com")
    print("Manager: demo.phase2.manager.ops@example.com")
    print("Staff: demo.phase2.staff.ops@example.com")


if __name__ == "__main__":
    main()
