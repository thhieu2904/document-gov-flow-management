# Trang xem báo cáo chỉ tiêu

Trang một link, mật khẩu dùng chung, dữ liệu chỉ đọc. Cloudflare Worker phục vụ giao diện và API; Workers KV giữ bản báo cáo cuối cùng khi server nội bộ tắt.

## Dữ liệu và lịch cập nhật

- Worker gọi `https://vanbanxalongphu.shop/api/kpi/public-report-snapshot` mỗi giờ vào phút 50 (`50 * * * *` theo UTC; phút 50 cũng là phút 50 ở Việt Nam).
- Người đã nhập mật khẩu có thể bấm **Cập nhật ngay** trên trang để Worker gọi nguồn và lưu lại bản mới.
- Nếu nguồn tắt hoặc trả dữ liệu lỗi, KV giữ bản gần nhất. Trang ghi rõ thời điểm bản đó được lấy.
- Snapshot gồm các kỳ tháng đang có, số lượng theo trạng thái, số/tên/mô tả/%/ghi chú của các chỉ tiêu đang hiển thị trong app. Không có tài khoản người dùng, JWT hay văn bản.
- KV cập nhật theo vùng; người bấm nút nhận bản mới ngay trong phản hồi, người khác có thể còn thấy bản cũ trong khoảng thời gian đồng bộ của KV.

## Cấu hình trước triển khai

1. Ở server nội bộ, đặt `PUBLIC_REPORT_SOURCE_TOKEN` trong `.env` của Docker. Dùng chuỗi ngẫu nhiên dài, giữ kín. Backend chỉ trả snapshot khi Worker gửi đúng khóa này. Sau đó build/restart riêng backend.
2. Trong `public-report`, chạy `npm ci`, rồi đăng nhập Cloudflare bằng `npx wrangler login`.
3. Tạo file `public-report/.env.production` chỉ trên máy triển khai, gồm ba dòng `VIEW_PASSWORD=...`, `SESSION_SECRET=...`, `SOURCE_TOKEN=...`. `SOURCE_TOKEN` phải trùng `PUBLIC_REPORT_SOURCE_TOKEN` ở server. File này đã được Git bỏ qua; không gửi nội dung file qua tin nhắn. `SESSION_SECRET` nên là chuỗi ngẫu nhiên dài.
4. Triển khai lần đầu bằng `npx wrangler deploy --secrets-file .env.production` trong thư mục `public-report`. Lệnh này đưa mã và ba secret lên cùng một lần; Wrangler sẽ tạo KV namespace cho binding `REPORT_KV`. Các lần cập nhật mã sau có thể dùng `npm run deploy`. Kiểm tra URL `*.workers.dev`, mật khẩu, các kỳ tháng, nút cập nhật khi server bật và bản lưu khi server tắt.
5. Khi đã kiểm tra xong, gắn Worker vào `baocao.vanbanxalongphu.shop` qua **Workers & Pages → Worker → Settings → Domains & Routes → Add → Custom Domain**. Domain gốc hiện đang được quản lý trên Cloudflare; subdomain này không cần mua riêng.

Ba secret có mục đích khác nhau: `VIEW_PASSWORD` để sếp mở trang, `SESSION_SECRET` để ký phiên xem 30 ngày, `SOURCE_TOKEN` để Worker lấy dữ liệu từ server nội bộ. Đổi mật khẩu xem sẽ làm các phiên cũ hết hiệu lực. Nên chọn mật khẩu xem đủ dài vì đó là mật khẩu dùng chung.

Trong lúc chuẩn bị, có thể chạy `npm test` và `npx wrangler deploy --dry-run`; dry-run chỉ đóng gói local. Chạy `npm run dev` để thử Worker thật trên máy (cần mật khẩu thử trong `.dev.vars`). Để duyệt **giao diện đầy đủ mà không cần nhập mật khẩu**, chạy `python test/build-preview.py` rồi `npm run preview`, mở `http://127.0.0.1:8788`. Bản này dùng 21 tên chỉ tiêu và số liệu minh họa từ script seed của repo, có nhãn minh họa trên trang; không dùng để phát hành hoặc gửi lên KV thật.

Nếu URL server nguồn thay đổi, sửa `SOURCE_URL` trong `wrangler.jsonc` rồi triển khai lại Worker.
