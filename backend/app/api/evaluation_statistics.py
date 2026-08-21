from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import false, select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.deps import get_current_user
from app.evaluation_utils import CRITERIA_GROUPS, PROGRESS_LEVELS, QUALITY_LEVELS
from app.models import AssignmentEvaluation, DocumentAssignment, User, VN_TZ


router = APIRouter(prefix="/evaluation-statistics", tags=["evaluation-statistics"])


def _day_start(value: date) -> datetime:
    return datetime.combine(value, time.min, tzinfo=VN_TZ).astimezone(timezone.utc)


def _average(values: list[Decimal]) -> float | None:
    if not values:
        return None
    average = sum(values, Decimal("0.00")) / Decimal(len(values))
    return float(average.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _scope_query(query, current_user: User, department_id: str | None, assignee_id: str | None):
    if current_user.role == "superadmin":
        if department_id:
            query = query.where(AssignmentEvaluation.department_id_snapshot == department_id)
        if assignee_id:
            query = query.where(AssignmentEvaluation.assignee_id_snapshot == assignee_id)
        return query, "all"

    if current_user.role == "manager":
        if not current_user.department_id:
            return query.where(false()), "department"
        if department_id and department_id != current_user.department_id:
            raise HTTPException(status_code=403, detail="Bạn chỉ được xem thống kê của phòng ban mình quản lý")
        query = query.where(AssignmentEvaluation.department_id_snapshot == current_user.department_id)
        if assignee_id:
            query = query.where(AssignmentEvaluation.assignee_id_snapshot == assignee_id)
        return query, "department"

    if assignee_id and assignee_id != current_user.id:
        raise HTTPException(status_code=403, detail="Bạn chỉ được xem thống kê đánh giá của chính mình")
    query = query.where(AssignmentEvaluation.assignee_id_snapshot == current_user.id)
    if department_id:
        query = query.where(AssignmentEvaluation.department_id_snapshot == department_id)
    return query, "self"


def _serialize_item(evaluation: AssignmentEvaluation) -> dict:
    assignment = evaluation.assignment
    document = assignment.document if assignment else None
    group = CRITERIA_GROUPS[evaluation.criteria_group]
    quality = QUALITY_LEVELS[evaluation.quality_level]
    progress = PROGRESS_LEVELS[evaluation.progress_level]
    return {
        "id": evaluation.id,
        "assignment_id": evaluation.assignment_id,
        "document_id": assignment.document_id if assignment else None,
        "document_code": document.code if document else None,
        "document_title": document.title if document else "Văn bản đã xóa",
        "criteria_group": evaluation.criteria_group,
        "criteria_group_label": group["label"],
        "quality_level": evaluation.quality_level,
        "quality_label": quality["label"],
        "quality_score": float(evaluation.quality_score),
        "progress_level": evaluation.progress_level,
        "progress_label": progress["label"],
        "progress_score": float(evaluation.progress_score),
        "note": evaluation.note,
        "evaluated_at": evaluation.evaluated_at,
        "updated_at": evaluation.updated_at,
        "assignee_id_snapshot": evaluation.assignee_id_snapshot,
        "assignee_name_snapshot": evaluation.assignee_name_snapshot,
        "department_id_snapshot": evaluation.department_id_snapshot,
        "department_name_snapshot": evaluation.department_name_snapshot,
    }


@router.get("")
def evaluation_statistics(
    date_from: date | None = None,
    date_to: date | None = None,
    department_id: str | None = None,
    assignee_id: str | None = None,
    criteria_group: int | None = Query(default=None, ge=1, le=4),
    quality_level: str | None = None,
    progress_level: str | None = None,
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=422, detail="Ngày bắt đầu không được sau ngày kết thúc")
    if quality_level and quality_level not in QUALITY_LEVELS:
        raise HTTPException(status_code=422, detail="Mức chất lượng không hợp lệ")
    if progress_level and progress_level not in PROGRESS_LEVELS:
        raise HTTPException(status_code=422, detail="Mức tiến độ không hợp lệ")

    query = select(AssignmentEvaluation)
    query, scope = _scope_query(query, current_user, department_id, assignee_id)

    if date_from:
        query = query.where(AssignmentEvaluation.evaluated_at >= _day_start(date_from))
    if date_to:
        query = query.where(AssignmentEvaluation.evaluated_at < _day_start(date_to + timedelta(days=1)))
    if criteria_group is not None:
        query = query.where(AssignmentEvaluation.criteria_group == criteria_group)
    if quality_level:
        query = query.where(AssignmentEvaluation.quality_level == quality_level)
    if progress_level:
        query = query.where(AssignmentEvaluation.progress_level == progress_level)

    evaluations = list(db.scalars(query.order_by(AssignmentEvaluation.evaluated_at.desc())).all())

    criteria_counts = {key: 0 for key in CRITERIA_GROUPS}
    quality_counts = {key: 0 for key in QUALITY_LEVELS}
    progress_counts = {key: 0 for key in PROGRESS_LEVELS}
    for evaluation in evaluations:
        criteria_counts[evaluation.criteria_group] += 1
        quality_counts[evaluation.quality_level] += 1
        progress_counts[evaluation.progress_level] += 1

    offset = (page - 1) * size
    page_rows = evaluations[offset : offset + size]
    if page_rows:
        page_ids = [item.id for item in page_rows]
        detailed_rows = db.scalars(
            select(AssignmentEvaluation)
            .where(AssignmentEvaluation.id.in_(page_ids))
            .options(joinedload(AssignmentEvaluation.assignment).joinedload(DocumentAssignment.document))
        ).all()
        detailed_by_id = {item.id: item for item in detailed_rows}
        page_rows = [detailed_by_id[item_id] for item_id in page_ids]

    return {
        "scope": scope,
        "summary": {
            "total": len(evaluations),
            "average_quality_score": _average([item.quality_score for item in evaluations]),
            "average_progress_score": _average([item.progress_score for item in evaluations]),
        },
        "criteria_groups": [
            {"value": key, "label": info["label"], "total": criteria_counts[key]}
            for key, info in CRITERIA_GROUPS.items()
        ],
        "quality_levels": [
            {"value": key, "label": info["label"], "score": float(info["score"]), "total": quality_counts[key]}
            for key, info in QUALITY_LEVELS.items()
        ],
        "progress_levels": [
            {"value": key, "label": info["label"], "score": float(info["score"]), "total": progress_counts[key]}
            for key, info in PROGRESS_LEVELS.items()
        ],
        "items": [_serialize_item(item) for item in page_rows],
        "page": page,
        "size": size,
        "total": len(evaluations),
    }
