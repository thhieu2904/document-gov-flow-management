# PLAN PHASE 2 — Thống kê đánh giá sản phẩm

## 1. Nguồn sự thật và baseline

- Baseline: commit Phase 1 `313dd4d25c42c2d72a335f4aa5d87d28025ecf11`.
- Branch triển khai: `codex/phase2-evaluation-statistics`.
- Phase 2 sử dụng bảng `assignment_evaluations` và snapshot đã tạo ở Phase 1.
- Không dùng `KpiResult` và không thay đổi module chỉ tiêu hiện có.
- Không cần migration mới vì Phase 1 đã tạo đủ cột và index phục vụ thống kê.

## 2. Mục tiêu

Tạo một màn thống kê read-only giúp người dùng tra cứu kết quả đánh giá sản phẩm theo:

- khoảng thời gian đánh giá;
- phòng ban;
- chuyên viên;
- nhóm chỉ tiêu;
- mức chất lượng;
- mức tiến độ.

Kết quả gồm số sản phẩm đã đánh giá, điểm chất lượng trung bình, điểm tiến độ trung bình, ba bảng phân bố và danh sách chi tiết có phân trang.

## 3. Quyết định nghiệp vụ

- Một dòng thống kê tương ứng một `AssignmentEvaluation`.
- Thời gian lọc là `evaluated_at`, theo ngày Việt Nam.
- Chất lượng và tiến độ được tổng hợp độc lập.
- Nhóm chỉ tiêu chỉ dùng phân loại, không nhân vào điểm.
- Không tạo điểm tổng, xếp hạng, KPI, chỉ tiêu thi đua hoặc công thức quy đổi mới.
- Dữ liệu chuyên viên/phòng ban hiển thị từ snapshot để giữ đúng lịch sử khi tài khoản hoặc cơ cấu thay đổi.
- Assignment approved legacy chưa có evaluation không được tính vào số sản phẩm đã đánh giá.

## 4. Phân quyền

- `superadmin`: xem toàn hệ thống, lọc mọi phòng ban và chuyên viên.
- `manager`: chỉ xem snapshot thuộc phòng ban mình quản lý; không được yêu cầu phòng ban khác.
- `staff`: chỉ xem evaluation có `assignee_id_snapshot` bằng chính ID của mình; không được yêu cầu chuyên viên khác.
- Backend bắt buộc scope dữ liệu trước khi tính summary, phân bố và phân trang.

## 5. API

```http
GET /api/evaluation-statistics
```

Query params:

- `date_from`, `date_to`: ngày bắt đầu/kết thúc, inclusive theo múi giờ Việt Nam.
- `department_id`, `assignee_id`.
- `criteria_group`: 1–4.
- `quality_level`, `progress_level`: code đúng catalog Phase 1.
- `page`: tối thiểu 1.
- `size`: 1–100.

Response:

- `scope`: `all`, `department` hoặc `self`.
- `summary`: total, average quality, average progress.
- `criteria_groups`, `quality_levels`, `progress_levels`: toàn bộ catalog kèm số lượng, kể cả mức có 0 kết quả.
- `items`: danh sách chi tiết theo `evaluated_at` giảm dần.
- metadata phân trang.

Validation:

- Ngày bắt đầu sau ngày kết thúc: `422`.
- Level ngoài catalog: `422`.
- Manager yêu cầu phòng khác hoặc staff yêu cầu người khác: `403`.

## 6. Giao diện

- Thêm mục `Thống kê đánh giá` cho cả ba vai trò.
- Bộ lọc hiển thị theo quyền:
  - superadmin: có phòng ban và chuyên viên;
  - manager: có chuyên viên trong phòng;
  - staff: không có bộ lọc vượt scope cá nhân.
- Ba thẻ tóm tắt không hiển thị điểm tổng.
- Ba panel phân bố nhóm/chất lượng/tiến độ.
- Bảng chi tiết dùng snapshot, có nút mở văn bản và phân trang.

## 7. Ngoài phạm vi

- Không xuất Excel/PDF.
- Không gửi email hoặc notification.
- Không sửa evaluation từ màn thống kê.
- Không thêm biểu đồ KPI hoặc xếp hạng nhân sự.
- Không thay đổi schema/database.

## 8. Acceptance criteria

1. Mọi vai trò chỉ nhận đúng scope dữ liệu ở backend.
2. Summary và distribution được tính sau khi áp dụng toàn bộ scope/filter.
3. Khoảng ngày được xử lý đúng theo ngày Việt Nam.
4. Catalog và điểm hiển thị khớp Phase 1.
5. Không có điểm tổng hoặc nhân nhóm chỉ tiêu.
6. Backend compile, pytest, Alembic head, frontend build và `git diff --check` PASS.
7. Manual UI nếu chưa chạy phải ghi `NOT RUN`.
