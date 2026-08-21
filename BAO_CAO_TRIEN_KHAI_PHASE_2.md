# BÁO CÁO TRIỂN KHAI PHASE 2 — THỐNG KÊ ĐÁNH GIÁ SẢN PHẨM

## 1. Kết quả triển khai

Phase 2 đã hoàn thiện phạm vi thống kê read-only dựa trên dữ liệu Phase 1:

- Endpoint `GET /api/evaluation-statistics` với 7 nhóm bộ lọc và phân trang.
- Scope backend theo `superadmin`, `manager`, `staff` trước khi tổng hợp dữ liệu.
- Thống kê tổng số sản phẩm, trung bình chất lượng và trung bình tiến độ độc lập.
- Phân bố đầy đủ theo nhóm chỉ tiêu, mức chất lượng và mức tiến độ.
- Danh sách chi tiết sử dụng snapshot chuyên viên/phòng ban và cho phép mở văn bản.
- Màn `Thống kê đánh giá` dùng chung cho cả ba vai trò, tự ẩn bộ lọc vượt quyền.
- Không thêm migration, điểm tổng, KPI, email, notification hoặc thao tác ghi dữ liệu.

## 2. File tạo/sửa

| File | Hành động | Nội dung |
|---|---|---|
| `backend/app/api/evaluation_statistics.py` | Mới | Query, scope quyền, filter, summary, distribution và pagination. |
| `backend/app/main.py` | Sửa | Đăng ký router thống kê đánh giá. |
| `backend/scripts/seed_evaluation_statistics_demo.py` | Mới | Seed local có xác nhận, chạy lại an toàn và không xóa dữ liệu hiện có. |
| `backend/tests/test_evaluation_statistics.py` | Mới | Test summary/filter/pagination và chống lộ dữ liệu theo vai trò. |
| `frontend/src/components/EvaluationStatistics.tsx` | Mới | Bộ lọc, thẻ tóm tắt, phân bố và bảng chi tiết. |
| `frontend/src/types.ts` | Sửa | Contract TypeScript cho API và view mới. |
| `frontend/src/App.tsx` | Sửa | Gắn màn thống kê vào app shell. |
| `frontend/src/components/Sidebar.tsx` | Sửa | Thêm điều hướng cho admin/manager/staff. |
| `PLAN_PHASE_2_THONG_KE_DANH_GIA.md` | Mới | Khóa phạm vi và acceptance criteria Phase 2. |

## 3. Automated gates

### Backend compile

```text
python -m compileall app
PASS
```

### Pytest toàn bộ

```text
python -m pytest -q -p no:cacheprovider
23 passed, 1 skipped in 10.19s
```

- Test Phase 2 riêng: `3 passed`.
- Một test PostgreSQL live bị skip trong suite SQLite mặc định; test migration PostgreSQL đã PASS ở Phase 1 và Phase 2 không thay đổi migration.

### Alembic

```text
alembic heads
0005_assignment_evaluations (head)
```

- Không có migration Phase 2.

### Frontend

```text
npm run build
PASS — 2167 modules transformed, 0 TypeScript errors
```

- Vite còn cảnh báo bundle lớn hơn 500 kB đã có từ baseline; không chặn build.

## 4. Docker local và dữ liệu demo

### Docker runtime

```text
docker compose build backend frontend
PASS — backend và frontend image được build từ code Phase 2

docker compose up -d postgres backend frontend
PASS — PostgreSQL và backend healthy, frontend đang phục vụ tại http://localhost/

docker compose exec -T backend alembic upgrade head
PASS — schema ở 0005_assignment_evaluations (head)

GET http://localhost/api/health
200 OK
```

Volume PostgreSQL được giữ nguyên; không chạy `docker compose down -v` và không gọi `scripts/seed_demo.py` vì script cũ có hành vi reset schema.

### Seed Phase 2

```text
docker compose exec -T -e ALLOW_PHASE2_DEMO_SEED=true backend python scripts/seed_evaluation_statistics_demo.py --confirm SEED_PHASE2_LOCAL
```

- Seed chỉ bổ sung/cập nhật dữ liệu có mã `demo.phase2.*` và `DEMO-TK-*`.
- Chạy liên tiếp hai lần vẫn giữ đúng 5 tài khoản và 6 đánh giá demo, không nhân bản.
- Dữ liệu Phase 1 đang có trong local DB không bị xóa.

Tài khoản kiểm tra, dùng chung mật khẩu `Phase2Demo@2026`:

| Vai trò | Email |
|---|---|
| Superadmin | `demo.phase2.admin@example.com` |
| Manager Vận hành | `demo.phase2.manager.ops@example.com` |
| Manager Tài chính | `demo.phase2.manager.finance@example.com` |
| Staff Vận hành | `demo.phase2.staff.ops@example.com` |
| Staff Tài chính | `demo.phase2.staff.finance@example.com` |

## 5. Manual smoke

- Trang đăng nhập tại `http://localhost/`: PASS.
- Form email, mật khẩu, CAPTCHA và nút đăng nhập: PASS.
- Đăng nhập superadmin `demo.phase2.admin@example.com`: PASS.
  - Thấy đủ 6 đánh giá của hai phòng ban; tổng hợp trung bình chất lượng `0,81` và tiến độ `0,57`.
  - Có bộ lọc phòng ban và chuyên viên.
  - Lọc kết hợp phòng Vận hành + chuyên viên Vận hành + nhóm 2 + chất lượng Tốt + tiến độ Tốt trả đúng 1 dòng, đồng thời cập nhật summary và distribution.
  - Nút `Xem` mở đúng chi tiết văn bản và hiển thị đánh giá tương ứng.
- Đăng nhập manager `demo.phase2.manager.ops@example.com`: PASS.
  - Chỉ thấy 3 đánh giá của phòng Vận hành.
  - Không có bộ lọc phòng ban; danh sách chuyên viên chỉ có nhân viên thuộc phòng đang quản lý.
  - Không xuất hiện dữ liệu hoặc tên văn bản demo của phòng Tài chính.
- Đăng nhập staff `demo.phase2.staff.ops@example.com`: PASS.
  - Chỉ thấy 3 đánh giá của chính tài khoản này.
  - Không có bộ lọc phòng ban hoặc chuyên viên.
  - Lọc nhóm 1 + chất lượng Xuất sắc + tiến độ Xuất sắc trả đúng 1 dòng và cập nhật các số tổng hợp.
- Console trình duyệt trong luồng kiểm tra: không có error/warning.
- Bộ lọc ngày trên backend: PASS bằng automated test; thao tác native date picker bằng trình duyệt tự động: `NOT RUN` do công cụ không giữ ổn định giá trị `type=date`.
- Phân trang: PASS bằng automated test; manual UI `NOT RUN` vì seed tối thiểu có 6 dòng, chưa vượt page size 20.

## 6. Trạng thái bàn giao

- Automated gates: PASS.
- Migration: không thay đổi.
- Docker local và dữ liệu demo: READY.
- Manual UI đăng nhập, phân quyền, summary, distribution, filter select và mở chi tiết: PASS.
- Manual native date picker và pagination: NOT RUN; đã có automated coverage PASS.
- Source Phase 2 đang ở branch `codex/phase2-evaluation-statistics`, chưa commit/push để người dùng review trước.
