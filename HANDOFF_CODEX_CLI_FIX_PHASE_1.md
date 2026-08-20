# HANDOFF CHO CODEX CLI — REVIEW VÀ HOÀN THIỆN PHASE 1

> **Trạng thái 20/08/2026:** Các finding trong handoff này đã được xử lý và xác minh. File được giữ lại làm dấu vết review; kết quả cuối xem tại `BAO_CAO_TRIEN_KHAI_PHASE_1.md`.

## 1. Nhiệm vụ

Bạn đang làm việc trong repo:

```text
D:\Personal\document-flow-management
```

Hãy review, sửa và kiểm chứng Phase 1 "Đánh giá sản phẩm đầu ra khi duyệt văn bản" dựa trên:

```text
PLAN_PHASE_1_DANH_GIA_SAN_PHAM.md
BAO_CAO_TRIEN_KHAI_PHASE_1.md
HANDOFF_CODEX_CLI_FIX_PHASE_1.md
```

Source code hiện tại và `PLAN_PHASE_1_DANH_GIA_SAN_PHAM.md` là nguồn sự thật. Không dùng tài liệu trong `old/` hoặc `PLAN.md` để thay đổi các quyết định đã khóa của Phase 1.

Môi trường đích là:

```text
PostgreSQL local trong Docker
SQLAlchemy + Alembic
Local JWT authentication
Local file storage
Không dùng Supabase
Không dùng SQLite ở runtime
```

## 2. Trạng thái worktree cần bảo toàn

- Branch hiện tại: `codex/phase1-product-evaluation`.
- Baseline `3c6ec62d5a8a02bf7dfa5fbead16a2c113038988` đã được xác nhận là tổ tiên của `HEAD`.
- Worktree đang có thay đổi unstaged/uncommitted của Phase 1.
- Không reset, restore, xóa hoặc ghi đè thay đổi hiện có.
- Không stage, commit hoặc push nếu người dùng chưa yêu cầu rõ.
- Trước khi sửa, chạy `git status --short --branch` và đọc toàn bộ plan.

## 3. Kết quả review độc lập hiện có

Phần triển khai cốt lõi nhìn chung đúng hướng:

- Evaluation gắn 1-to-1 với `DocumentAssignment`.
- Approve tạo review, evaluation, cập nhật workflow và notification trong một lần commit.
- Return không tạo evaluation.
- Có endpoint thêm hồi tố/chỉnh sửa evaluation.
- Có snapshot chuyên viên/phòng ban.
- FK evaluator/updater dùng `ON DELETE SET NULL`; assignment dùng `ON DELETE CASCADE`.
- Backend có kiểm tra quyền manager/superadmin/staff.
- Frontend build thành công.

Các gate đã chạy lại:

```text
Python compile: PASS
Alembic heads: 0005_assignment_evaluations (một head)
Pytest: 15 passed, 1 skipped
Frontend npm run build: PASS
PostgreSQL offline SQL generation cho migration 0004 -> 0005: PASS
PostgreSQL live migration: NOT RUN
Manual UI smoke: NOT RUN
```

Docker Desktop và cổng PostgreSQL 5432 không chạy tại thời điểm review, nên chưa được phép tuyên bố migration PostgreSQL thật đã PASS.

## 4. Các vấn đề bắt buộc xử lý

### 4.1. Sửa fixture làm hỏng kiểm thử PostgreSQL

File:

```text
backend/tests/conftest.py
backend/tests/test_user_delete.py
```

Hiện tại listener được đăng ký trên toàn bộ class `Engine`:

```python
@event.listens_for(Engine, "connect")
def set_sqlite_pragma(...):
    cursor.execute("PRAGMA foreign_keys=ON")
```

Listener này áp dụng cả cho PostgreSQL engine. Khi `TEST_POSTGRES_URL` hợp lệ, kết nối PostgreSQL có thể bị chạy câu lệnh SQLite `PRAGMA`, phát sinh lỗi, sau đó bị bắt và biến thành `is_postgres_available = False`. Kết quả là test migration PostgreSQL có thể bị skip sai.

Yêu cầu:

- Chỉ gắn listener PRAGMA vào đúng SQLite test engine instance, hoặc kiểm tra dialect/DBAPI an toàn trước khi chạy PRAGMA.
- Bảo đảm `TEST_POSTGRES_URL` hợp lệ thực sự làm test PostgreSQL chạy thay vì bị skip.
- Không làm test suite kết nối vào database production.

### 4.2. Bổ sung test còn thiếu so với plan

File chính:

```text
backend/tests/test_assignment_evaluations.py
backend/tests/test_user_delete.py
```

Bổ sung test cho ít nhất các trường hợp:

1. Lỗi DB xảy ra trong approve phải rollback toàn bộ: assignment vẫn `submitted`, không có review, evaluation hoặc notification.
2. Hai request tạo evaluation/approve đồng thời hoặc tình huống duplicate phải không tạo hai evaluation; request thua trả `409` và không để dữ liệu dở dang.
3. Staff gọi `PUT /assignments/{id}/evaluation` bị `403`.
4. Manager phòng khác gọi PUT bị `403`.
5. Superadmin xem được evaluation đúng phạm vi toàn hệ thống.
6. Edit evaluation giữ nguyên:
   - `id`;
   - `evaluated_by`;
   - `evaluated_at`;
   - snapshot chuyên viên/phòng ban;
   - assignment `status`, `submitted_at`, `completed_at`;
   - document status và workflow timestamps.
7. Edit chỉ cập nhật dữ liệu evaluation, `updated_by` và `updated_at`.
8. Invalid level/note/extra field không làm thay đổi workflow.

Không được mô tả test là bao phủ đầy đủ nếu các case bắt buộc vẫn chưa có.

### 4.3. Không hiển thị sai "Chưa có đánh giá" cho assignment của đồng nghiệp

File:

```text
frontend/src/components/DetailModal.tsx
```

Backend cố ý trả `evaluation: null` cho staff khi assignment thuộc người khác. Frontend hiện diễn giải mọi evaluation `null` trên assignment approved thành "Chưa có đánh giá". Điều này sai vì evaluation có thể tồn tại nhưng người đang đăng nhập không có quyền xem.

Yêu cầu:

- Với staff, chỉ hiển thị trạng thái/panel evaluation cho assignment của chính họ.
- Không tuyên bố "Chưa có đánh giá" đối với assignment của người khác khi backend đã ẩn evaluation.
- Manager/superadmin vẫn thấy "Chưa đánh giá" và nút thêm hồi tố đúng quyền.
- Bảo mật vẫn phải được giữ ở backend; frontend chỉ sửa cách trình bày.

### 4.4. Giữ modal và dữ liệu nếu reload thất bại

File:

```text
frontend/src/components/AssignmentEvaluation.tsx
```

Hiện tại success path gọi:

```typescript
onClose();
await onDone();
```

Nếu reload detail thất bại, modal đã đóng và error/data nhập bị mất.

Yêu cầu:

- Chỉ đóng modal sau khi API save và reload detail đều thành công; hoặc triển khai cơ chế tương đương bảo đảm lỗi reload vẫn được hiển thị và dữ liệu nhập không mất.
- Giữ trạng thái saving và chặn double submit.
- Không đóng modal ngoài ý muốn trong lúc request đang chạy.

### 4.5. Trim note trước khi áp dụng giới hạn 4.000 ký tự

File:

```text
backend/app/schemas.py
backend/app/evaluation_utils.py
```

Schema hiện dùng `Field(min_length=1, max_length=4000)` trên chuỗi thô. Ví dụ một note có đúng 4.000 ký tự nội dung và một khoảng trắng ở đầu/cuối bị từ chối trước khi `clean_note()` được gọi, trái yêu cầu kiểm tra sau trim.

Yêu cầu:

- Chuẩn hóa `strip()` trước khi kiểm tra rỗng và độ dài.
- Áp dụng nhất quán cho approve, PUT evaluation và return.
- Return nên trả thông báo lỗi phù hợp với "lý do trả về", không dùng thông báo "nhận xét đánh giá".
- Extra field vẫn phải bị `422`.

### 4.6. Loại bỏ unique index/constraint trùng lặp

File:

```text
backend/alembic/versions/0005_assignment_evaluations.py
backend/app/models.py
```

Migration hiện vừa tạo `UNIQUE (assignment_id)` từ `unique=True`, vừa tạo thêm:

```python
op.create_index(
    "ix_assignment_evaluations_assignment_id",
    "assignment_evaluations",
    ["assignment_id"],
    unique=True,
)
```

PostgreSQL vì vậy có hai cơ chế unique/index tương đương trên cùng cột.

Yêu cầu:

- Chỉ giữ một unique constraint hoặc một unique index phù hợp convention của repo và model SQLAlchemy.
- Bảo đảm mỗi assignment vẫn có tối đa một evaluation.
- `downgrade()` phải khớp chính xác với `upgrade()`.
- Migration này đang uncommitted; không tạo migration vá tiếp theo nếu có thể sửa sạch revision `0005` hiện tại và nó chưa được áp dụng vào môi trường cần bảo toàn lịch sử. Trước khi quyết định, kiểm tra trạng thái database mục tiêu.

## 5. Review lại các điểm backend quan trọng

Sau khi sửa các lỗi trên, kiểm tra lại bằng code và test:

- Approve chỉ cho assignment `submitted`.
- Validate toàn bộ payload trước khi thay đổi workflow.
- Một transaction duy nhất chứa status, review, evaluation, document sync và notification.
- Chỉ enqueue email sau commit thành công.
- `IntegrityError` phải rollback và trả conflict phù hợp; không che giấu tùy tiện mọi lỗi DB không liên quan.
- PUT chỉ cho assignment `approved` và không tạo review/email/notification mới.
- Staff không đọc được nội dung evaluation của assignment người khác qua API.
- Hard-delete user không làm mất evaluation và không làm mất snapshot.
- Xóa document không để orphan hoặc FK error.
- Catalog backend/frontend khớp tuyệt đối; tiến độ không có mức `0.80`.
- Không thêm tổng điểm, hệ số, KPI, thống kê, Excel, email template hoặc dashboard.

## 6. Kiểm chứng PostgreSQL local

Không chạy migration trên database production/khách hàng khi chưa có backup và chưa được cho phép.

Nếu Docker/local PostgreSQL khả dụng, ưu tiên tạo database test riêng hoặc database/container dùng một lần, rồi:

1. Chạy upgrade từ `0004_allow_user_deletion` lên `0005_assignment_evaluations`.
2. Kiểm tra bảng, cột, nullability, 5 check constraints, FK actions và index/unique.
3. Chạy downgrade về `0004`, rồi upgrade lại `0005`.
4. Chạy test với `TEST_POSTGRES_URL` và xác nhận test migration thực sự RUN, không skip.
5. Không xóa hoặc ghi đè database nghiệp vụ hiện tại.

Nếu PostgreSQL không khả dụng, ghi trung thực `NOT RUN`; offline SQL không được báo thành live migration PASS.

## 7. Các gate bắt buộc

Backend, chạy từ `backend`:

```powershell
python -m compileall app
python -m pytest -q -p no:cacheprovider
alembic heads
```

Frontend, chạy từ `frontend`:

```powershell
npm run build
```

Repo root:

```powershell
git diff --check
git status --short
git diff --stat
```

Nếu có PostgreSQL test riêng:

```powershell
$env:TEST_POSTGRES_URL="postgresql+psycopg://.../document_flow_phase1_test"
python -m pytest tests/test_user_delete.py -q -p no:cacheprovider
```

Không ghi password thật vào source, báo cáo hoặc commit.

## 8. Manual smoke UI

Nếu có thể chạy local app, thực hiện đầy đủ checklist mục 11 trong `PLAN_PHASE_1_DANH_GIA_SAN_PHAM.md`, đặc biệt:

- Approve bắt buộc đủ bốn nội dung.
- Return không tạo evaluation.
- Manager sửa evaluation không đổi workflow.
- Staff A thấy evaluation của mình.
- Staff B không thấy và cũng không bị hiển thị sai evaluation của Staff A là "Chưa đánh giá".
- Manager phòng khác không thể thao tác qua API trực tiếp.
- Refresh vẫn hiển thị đúng label, score, note và metadata.

Nếu không chạy được, ghi `NOT RUN`; không suy luận PASS từ frontend build hoặc pytest.

## 9. Handoff cuối cùng

Khi hoàn tất, báo cáo:

1. Findings đã sửa, kèm file liên quan.
2. Findings còn lại hoặc quyết định không sửa và lý do.
3. Danh sách file tạo/sửa chính xác.
4. Migration revision/head và kết quả PostgreSQL live hoặc `NOT RUN`.
5. Từng lệnh test/build đã chạy cùng số pass/skip/fail.
6. Manual smoke PASS/FAIL/NOT RUN.
7. `git status --short`, `git diff --stat`, `git diff --check`.
8. Xác nhận không reset, không stage, không commit và không push nếu chưa được yêu cầu.

Chỉ đề nghị ACCEPT khi không còn lỗi mức cao/trung bình, test PostgreSQL không bị skip sai, các gate tự động PASS và mọi phần chưa kiểm chứng được ghi trung thực.
