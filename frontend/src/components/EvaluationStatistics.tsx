import { useCallback, useMemo, useState, useEffect } from "react";
import { BarChart3, ClipboardCheck, Filter, RotateCcw } from "lucide-react";

import { api, errorMessage } from "../api";
import {
  CRITERIA_GROUP_OPTIONS,
  PROGRESS_OPTIONS,
  QUALITY_OPTIONS,
  formatScore,
} from "../evaluationOptions";
import type {
  CriteriaGroup,
  Department,
  EvaluationDistribution,
  EvaluationStatistics,
  ProgressLevel,
  QualityLevel,
  User,
} from "../types";
import { fmtDateTimeSecond } from "../utils";
import { Empty, Loading, PageTitle, Pager, Panel } from "./shared";


type Filters = {
  date_from: string;
  date_to: string;
  department_id: string;
  assignee_id: string;
  criteria_group: "" | CriteriaGroup;
  quality_level: "" | QualityLevel;
  progress_level: "" | ProgressLevel;
};

const EMPTY_FILTERS: Filters = {
  date_from: "",
  date_to: "",
  department_id: "",
  assignee_id: "",
  criteria_group: "",
  quality_level: "",
  progress_level: "",
};

function SummaryCard({ label, value, description }: { label: string; value: string; description: string }) {
  return (
    <div className="rounded-lg border border-blue-100 bg-white p-4 shadow-sm">
      <p className="text-xs font-black uppercase tracking-wide text-slate-500">{label}</p>
      <p className="mt-1 text-3xl font-black text-[#214b74]">{value}</p>
      <p className="mt-1 text-xs text-slate-500">{description}</p>
    </div>
  );
}

function DistributionPanel<T extends string | number>({
  title,
  rows,
}: {
  title: string;
  rows: Array<EvaluationDistribution<T>>;
}) {
  const max = Math.max(1, ...rows.map((row) => row.total));
  return (
    <Panel title={title} icon={<BarChart3 size={17} />} className="mb-0">
      <div className="space-y-3">
        {rows.map((row) => (
          <div key={String(row.value)}>
            <div className="mb-1 flex items-start justify-between gap-3 text-xs">
              <span className="font-bold text-slate-700">
                {row.label}{row.score == null ? "" : ` — ${formatScore(row.score)}`}
              </span>
              <span className="shrink-0 font-black text-[#214b74]">{row.total}</span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-slate-100">
              <div
                className="h-full rounded-full bg-[#1d6ef0] transition-[width]"
                style={{ width: `${(row.total / max) * 100}%` }}
              />
            </div>
          </div>
        ))}
      </div>
    </Panel>
  );
}

export function EvaluationStatisticsView({
  currentUser,
  users,
  departments,
  onOpen,
}: {
  currentUser: User;
  users: User[];
  departments: Department[];
  onOpen: (documentId: string) => void;
}) {
  const [filters, setFilters] = useState<Filters>({ ...EMPTY_FILTERS });
  const [appliedFilters, setAppliedFilters] = useState<Filters>({ ...EMPTY_FILTERS });
  const [data, setData] = useState<EvaluationStatistics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async (page: number, nextFilters: Filters) => {
    setLoading(true);
    setError("");
    try {
      const params = new URLSearchParams({ page: String(page), size: "20" });
      Object.entries(nextFilters).forEach(([key, value]) => {
        if (value !== "") params.set(key, String(value));
      });
      const result = await api<EvaluationStatistics>(`/evaluation-statistics?${params.toString()}`);
      setData(result);
      setAppliedFilters({ ...nextFilters });
    } catch (err) {
      setError(errorMessage(err, "Không tải được thống kê đánh giá"));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load(1, EMPTY_FILTERS);
  }, [load]);

  const staffOptions = useMemo(() => users.filter((user) => {
    if (user.role !== "staff") return false;
    if (currentUser.role === "manager" && user.department_id !== currentUser.department_id) return false;
    if (currentUser.role === "superadmin" && filters.department_id && user.department_id !== filters.department_id) return false;
    return true;
  }), [currentUser.department_id, currentUser.role, filters.department_id, users]);

  const scopeText = data?.scope === "all"
    ? "Toàn hệ thống"
    : data?.scope === "department"
      ? "Phòng ban đang quản lý"
      : "Đánh giá của cá nhân";

  function updateFilter<K extends keyof Filters>(key: K, value: Filters[K]) {
    setFilters((current) => ({
      ...current,
      [key]: value,
      ...(key === "department_id" ? { assignee_id: "" } : {}),
    }));
  }

  function reset() {
    const next = { ...EMPTY_FILTERS };
    setFilters(next);
    void load(1, next);
  }

  return (
    <>
      <PageTitle
        title="Thống kê đánh giá sản phẩm"
        desc={`${scopeText} · Chỉ tổng hợp các phân công đã có kết quả đánh giá`}
      />

      <Panel title="Bộ lọc báo cáo" icon={<Filter size={17} />}>
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
          <label className="text-xs font-black text-slate-600">
            Từ ngày
            <input className="field mt-1 w-full" type="date" value={filters.date_from} onChange={(event) => updateFilter("date_from", event.target.value)} />
          </label>
          <label className="text-xs font-black text-slate-600">
            Đến ngày
            <input className="field mt-1 w-full" type="date" value={filters.date_to} onChange={(event) => updateFilter("date_to", event.target.value)} />
          </label>
          {currentUser.role === "superadmin" ? (
            <label className="text-xs font-black text-slate-600">
              Phòng ban
              <select className="field mt-1 w-full" value={filters.department_id} onChange={(event) => updateFilter("department_id", event.target.value)}>
                <option value="">Tất cả phòng ban</option>
                {departments.map((department) => <option key={department.id} value={department.id}>{department.name}</option>)}
              </select>
            </label>
          ) : null}
          {currentUser.role !== "staff" ? (
            <label className="text-xs font-black text-slate-600">
              Chuyên viên
              <select className="field mt-1 w-full" value={filters.assignee_id} onChange={(event) => updateFilter("assignee_id", event.target.value)}>
                <option value="">Tất cả chuyên viên</option>
                {staffOptions.map((user) => <option key={user.id} value={user.id}>{user.full_name}</option>)}
              </select>
            </label>
          ) : null}
          <label className="text-xs font-black text-slate-600">
            Nhóm chỉ tiêu
            <select className="field mt-1 w-full" value={filters.criteria_group} onChange={(event) => updateFilter("criteria_group", event.target.value ? Number(event.target.value) as CriteriaGroup : "")}>
              <option value="">Tất cả nhóm</option>
              {CRITERIA_GROUP_OPTIONS.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
            </select>
          </label>
          <label className="text-xs font-black text-slate-600">
            Chất lượng
            <select className="field mt-1 w-full" value={filters.quality_level} onChange={(event) => updateFilter("quality_level", event.target.value as QualityLevel | "")}>
              <option value="">Tất cả mức</option>
              {QUALITY_OPTIONS.map((option) => <option key={option.value} value={option.value}>{option.displayLabel}</option>)}
            </select>
          </label>
          <label className="text-xs font-black text-slate-600">
            Tiến độ
            <select className="field mt-1 w-full" value={filters.progress_level} onChange={(event) => updateFilter("progress_level", event.target.value as ProgressLevel | "")}>
              <option value="">Tất cả mức</option>
              {PROGRESS_OPTIONS.map((option) => <option key={option.value} value={option.value}>{option.displayLabel}</option>)}
            </select>
          </label>
        </div>
        <div className="mt-4 flex justify-end gap-2">
          <button type="button" className="icon-text-btn" onClick={reset}><RotateCcw size={15} /> Đặt lại</button>
          <button type="button" className="primary-btn" onClick={() => void load(1, filters)}><Filter size={15} /> Áp dụng</button>
        </div>
      </Panel>

      {error ? <div className="mb-5 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm font-bold text-red-700">{error}</div> : null}
      {loading ? <Loading /> : null}

      {!loading && data ? (
        <>
          <div className="mb-5 grid gap-4 md:grid-cols-3">
            <SummaryCard label="Sản phẩm đã đánh giá" value={String(data.summary.total)} description="Mỗi phân công được tính một lần" />
            <SummaryCard label="Điểm chất lượng trung bình" value={data.summary.average_quality_score == null ? "—" : formatScore(data.summary.average_quality_score)} description="Không nhân với nhóm chỉ tiêu" />
            <SummaryCard label="Điểm tiến độ trung bình" value={data.summary.average_progress_score == null ? "—" : formatScore(data.summary.average_progress_score)} description="Độc lập với điểm chất lượng" />
          </div>

          <div className="mb-5 grid gap-4 xl:grid-cols-3">
            <DistributionPanel title="Phân bố theo nhóm" rows={data.criteria_groups} />
            <DistributionPanel title="Phân bố chất lượng" rows={data.quality_levels} />
            <DistributionPanel title="Phân bố tiến độ" rows={data.progress_levels} />
          </div>

          <Panel title={`Chi tiết kết quả (${data.total})`} icon={<ClipboardCheck size={17} />}>
            {data.items.length === 0 ? <Empty text="Không có đánh giá phù hợp bộ lọc" /> : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[1100px] text-left text-xs">
                  <thead className="bg-slate-50 text-slate-500">
                    <tr>
                      <th className="px-3 py-2">Thời gian</th>
                      <th className="px-3 py-2">Văn bản</th>
                      <th className="px-3 py-2">Chuyên viên</th>
                      <th className="px-3 py-2">Phòng ban</th>
                      <th className="px-3 py-2">Nhóm</th>
                      <th className="px-3 py-2">Chất lượng</th>
                      <th className="px-3 py-2">Tiến độ</th>
                      <th className="px-3 py-2">Nhận xét</th>
                      <th className="px-3 py-2" />
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {data.items.map((item) => (
                      <tr key={item.id} className="align-top hover:bg-slate-50/70">
                        <td className="whitespace-nowrap px-3 py-3 text-slate-600">{fmtDateTimeSecond(item.evaluated_at)}</td>
                        <td className="px-3 py-3"><b>{item.document_code || "Không số"}</b><div className="mt-0.5 max-w-64 text-slate-600">{item.document_title}</div></td>
                        <td className="px-3 py-3 font-bold">{item.assignee_name_snapshot}</td>
                        <td className="px-3 py-3">{item.department_name_snapshot || "Không xác định"}</td>
                        <td className="px-3 py-3">Nhóm {item.criteria_group}</td>
                        <td className="px-3 py-3"><b>{item.quality_label}</b><div>{formatScore(item.quality_score)}</div></td>
                        <td className="px-3 py-3"><b>{item.progress_label}</b><div>{formatScore(item.progress_score)}</div></td>
                        <td className="max-w-72 px-3 py-3 text-slate-600" title={item.note}>{item.note}</td>
                        <td className="px-3 py-3">{item.document_id ? <button type="button" className="text-xs font-black text-blue-700 hover:underline" onClick={() => onOpen(item.document_id!)}>Xem</button> : null}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <Pager page={data.page} size={data.size} total={data.total} onPage={(nextPage) => void load(nextPage, appliedFilters)} />
          </Panel>
        </>
      ) : null}
    </>
  );
}
