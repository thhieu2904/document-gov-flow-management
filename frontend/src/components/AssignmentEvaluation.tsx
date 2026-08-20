import { useState } from "react";
import { Award, Edit3, PlusCircle } from "lucide-react";
import { api, errorMessage } from "../api";
import {
  CRITERIA_GROUP_OPTIONS,
  formatScore,
  PROGRESS_OPTIONS,
  QUALITY_OPTIONS,
} from "../evaluationOptions";
import type {
  Assignment,
  AssignmentEvaluation,
  CriteriaGroup,
  DocumentDetail,
  ProgressLevel,
  QualityLevel,
  User,
} from "../types";
import { fmtDateTimeSecond, userName } from "../utils";
import { SystemModal } from "./shared";

interface AssignmentEvaluationModalProps {
  mode: "approve" | "create" | "edit";
  assignment: Assignment;
  detail: DocumentDetail;
  users: User[];
  onClose: () => void;
  onDone: () => Promise<void>;
}

function calculateSubmissionTiming(
  dueAt: string | null,
  submittedAt: string | null
): string | null {
  if (!submittedAt) return null;
  if (!dueAt) return "Đã nộp";
  const due = new Date(dueAt).getTime();
  const sub = new Date(submittedAt).getTime();
  if (sub <= due) {
    return "Nộp đúng hạn";
  }
  const diffDays = Math.ceil((sub - due) / (1000 * 60 * 60 * 24));
  return `Nộp trễ ${diffDays} ngày`;
}

export function AssignmentEvaluationModal({
  mode,
  assignment,
  detail,
  users,
  onClose,
  onDone,
}: AssignmentEvaluationModalProps) {
  const existingEval = assignment.evaluation;

  const [criteriaGroup, setCriteriaGroup] = useState<CriteriaGroup | "">(
    existingEval ? existingEval.criteria_group : ""
  );
  const [qualityLevel, setQualityLevel] = useState<QualityLevel | "">(
    existingEval ? existingEval.quality_level : ""
  );
  const [progressLevel, setProgressLevel] = useState<ProgressLevel | "">(
    existingEval ? existingEval.progress_level : ""
  );
  const [note, setNote] = useState(existingEval ? existingEval.note : "");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  const selectedGroupOption = CRITERIA_GROUP_OPTIONS.find(
    (opt) => opt.value === criteriaGroup
  );

  const timingNote = calculateSubmissionTiming(
    assignment.due_at,
    assignment.submitted_at
  );

  const assigneeName =
    assignment.assignee_id == null
      ? "Tài khoản đã xóa"
      : assignment.assignee?.full_name || userName(users, assignment.assignee_id);

  const modalTitle =
    mode === "approve"
      ? "Duyệt và đánh giá sản phẩm"
      : mode === "create"
      ? "Thêm đánh giá sản phẩm"
      : "Sửa đánh giá sản phẩm";

  const submitButtonText =
    mode === "approve" ? "Duyệt và lưu đánh giá" : "Lưu đánh giá";

  function handleClose() {
    if (!saving) onClose();
  }

  async function handleSubmit() {
    setError("");

    if (!criteriaGroup) {
      setError("Vui lòng chọn nhóm chỉ tiêu");
      return;
    }
    if (!qualityLevel) {
      setError("Vui lòng chọn mức chất lượng");
      return;
    }
    if (!progressLevel) {
      setError("Vui lòng chọn mức tiến độ");
      return;
    }
    const cleanNote = note.trim();
    if (!cleanNote) {
      setError("Vui lòng nhập nhận xét đánh giá");
      return;
    }
    if (cleanNote.length > 4000) {
      setError("Nhận xét đánh giá không được vượt quá 4.000 ký tự");
      return;
    }

    setSaving(true);
    try {
      const payload = {
        criteria_group: criteriaGroup,
        quality_level: qualityLevel,
        progress_level: progressLevel,
        note: cleanNote,
      };

      if (mode === "approve") {
        await api(`/assignments/${assignment.id}/approve`, {
          method: "POST",
          body: JSON.stringify(payload),
        });
      } else {
        await api(`/assignments/${assignment.id}/evaluation`, {
          method: "PUT",
          body: JSON.stringify(payload),
        });
      }

      await onDone();
      onClose();
    } catch (err) {
      setError(errorMessage(err, "Không thể lưu đánh giá"));
    } finally {
      setSaving(false);
    }
  }

  return (
    <SystemModal
      title={modalTitle}
      onClose={handleClose}
      action={
        <>
          <button type="button" className="icon-text-btn" onClick={handleClose} disabled={saving}>
            Hủy
          </button>
          <button
            type="button"
            className="primary-btn"
            onClick={handleSubmit}
            disabled={saving}
          >
            {saving ? "Đang lưu..." : submitButtonText}
          </button>
        </>
      }
    >
      {error ? (
        <p className="mb-4 rounded-lg bg-red-50 px-3 py-2 text-sm font-bold text-red-700">
          {error}
        </p>
      ) : null}

      {/* Thông tin văn bản và chuyên viên */}
      <div className="mb-4 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs leading-5">
        <p>
          <b className="text-slate-700">Chuyên viên thực hiện:</b>{" "}
          <span className="font-bold text-slate-900">{assigneeName}</span>
        </p>
        <p>
          <b className="text-slate-700">Văn bản:</b>{" "}
          <span className="text-slate-900">{detail.title}</span>
          {detail.code ? ` (${detail.code})` : ""}
        </p>
        <div className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-slate-600">
          <span>Hạn xử lý: {fmtDateTimeSecond(assignment.due_at)}</span>
          <span>Nộp lúc: {fmtDateTimeSecond(assignment.submitted_at)}</span>
          {timingNote ? (
            <span
              className={`font-bold ${
                timingNote.includes("trễ") ? "text-amber-700" : "text-emerald-700"
              }`}
            >
              ({timingNote})
            </span>
          ) : null}
        </div>
      </div>

      <div className="space-y-4">
        {/* Nhóm chỉ tiêu */}
        <div>
          <label htmlFor="criteria-group-select" className="block text-xs font-black uppercase text-slate-700">
            Nhóm chỉ tiêu *
          </label>
          <select
            id="criteria-group-select"
            className="field mt-1 w-full"
            value={criteriaGroup}
            onChange={(e) =>
              setCriteriaGroup(
                e.target.value ? (Number(e.target.value) as CriteriaGroup) : ""
              )
            }
          >
            <option value="">-- Chọn nhóm chỉ tiêu --</option>
            {CRITERIA_GROUP_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
          {selectedGroupOption ? (
            <p className="mt-1.5 rounded bg-blue-50/70 p-2 text-xs leading-relaxed text-slate-700 border border-blue-100">
              {selectedGroupOption.description}
            </p>
          ) : null}
        </div>

        {/* Mức chất lượng */}
        <div>
          <label htmlFor="quality-level-select" className="block text-xs font-black uppercase text-slate-700">
            Chất lượng *
          </label>
          <select
            id="quality-level-select"
            className="field mt-1 w-full"
            value={qualityLevel}
            onChange={(e) =>
              setQualityLevel((e.target.value || "") as QualityLevel | "")
            }
          >
            <option value="">-- Chọn mức chất lượng --</option>
            {QUALITY_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.displayLabel}
              </option>
            ))}
          </select>
        </div>

        {/* Mức tiến độ */}
        <div>
          <label htmlFor="progress-level-select" className="block text-xs font-black uppercase text-slate-700">
            Tiến độ *
          </label>
          <select
            id="progress-level-select"
            className="field mt-1 w-full"
            value={progressLevel}
            onChange={(e) =>
              setProgressLevel((e.target.value || "") as ProgressLevel | "")
            }
          >
            <option value="">-- Chọn mức tiến độ --</option>
            {PROGRESS_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.displayLabel}
              </option>
            ))}
          </select>
        </div>

        {/* Nhận xét */}
        <div>
          <label htmlFor="evaluation-note-input" className="block text-xs font-black uppercase text-slate-700">
            Nhận xét đánh giá *
          </label>
          <textarea
            id="evaluation-note-input"
            className="field mt-1 min-h-24 w-full"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Nhập nhận xét chi tiết về sản phẩm đầu ra..."
            maxLength={4000}
          />
          <div className="mt-1 text-right text-[11px] text-slate-400">
            {note.length}/4000 ký tự
          </div>
        </div>
      </div>
    </SystemModal>
  );
}

interface AssignmentEvaluationPanelProps {
  evaluation: AssignmentEvaluation;
  users: User[];
  canEdit?: boolean;
  onEdit?: () => void;
}

export function AssignmentEvaluationPanel({
  evaluation,
  users,
  canEdit,
  onEdit,
}: AssignmentEvaluationPanelProps) {
  const evaluatorName =
    evaluation.evaluated_by == null
      ? "Tài khoản đã xóa"
      : evaluation.evaluated_by_name || userName(users, evaluation.evaluated_by);

  const updaterName =
    evaluation.updated_by == null
      ? "Tài khoản đã xóa"
      : evaluation.updated_by_name || userName(users, evaluation.updated_by);

  const isUpdated =
    evaluation.updated_at &&
    new Date(evaluation.updated_at).getTime() !==
      new Date(evaluation.evaluated_at).getTime();

  return (
    <div className="mt-3 rounded-lg border border-indigo-100 bg-indigo-50/40 p-3 text-xs leading-5">
      <div className="flex items-start justify-between gap-2 border-b border-indigo-100 pb-2">
        <div className="flex items-center gap-1.5 font-bold text-[#214b74]">
          <Award size={15} className="text-[#1d6ef0] shrink-0" />
          <span>{evaluation.criteria_group_label}</span>
        </div>
        {canEdit && onEdit ? (
          <button
            type="button"
            className="flex items-center gap-1 text-[11px] font-bold text-indigo-700 hover:text-indigo-900"
            onClick={onEdit}
          >
            <Edit3 size={12} /> Sửa đánh giá
          </button>
        ) : null}
      </div>

      <div className="mt-2 grid grid-cols-2 gap-2 font-semibold">
        <div className="rounded bg-white/80 px-2.5 py-1.5 border border-indigo-50">
          <span className="text-slate-500">Chất lượng:</span>{" "}
          <b className="text-slate-900">
            {evaluation.quality_label} — {formatScore(evaluation.quality_score)}
          </b>
        </div>
        <div className="rounded bg-white/80 px-2.5 py-1.5 border border-indigo-50">
          <span className="text-slate-500">Tiến độ:</span>{" "}
          <b className="text-slate-900">
            {evaluation.progress_label} — {formatScore(evaluation.progress_score)}
          </b>
        </div>
      </div>

      {evaluation.note ? (
        <p className="mt-2 rounded bg-white/80 p-2 text-slate-800 border border-indigo-50">
          <b className="text-slate-600">Nhận xét:</b> {evaluation.note}
        </p>
      ) : null}

      <div className="mt-2 text-[11px] text-slate-500 space-y-0.5 border-t border-indigo-50 pt-1.5">
        <p>
          Đánh giá bởi <b>{evaluatorName}</b> lúc{" "}
          {fmtDateTimeSecond(evaluation.evaluated_at)}
        </p>
        {isUpdated ? (
          <p>
            Cập nhật bởi <b>{updaterName}</b> lúc{" "}
            {fmtDateTimeSecond(evaluation.updated_at)}
          </p>
        ) : null}
      </div>
    </div>
  );
}

export function RetroactiveEvaluationButton({
  onClick,
}: {
  onClick: () => void;
}) {
  return (
    <div className="mt-3 flex items-center justify-between gap-2 rounded-lg border border-amber-200 bg-amber-50/60 px-3 py-2 text-xs">
      <span className="font-bold text-amber-800">Chưa đánh giá sản phẩm</span>
      <button
        type="button"
        className="icon-text-btn bg-white text-indigo-700 hover:bg-indigo-50 text-xs py-1"
        onClick={onClick}
      >
        <PlusCircle size={13} /> Thêm đánh giá
      </button>
    </div>
  );
}
