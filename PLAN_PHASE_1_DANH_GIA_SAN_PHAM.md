# PLAN PHASE 1 — Đánh giá sản phẩm đầu ra khi duyệt

## 0. Trạng thái và cách sử dụng tài liệu

- Trạng thái: **READY FOR IMPLEMENTATION sau khi root review plan**.
- Loại công việc: implementation handoff cho một AI Agent khác.
- Code baseline đã kiểm tra: `3c6ec62d5a8a02bf7dfa5fbead16a2c113038988`.
- Phase này chỉ làm **đánh giá sản phẩm đầu ra**. Không triển khai thống kê.
- Tài liệu này cùng source code hiện tại là nguồn sự thật cho Phase 1.
- Không đọc hoặc phục hồi nội dung trong `old/`; đây là tài liệu local đã lưu trữ và có thể đã lỗi thời.
- `PLAN.md` ở root là kế hoạch MVP lịch sử, không thay thế các quyết định đã khóa trong tài liệu này.

AI Agent triển khai phải đọc toàn bộ tài liệu trước khi sửa code. Nếu code baseline không còn là tổ tiên của `HEAD`, worktree có thay đổi source chưa rõ nguồn gốc, hoặc migration head không còn là `0004_allow_user_deletion`, phải dừng và báo lại thay vì tự reset/ghi đè.

---

## 1. Mục tiêu Phase 1

Bổ sung khả năng để người duyệt chấm **từng sản phẩm đầu ra của từng chuyên viên** ngay tại lần duyệt cuối.

Một kết quả đánh giá gồm bốn nội dung:

1. Nhóm chỉ tiêu từ Nhóm 1 đến Nhóm 4.
2. Mức chất lượng và điểm tương ứng.
3. Mức tiến độ và điểm tương ứng.
4. Nhận xét đánh giá.

Đánh giá gắn với `DocumentAssignment`, không gắn một điểm chung cho `Document`. Nếu một văn bản được giao cho ba chuyên viên thì có tối đa ba kết quả đánh giá độc lập, mỗi kết quả thuộc một phân công/sản phẩm đầu ra.

Mọi lượt duyệt mới phải lưu trạng thái `approved` và đánh giá trong cùng một transaction. Không được sinh trạng thái “đã duyệt nhưng thiếu đánh giá”.

---

## 2. Quyết định nghiệp vụ đã khóa

### 2.1. Đối tượng đánh giá

- Một đánh giá tương ứng chính xác với một `DocumentAssignment`.
- Mỗi assignment chỉ có một đánh giá hiện hành.
- Không chấm chung ở cấp `Document`.
- Không chấm từng file đính kèm; các file kết quả cùng một assignment thuộc chung một sản phẩm đầu ra.

### 2.2. Thời điểm đánh giá

- Khi assignment ở trạng thái `submitted`, người duyệt bấm duyệt và phải nhập đủ đánh giá.
- Nút hoàn tất là **“Duyệt và lưu đánh giá”**.
- Luồng `return` giữ nguyên: bắt buộc lý do trả về nhưng không tạo đánh giá.
- Hệ thống không tự đếm số lần trả về và không tự suy ra mức chất lượng.
- Các assignment đã `approved` trước Phase 1 được phép bổ sung đánh giá hồi tố bằng nút **“Thêm đánh giá”**.

### 2.3. Chỉnh sửa

- Người có quyền duyệt assignment được phép sửa đánh giá sau khi assignment đã `approved`.
- Sửa đánh giá không mở lại assignment, không đổi `status`, `completed_at`, `submitted_at` hoặc trạng thái `Document`.
- MVP giữ kết quả hiện hành và metadata tạo/cập nhật; chưa cần bảng lịch sử từng phiên bản chỉnh sửa.
- Ghi chú của `AssignmentReview` tại thời điểm duyệt là dấu vết duyệt ban đầu. Sửa nhận xét đánh giá về sau không được viết lại review event cũ.

### 2.4. Nhóm chỉ tiêu

- Nhóm 1–4 chỉ dùng để phân loại tính chất/độ phức tạp công việc.
- Không gọi nhóm là hệ số trong UI hoặc API.
- Không nhân nhóm với điểm chất lượng hoặc tiến độ.
- Không tạo công thức tổng từ nhóm.

### 2.5. Điểm đánh giá

- Chất lượng và tiến độ là hai kết quả độc lập.
- Người duyệt chọn mức; backend tự ánh xạ mức sang điểm cố định.
- Client không được gửi điểm tùy ý.
- Không gộp thành một điểm chung.
- Không tự chấm tiến độ từ ngày hạn. UI có thể hiển thị “Nộp đúng hạn” hoặc “Nộp trễ N ngày” để tham khảo, nhưng người duyệt vẫn tự chọn mức.

### 2.6. Nhận xét

- Nhận xét là bắt buộc khi duyệt, thêm hồi tố hoặc sửa đánh giá.
- Chuẩn hóa bằng `strip()`.
- Không chấp nhận chuỗi chỉ có khoảng trắng.
- Giới hạn đề xuất: 4.000 ký tự.

### 2.7. Phân quyền và khả năng xem

- `superadmin`: duyệt, thêm, sửa và xem mọi đánh giá.
- `manager`: duyệt, thêm, sửa và xem đánh giá của văn bản thuộc đúng phòng ban mình quản lý.
- `staff`: chỉ xem đánh giá thuộc assignment của chính mình; không được xem đánh giá của chuyên viên khác và không được thêm/sửa.
- Backend là nơi bắt buộc kiểm quyền. Việc ẩn nút trên frontend không thay thế authorization.

### 2.8. Phạm vi thống kê

- Thống kê văn bản và thống kê đánh giá thuộc Phase sau.
- Phase 1 chỉ lưu dữ liệu đủ sạch để Phase sau có thể lọc theo chuyên viên, phòng ban, nhóm, chất lượng, tiến độ và thời gian.
- Không thêm màn báo cáo, biểu đồ, tổng điểm, trung bình, tuần/tháng/năm hoặc Excel trong Phase 1.

---

## 3. Danh mục đánh giá cố định

Các `code` bên dưới là contract giữa backend, database và frontend. Không thay đổi tên code trong khi triển khai nếu chưa được root review.

### 3.1. Nhóm chỉ tiêu

| Giá trị | Label ngắn | Mô tả hiển thị |
|---:|---|---|
| `1` | Nhóm 1 — Hỗ trợ, thường xuyên, đơn giản | Công việc đơn giản, thực hiện thường xuyên, có tính lặp lại và có mẫu hoặc cách thực hiện rõ ràng. |
| `2` | Nhóm 2 — Chuyên môn, nghiệp vụ có quy trình | Công việc có yêu cầu chuyên môn/nghiệp vụ và đã có quy định, quy trình hoặc hướng dẫn thực hiện rõ ràng. |
| `3` | Nhóm 3 — Phức tạp, cần nghiên cứu và xử lý | Công việc phát sinh tình huống phức tạp, chưa có hướng dẫn cụ thể, cần nghiên cứu, phân tích và chủ động đề xuất phương án. |
| `4` | Nhóm 4 — Mới, chiến lược hoặc phức tạp cao | Công việc mới, chiến lược, liên ngành, phạm vi ảnh hưởng hoặc trách nhiệm cao; gồm xây dựng/thẩm định văn bản quy phạm pháp luật hoặc nhiệm vụ tương đương. |

### 3.2. Chất lượng

| Code | Label UI | Điểm lưu |
|---|---|---:|
| `excellent` | Xuất sắc — 1,00 | `1.00` |
| `good` | Tốt — 0,90 | `0.90` |
| `completed` | Hoàn thành — 0,80 | `0.80` |
| `not_met_1` | Chưa đạt lần 1 — 0,75 | `0.75` |
| `not_met_2` | Chưa đạt lần 2 — 0,50 | `0.50` |
| `not_met_3` | Chưa đạt lần 3 — 0,25 | `0.25` |
| `not_met_4_or_incomplete` | Chưa đạt lần 4 / Chưa hoàn thành — 0,00 | `0.00` |

### 3.3. Tiến độ

| Code | Label UI | Điểm lưu |
|---|---|---:|
| `excellent` | Xuất sắc — 1,00 | `1.00` |
| `good` | Tốt — 0,90 | `0.90` |
| `late_1` | Chậm lần 1 — 0,75 | `0.75` |
| `late_2` | Chậm lần 2 — 0,50 | `0.50` |
| `late_3` | Chậm lần 3 — 0,25 | `0.25` |
| `late_4_or_incomplete` | Chậm lần 4 / Chưa hoàn thành — 0,00 | `0.00` |

Lưu ý: tiến độ không có mức `0.80`. Frontend không được dùng chung mảng option chất lượng cho tiến độ.

---

## 4. Hiện trạng code và điểm tích hợp

### Backend

- `backend/app/models.py`
  - `DocumentAssignment` là đơn vị giao việc/sản phẩm của từng chuyên viên.
  - `AssignmentReview` lưu sự kiện `approved` hoặc `returned` và ghi chú tại thời điểm review.
- `backend/app/api/assignments.py`
  - `POST /api/assignments/{assignment_id}/approve` đang đổi status sang `approved`, đặt `completed_at`, tạo `AssignmentReview`, đồng bộ trạng thái document, tạo notification và gửi email sau commit.
  - `POST /api/assignments/{assignment_id}/return` là luồng trả về hiện hành.
- `backend/app/services.py`
  - `can_manage_document()` và `sync_document_status()` là logic phải tái sử dụng.
- `backend/app/api/documents.py`
  - `get_document()` trả chi tiết document, assignments, reviews, attachments và `my_permissions`.
  - `delete_document()` xóa thủ công dữ liệu con trước khi xóa document.
- `backend/alembic/versions/0004_allow_user_deletion.py`
  - Các FK trỏ user dùng `ON DELETE SET NULL`; bảng mới phải tương thích với hard-delete user.

### Frontend

- `frontend/src/components/DetailModal.tsx`
  - `ReviewActions` hiện mở modal Duyệt/Trả về.
  - Mỗi assignment đã có card riêng, là vị trí hiển thị đánh giá.
- `frontend/src/types.ts`
  - `Assignment` và `DocumentDetail` cần mở rộng contract đánh giá.
- `frontend/src/labels.ts`
  - Có pattern khai báo label theo type, nhưng mô tả nhóm dài nên có thể đặt catalog đánh giá trong file riêng.

Không tạo một module KPI mới và không dùng `KpiResult` để lưu đánh giá sản phẩm.

---

## 5. Thiết kế dữ liệu

### 5.1. Migration

Tạo migration mới:

```text
backend/alembic/versions/0005_assignment_evaluations.py
```

- `revision = "0005_assignment_evaluations"`
- `down_revision = "0004_allow_user_deletion"`
- Migration additive, không sửa dữ liệu cũ.
- `downgrade()` xóa bảng mới và các index/constraint thuộc bảng.

### 5.2. Bảng `assignment_evaluations`

| Cột | Kiểu/nullable | Yêu cầu |
|---|---|---|
| `id` | `String(36)`, PK | UUID theo convention hiện tại. |
| `assignment_id` | `String(36)`, NOT NULL, UNIQUE | FK đến `document_assignments.id`, `ON DELETE CASCADE`. Một assignment tối đa một evaluation. |
| `criteria_group` | `Integer`, NOT NULL | Check từ 1 đến 4. Chỉ phân loại. |
| `quality_level` | `String(50)`, NOT NULL | Check thuộc danh sách quality code đã khóa. |
| `quality_score` | `Numeric(3,2)`, NOT NULL | Backend ánh xạ từ `quality_level`; check 0 đến 1. |
| `progress_level` | `String(50)`, NOT NULL | Check thuộc danh sách progress code đã khóa. |
| `progress_score` | `Numeric(3,2)`, NOT NULL | Backend ánh xạ từ `progress_level`; check 0 đến 1. |
| `note` | `Text`, NOT NULL | Nhận xét đã trim, không rỗng. |
| `evaluated_by` | `String(36)`, nullable | FK `users.id`, `ON DELETE SET NULL`. Người tạo đánh giá ban đầu. |
| `updated_by` | `String(36)`, nullable | FK `users.id`, `ON DELETE SET NULL`. Người cập nhật gần nhất. |
| `evaluated_at` | timezone datetime, NOT NULL | Thời điểm tạo đánh giá; không đổi khi edit. |
| `updated_at` | timezone datetime, NOT NULL | Cập nhật khi edit. |
| `assignee_id_snapshot` | `String(36)`, NOT NULL | Không tạo FK. Giữ định danh lịch sử nếu user bị xóa. |
| `assignee_name_snapshot` | `String(255)`, NOT NULL | Họ tên chuyên viên tại lúc đánh giá. |
| `department_id_snapshot` | `String(36)`, nullable | Không tạo FK. Phòng ban của document/assignment tại lúc đánh giá. |
| `department_name_snapshot` | `String(255)`, nullable | Tên phòng ban tại lúc đánh giá. |

Index phục vụ Phase sau:

- Unique index/constraint trên `assignment_id`.
- Index trên `criteria_group`.
- Index trên `quality_level`.
- Index trên `progress_level`.
- Index trên `evaluated_at`.
- Index trên `assignee_id_snapshot`.
- Index trên `department_id_snapshot`.

Không thêm cột tổng điểm hoặc công thức.

### 5.3. Model và relationship

Thêm `AssignmentEvaluation` vào `backend/app/models.py`.

- `DocumentAssignment.evaluation`: quan hệ one-to-one, `uselist=False`.
- `AssignmentEvaluation.assignment`: back reference.
- Relationship đến evaluator/updater phải chỉ rõ `foreign_keys` vì cùng trỏ đến `users.id`.
- Có thể dùng cascade ORM phù hợp, nhưng database vẫn cần `ON DELETE CASCADE` cho `assignment_id` vì `delete_document()` đang bulk-delete assignments.

### 5.4. Snapshot

Khi tạo evaluation:

- Lấy `assignee_id_snapshot` và `assignee_name_snapshot` từ `assignment.assignee`.
- Lấy snapshot phòng ban từ `assignment.document.department` tại thời điểm chấm.
- Không cập nhật snapshot khi sửa đánh giá; snapshot mô tả đối tượng tại lần đánh giá đầu tiên.
- Nếu assignment không còn assignee thì không cho tạo mới và trả lỗi nghiệp vụ rõ ràng.

Snapshot là dữ liệu chuẩn bị cho Phase thống kê sau; không hiển thị thành màn báo cáo trong Phase 1.

---

## 6. Backend catalog và validation

Tạo file mới đề xuất:

```text
backend/app/evaluation_utils.py
```

File này là source of truth backend cho:

- Danh mục Nhóm 1–4.
- Danh mục mức chất lượng: code, label, score.
- Danh mục mức tiến độ: code, label, score.
- Hàm ánh xạ level sang `Decimal` score.
- Hàm serialize evaluation thành response có label/mô tả.

Yêu cầu:

- Không dùng `float` để tính/lưu điểm cố định; dùng `Decimal` và `Numeric(3,2)`.
- API payload chỉ nhận `quality_level` và `progress_level`, không có trường score.
- Level không hợp lệ phải bị từ chối trước khi thay đổi trạng thái assignment.
- Response trả cả code, label và score để frontend hiển thị không cần đoán lại dữ liệu đã lưu.

### Schema đề xuất trong `backend/app/schemas.py`

Tách request duyệt và trả về:

- `AssignmentReturnRequest`
  - `note`: bắt buộc, trim, không rỗng.
- `AssignmentEvaluationPayload`
  - `criteria_group`: 1–4.
  - `quality_level`: literal/enum đúng catalog.
  - `progress_level`: literal/enum đúng catalog.
  - `note`: 1–4.000 ký tự sau trim.
  - Cấu hình `extra="forbid"` để payload có `quality_score`, `progress_score` hoặc field lạ bị trả 422 thay vì bị bỏ qua im lặng.
- `AssignmentApproveRequest`
  - Có thể kế thừa toàn bộ `AssignmentEvaluationPayload`.

Không dùng lại một schema optional cho cả approve và return như hiện tại, vì approve sau Phase 1 bắt buộc đủ dữ liệu đánh giá.

---

## 7. API contract và transaction

### 7.1. Duyệt mới kèm đánh giá

Giữ endpoint:

```http
POST /api/assignments/{assignment_id}/approve
```

Request:

```json
{
  "criteria_group": 3,
  "quality_level": "good",
  "progress_level": "late_1",
  "note": "Nội dung đáp ứng yêu cầu nhưng hoàn thành chậm tiến độ."
}
```

Luồng bắt buộc trong một transaction:

1. Tìm assignment; 404 nếu không tồn tại.
2. Từ chối nếu assignee đã bị xóa.
3. Gọi permission check hiện hành tương đương `ensure_reviewer()`.
4. Chỉ cho phép khi `assignment.status == "submitted"`.
5. Validate catalog, group và note.
6. Đặt assignment `approved` và `completed_at = now`.
7. Tạo `AssignmentReview(action="approved", note=<evaluation note>)` để giữ dấu vết duyệt ban đầu.
8. Tạo `AssignmentEvaluation`, tự ánh xạ score và ghi snapshot.
9. Gọi `sync_document_status()` và tạo notification như hiện tại.
10. Commit đúng một lần.
11. Chỉ sau commit mới enqueue email duyệt hiện hành.

Nếu bất kỳ bước ghi DB nào lỗi thì rollback toàn bộ: assignment vẫn `submitted`, không có review và không có evaluation.

Unique constraint trên `assignment_id` là guard cuối cho hai request đồng thời. Nếu gặp race/`IntegrityError`, endpoint phải rollback và trả conflict rõ ràng; không được enqueue hai email hoặc để lại hai review.

Không sửa template email và không thêm loại email mới. Email duyệt hiện hành có thể tiếp tục nhận `note` ban đầu.

### 7.2. Thêm hồi tố hoặc sửa đánh giá

Thêm endpoint:

```http
PUT /api/assignments/{assignment_id}/evaluation
```

Request dùng `AssignmentEvaluationPayload` đầy đủ.

Quy tắc:

- Chỉ cho assignment đang `approved`.
- Permission giống quyền duyệt document.
- Nếu chưa có evaluation: tạo mới để hỗ trợ dữ liệu legacy đã approved.
- Nếu đã có: update các trường nhóm, level, score và note.
- Khi update, không đổi `evaluated_by`, `evaluated_at` hoặc snapshot.
- Luôn cập nhật `updated_by`, `updated_at`.
- Nếu hai request cùng tạo evaluation legacy, unique constraint phải ngăn bản ghi trùng; request thua race rollback và trả conflict/reload thay vì ghi đè mù.
- Không tạo thêm `AssignmentReview` khi thêm hồi tố/sửa.
- Không gửi email và không tạo notification khi sửa đánh giá.
- Không đổi bất kỳ timestamp/status workflow nào của assignment/document.

Response trả evaluation đã serialize.

### 7.3. Response evaluation

Evaluation response tối thiểu:

```json
{
  "id": "uuid",
  "assignment_id": "uuid",
  "criteria_group": 3,
  "criteria_group_label": "Nhóm 3 — Phức tạp, cần nghiên cứu và xử lý",
  "criteria_group_description": "...",
  "quality_level": "good",
  "quality_label": "Tốt",
  "quality_score": 0.90,
  "progress_level": "late_1",
  "progress_label": "Chậm lần 1",
  "progress_score": 0.75,
  "note": "...",
  "evaluated_by": "user-id-or-null",
  "evaluated_by_name": "Tên người chấm hoặc null",
  "updated_by": "user-id-or-null",
  "updated_by_name": "Tên người sửa hoặc null",
  "evaluated_at": "ISO datetime",
  "updated_at": "ISO datetime",
  "assignee_id_snapshot": "uuid",
  "assignee_name_snapshot": "Tên chuyên viên",
  "department_id_snapshot": "uuid-or-null",
  "department_name_snapshot": "Tên phòng ban hoặc null"
}
```

JSON score phải là số, UI định dạng thành `1,00`, `0,90`... Không trả label ghép điểm duy nhất; trả label và score riêng để UI có thể trình bày linh hoạt.

### 7.4. Đưa evaluation vào chi tiết văn bản

Mở rộng assignment item trong `GET /api/documents/{document_id}`:

```json
{
  "id": "assignment-id",
  "status": "approved",
  "evaluation": { "...": "..." }
}
```

Chống lộ dữ liệu:

- Nếu current user quản lý được document: trả evaluation của mọi assignment trong document.
- Nếu current user là staff: chỉ trả evaluation cho assignment có `assignee_id == current_user.id`.
- Evaluation của assignment người khác phải trả `null` hoặc bị omit nhất quán; frontend không được dựa vào việc ẩn để bảo mật.

`assignment_dict()` cần nhận context current user hoặc cờ `include_evaluation` thay vì serialize evaluation vô điều kiện.

### 7.5. Xóa document và xóa user

- `delete_document()` phải đảm bảo evaluation được xóa trước/cùng lúc xóa assignment; không để FK chặn xóa.
- FK `assignment_id ON DELETE CASCADE` là lớp bảo vệ chính; có thể explicit-delete theo convention hiện tại.
- `evaluated_by` và `updated_by` dùng `ON DELETE SET NULL` để hard-delete user không làm mất evaluation.
- Snapshot chuyên viên/phòng ban phải còn nguyên sau khi user bị xóa.
- Mở rộng test hard-delete user hiện tại để bao phủ hai FK mới và snapshot.

---

## 8. Frontend contract và UI flow

### 8.1. Types

Mở rộng `frontend/src/types.ts`:

- `CriteriaGroup = 1 | 2 | 3 | 4`.
- `QualityLevel` theo quality code đã khóa.
- `ProgressLevel` theo progress code đã khóa.
- `AssignmentEvaluation` theo response contract.
- `Assignment.evaluation?: AssignmentEvaluation | null`.

### 8.2. Catalog frontend

Tạo file đề xuất:

```text
frontend/src/evaluationOptions.ts
```

Export ba danh mục typed:

- `CRITERIA_GROUP_OPTIONS` gồm value, label ngắn, description.
- `QUALITY_OPTIONS` gồm value, label, score.
- `PROGRESS_OPTIONS` gồm value, label, score.

Frontend catalog phải khớp backend catalog. Không dùng option chỉ có số như `0.9`.

### 8.3. Modal duyệt và đánh giá

Tách UI đánh giá khỏi `DetailModal.tsx` để tránh tiếp tục phình file. File đề xuất:

```text
frontend/src/components/AssignmentEvaluation.tsx
```

Có thể export:

- `AssignmentEvaluationModal` cho ba mode: `approve`, `create`, `edit`.
- `AssignmentEvaluationPanel` để hiển thị kết quả trong assignment card.

Modal `approve` hiển thị:

- Tên chuyên viên.
- Tên/số hiệu văn bản.
- Hạn xử lý và thời điểm nộp.
- Dòng tham khảo “Nộp đúng hạn” hoặc “Nộp trễ N ngày”, tính bằng `submitted_at` so với `due_at`; không tự chọn điểm.
- Select Nhóm chỉ tiêu.
- Mô tả đầy đủ của nhóm đang chọn ngay dưới select.
- Select Chất lượng với option dạng `Tốt — 0,90`.
- Select Tiến độ với option dạng `Chậm lần 1 — 0,75`.
- Textarea “Nhận xét đánh giá” bắt buộc.
- Nút `Duyệt và lưu đánh giá`.

Không đặt default ngầm là `0.90`. Mỗi select phải có placeholder và người duyệt phải chọn rõ ràng.

### 8.4. Luồng trả về

- Giữ nút `Trả về` và modal lý do trả về hiện hành.
- Không hiển thị trường đánh giá trong modal trả về.
- Gọi endpoint `return` như hiện tại với note bắt buộc.
- Sau khi trả về, assignment không có evaluation mới.

### 8.5. Hiển thị trong assignment card

Khi có evaluation, hiển thị một panel rõ ràng nhưng gọn:

- `Nhóm 3 — Phức tạp, cần nghiên cứu và xử lý`.
- `Chất lượng: Tốt — 0,90`.
- `Tiến độ: Chậm lần 1 — 0,75`.
- Nhận xét.
- Người chấm và thời gian chấm.
- Nếu `updated_at` khác thời điểm tạo: người cập nhật gần nhất và thời gian cập nhật.

Không chỉ hiển thị số. Label nghiệp vụ là bắt buộc.

### 8.6. Thêm hồi tố và chỉnh sửa

- Assignment `approved` chưa có evaluation:
  - Manager/superadmin thấy badge `Chưa đánh giá` và nút `Thêm đánh giá`.
  - Staff chỉ thấy trạng thái chưa có đánh giá, không có nút thao tác.
- Assignment `approved` đã có evaluation:
  - Manager/superadmin thấy nút `Sửa đánh giá`.
  - Staff sở hữu assignment xem read-only.
- Mode `create`/`edit` gọi `PUT /assignments/{id}/evaluation`.
- Mode `edit` prefill các giá trị hiện tại.
- Save thành công phải reload detail; lỗi giữ modal và dữ liệu người dùng vừa nhập.

### 8.7. UX và accessibility

- Dùng `SystemModal`, class/button/form hiện có; không thêm UI library.
- Label form liên kết với input/select.
- Có trạng thái saving và disable submit để tránh double-click.
- Error backend được hiển thị trong modal bằng `errorMessage()`.
- Không dựa vào màu duy nhất để phân biệt mức đánh giá.
- Không chỉnh sửa Dashboard, KPI sidebar hoặc màn thống kê.

---

## 9. Task breakdown cho AI Agent

### Task 0 — Baseline và branch

1. Chạy `git status --short --branch`.
2. Xác nhận commit `3c6ec62...` là tổ tiên của `HEAD`.
3. Xác nhận mọi thay đổi sau baseline chỉ là tài liệu plan đã được root chấp nhận.
4. Tạo branch `codex/phase1-product-evaluation` nếu chưa có.
5. Không reset, không xóa `old/`, không sửa dữ liệu runtime.

### Task 1 — Catalog, model và migration

1. Tạo `evaluation_utils.py` với catalog và Decimal mapping.
2. Thêm model/relationship `AssignmentEvaluation`.
3. Tạo migration `0005_assignment_evaluations.py` với constraint/index/FK đã mô tả.
4. Chạy compile và kiểm tra Alembic chỉ có một head.

### Task 2 — Schemas và API transaction

1. Tách schema approve/return.
2. Bắt buộc evaluation payload khi approve.
3. Tạo evaluation cùng review/status trong một transaction.
4. Thêm endpoint PUT để create legacy/update.
5. Giữ notification/email approve hiện hành sau commit.

### Task 3 — Serialization, visibility và lifecycle

1. Đưa evaluation vào assignment detail với permission-aware serialization.
2. Không lộ evaluation của staff khác.
3. Bảo đảm document deletion xóa evaluation.
4. Bảo đảm hard-delete user set null evaluator/updater nhưng giữ snapshot.

### Task 4 — Frontend types và catalog

1. Thêm types.
2. Thêm typed options.
3. Định dạng điểm theo `vi-VN` với hai chữ số thập phân.

### Task 5 — Frontend approve/create/edit/display

1. Tách component đánh giá.
2. Nối modal approve bắt buộc đánh giá.
3. Giữ return flow độc lập.
4. Thêm panel hiển thị.
5. Thêm create/edit cho approved assignment.
6. Reload detail và xử lý lỗi/saving.

### Task 6 — Automated tests

1. Thêm test backend tập trung cho evaluation.
2. Mở rộng test user deletion/migration.
3. Chạy full backend suite, compile và frontend build.

### Task 7 — Manual smoke và handoff

1. Nếu có môi trường UI local, chạy smoke theo checklist bên dưới.
2. Nếu không chạy được, ghi rõ `NOT RUN`; không suy luận PASS từ build.
3. Để thay đổi unstaged/uncommitted cho root review.
4. Báo cáo file thay đổi, lệnh test, kết quả, phần chưa chạy và rủi ro còn lại.

---

## 10. Test plan bắt buộc

Tạo file đề xuất:

```text
backend/tests/test_assignment_evaluations.py
```

### 10.1. Catalog và validation

- Mỗi quality code ánh xạ đúng label và Decimal score.
- Mỗi progress code ánh xạ đúng label và Decimal score.
- Progress không chấp nhận `completed` hoặc mức `0.80`.
- Group 0/5 bị từ chối.
- Level không tồn tại bị từ chối.
- Note rỗng hoặc chỉ whitespace bị từ chối.
- Payload không có trường score; client không thể ghi score tùy ý.

### 10.2. Approve atomic

- Manager đúng phòng duyệt assignment `submitted` với payload hợp lệ:
  - assignment thành `approved`;
  - `completed_at` được set;
  - đúng một `AssignmentReview` được tạo;
  - đúng một `AssignmentEvaluation` được tạo;
  - score/label/snapshot đúng;
  - document status được đồng bộ.
- Superadmin duyệt được assignment mọi phòng.
- Staff bị 403.
- Manager khác phòng bị 403.
- Assignment không ở `submitted` bị 400 và không tạo evaluation.
- Invalid payload không thay đổi assignment, không tạo review/evaluation.
- Không thể sinh hai evaluation cho một assignment.

### 10.3. Return

- Return assignment `submitted` với lý do hợp lệ chuyển sang `returned`.
- Return không tạo evaluation.
- Return note whitespace bị từ chối.

### 10.4. Legacy create và edit

- PUT trên assignment `approved` chưa có evaluation tạo mới thành công.
- PUT trên evaluation hiện có giữ nguyên `id`, `evaluated_by`, `evaluated_at` và snapshot.
- PUT cập nhật level/score/note, `updated_by`, `updated_at`.
- PUT không đổi assignment/document status hoặc các workflow timestamp.
- PUT trên assignment chưa approved bị 400.
- Staff PUT bị 403; manager khác phòng bị 403.

### 10.5. Visibility

- Manager/superadmin nhận evaluation của mọi assignment trong document thuộc quyền.
- Staff nhận evaluation của assignment mình.
- Staff không nhận nội dung evaluation của assignment người khác trong cùng document.
- Assignment chưa có evaluation trả `null` nhất quán.

### 10.6. Delete và dữ liệu lịch sử

- Xóa document không bị FK error và không còn evaluation liên quan.
- Hard-delete assignee không xóa evaluation; assignee FK trên assignment có thể null nhưng snapshot evaluation còn nguyên.
- Hard-delete evaluator/updater set hai FK về null và không xóa evaluation.
- Mở rộng `test_user_delete.py` và migration inspection cho các FK mới.

### 10.7. Frontend gate

Repo chưa có test runner frontend riêng; Phase 1 bắt buộc:

- `npm run build` thành công.
- TypeScript không có lỗi.
- Không thêm dependency chỉ để dựng modal/form đơn giản.

---

## 11. Manual smoke checklist

Chạy bằng ít nhất một manager, hai staff cùng phòng và một superadmin nếu môi trường cho phép.

1. Staff A nộp assignment; manager duyệt và bắt buộc chọn đủ bốn nội dung.
2. Select hiển thị label kèm điểm, không chỉ hiện `0.9`.
3. Nhóm đang chọn hiển thị mô tả đầy đủ.
4. Duyệt thành công hiển thị evaluation ngay trong assignment card.
5. Return một assignment khác không tạo evaluation.
6. Manager sửa evaluation; status/timestamp workflow không đổi.
7. Staff A thấy evaluation của mình.
8. Staff B không thấy evaluation của Staff A.
9. Document có hai assignee giữ hai evaluation độc lập.
10. Assignment approved cũ chưa có evaluation hiển thị `Chưa đánh giá`; manager thêm được.
11. Manager khác phòng không thể gọi API sửa bằng cách nhập URL thủ công.
12. Refresh trang vẫn hiển thị đúng label, score, note và metadata.

Nếu không chạy browser/manual smoke, báo cáo `NOT RUN` từng nhóm liên quan.

---

## 12. Expected file whitelist

Các file dự kiến được phép thay đổi/tạo:

```text
backend/alembic/versions/0005_assignment_evaluations.py
backend/app/models.py
backend/app/schemas.py
backend/app/evaluation_utils.py
backend/app/api/assignments.py
backend/app/api/documents.py
backend/tests/test_assignment_evaluations.py
backend/tests/test_user_delete.py
frontend/src/types.ts
frontend/src/evaluationOptions.ts
frontend/src/components/AssignmentEvaluation.tsx
frontend/src/components/DetailModal.tsx
```

`frontend/src/labels.ts` chỉ được sửa nếu Agent chọn tái sử dụng pattern label hiện có và không trùng catalog. `frontend/src/styles.css` chỉ được sửa khi class hiện có thật sự không đủ; ưu tiên utility/class hiện tại.

Ngoài whitelist phải giải thích trước khi sửa. Đặc biệt không được tự ý sửa:

```text
backend/app/api/kpi.py
backend/app/kpi_utils.py
backend/app/api/dashboard.py
backend/app/reminders.py
backend/app/core/email.py
frontend/src/components/Kpi*.tsx
frontend/src/components/Dashboard.tsx
frontend/src/components/ExportModal.tsx
docker-compose.yml
.env*
old/**
```

---

## 13. Implementation gates

Chạy từ đúng thư mục:

```powershell
cd backend
python -m compileall app
python -m pytest -q -p no:cacheprovider
alembic heads
```

Kỳ vọng:

- Compile PASS.
- Full pytest PASS; test PostgreSQL được phép `SKIPPED` nếu không có `TEST_POSTGRES_URL`, nhưng phải báo rõ.
- Alembic có đúng một head là `0005_assignment_evaluations`.

Frontend:

```powershell
cd frontend
npm run build
```

Git hygiene:

```powershell
git diff --check
git status --short
git diff --stat
```

Trước root review, AI Agent không được stage, commit hoặc push. Không chạy migration trên database khách hàng/production. Nếu chỉ chạy `Base.metadata.create_all` hoặc SQLite unit test thì không được báo migration PostgreSQL đã PASS.

---

## 14. Acceptance criteria cuối Phase 1

Phase 1 chỉ được đề nghị ACCEPT khi toàn bộ điều sau đúng:

- [ ] Mỗi assignment tối đa một evaluation.
- [ ] Approve mới bắt buộc evaluation và ghi atomic.
- [ ] Return không tạo evaluation.
- [ ] Có thể thêm evaluation cho approved legacy assignment.
- [ ] Có thể sửa evaluation mà không đổi workflow.
- [ ] Nhóm chỉ phân loại, không có công thức/hệ số.
- [ ] Quality/progress độc lập và ánh xạ đúng điểm.
- [ ] Mọi select hiển thị label nghiệp vụ kèm điểm.
- [ ] Mô tả Nhóm 1–4 hiển thị rõ.
- [ ] Nhận xét bắt buộc và được trim.
- [ ] Manager bị giới hạn theo phòng ban; superadmin toàn hệ thống.
- [ ] Staff chỉ thấy evaluation của mình.
- [ ] Snapshot còn sau hard-delete user.
- [ ] Delete document không để orphan/FK error.
- [ ] Không có thống kê, tổng điểm, KPI hoặc Excel mới.
- [ ] Không thay đổi email template/reminder/dashboard.
- [ ] Backend full test, compile và frontend build đạt.
- [ ] Manual checks được ghi PASS hoặc `NOT RUN` trung thực.
- [ ] Diff chỉ nằm trong whitelist hoặc có giải thích được root chấp nhận.

---

## 15. Stop conditions

AI Agent phải dừng và báo root nếu gặp một trong các trường hợp:

- `HEAD` không còn chứa baseline `3c6ec62...` hoặc source đã có thay đổi chồng lấn chưa rõ chủ sở hữu.
- Alembic có migration mới sau `0004` mà plan chưa biết.
- Muốn thay đổi code/label/score đã khóa.
- Muốn gắn evaluation vào `Document` thay vì `DocumentAssignment`.
- Muốn thêm thống kê, công thức, KPI, email hoặc dependency mới.
- Không thể bảo đảm atomic approve + evaluation.
- Phải xóa/ghi dữ liệu database để test.
- Phát hiện staff có thể đọc evaluation người khác qua API.
- Test hiện hành fail trước thay đổi và không xác định được baseline.

Không tự reset, không xóa thay đổi của người dùng và không mở rộng scope để “tiện làm luôn”.

---

## 16. Handoff bắt buộc từ AI Agent triển khai

Khi hoàn tất, Agent trả về:

1. Tóm tắt nghiệp vụ đã triển khai.
2. Danh sách chính xác file tạo/sửa.
3. Migration revision/head.
4. Lệnh test đã chạy và kết quả số test pass/skip/fail.
5. Kết quả frontend build.
6. Manual smoke: PASS hoặc `NOT RUN` theo từng nhóm.
7. Các deviation so với plan, nếu có.
8. `git status --short` và `git diff --stat`.
9. Xác nhận chưa stage/commit/push.

Root sẽ review diff và chỉ root review mới quyết định ACCEPT, yêu cầu revision hoặc commit.

---

## 17. Prompt ngắn để giao AI Agent khác

```text
Bạn triển khai Phase 1 đánh giá sản phẩm đầu ra trong repo
D:\Personal\document-flow-management.

Đọc toàn bộ file PLAN_PHASE_1_DANH_GIA_SAN_PHAM.md trước khi sửa code.
Tài liệu đó là source of truth của phase. Bám đúng baseline, phạm vi,
API/data contract, file whitelist, test plan, acceptance criteria và stop
conditions. Không làm thống kê, công thức tổng, KPI, email, dashboard hoặc
Excel. Không đọc/khôi phục old/. Không stage, commit hoặc push.

Sau khi làm xong, chạy toàn bộ gate trong plan và gửi handoff đúng mục 16.
Nếu gặp stop condition, dừng và báo thay vì tự mở rộng scope.
```
