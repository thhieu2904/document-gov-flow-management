# Gắn link báo cáo vào menu Zalo OA

Tài liệu này chỉ dành cho bước cấu hình **Zalo OA**. Thực hiện sau khi trang báo cáo đã có link HTTPS công khai, đã hiển thị dữ liệu thật và mật khẩu xem đã hoạt động. Không dùng link `127.0.0.1` vì đó chỉ là bản xem thử trên máy cá nhân.

## Từng bước trên OA Manager

1. Mở [OA Manager](https://oa.zalo.me/manage/oa) trên máy tính và chọn đúng OA cần hiển thị báo cáo.
2. Vào **Quản lý → Thiết lập tương tác → Thiết lập menu**.
3. Thêm hoặc sửa **menu chính** tại vị trí bạn muốn. Đặt tên ngắn, ví dụ **Xem báo cáo**.
4. Ở **Loại hành động**, chọn **Mở trang web**. Dán link HTTPS cuối cùng, ví dụ `https://baocao.vanbanxalongphu.shop/`. Không thêm mật khẩu vào link.
5. Lưu thiết lập. Mở OA bằng ứng dụng Zalo trên điện thoại, chạm **Xem báo cáo**, nhập mật khẩu xem và kiểm tra tháng, 21 chỉ tiêu, thời điểm đồng bộ.

Nếu không thấy mục thiết lập menu hoặc hành động **Mở trang web**, kiểm tra quyền quản trị OA và gói dịch vụ đang sử dụng. Zalo ghi rõ tính năng thanh menu cần gói dịch vụ phù hợp; vị trí, tên mục có thể thay đổi theo phiên bản OA Manager.

Tham khảo hướng dẫn chính thức: [Thanh menu Zalo OA](https://oa.zalo.me/home/documents/vie/guides/thanh-menu_29).
