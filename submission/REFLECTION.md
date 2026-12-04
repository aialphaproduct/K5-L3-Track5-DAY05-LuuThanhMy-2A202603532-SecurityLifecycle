# Phản tư kỹ thuật

| Nội dung | Ghi nhận |
|---|---|
| Một quyết định kỹ thuật đã đổi sau phép kiểm. Ghi tên phép kiểm và thay đổi. | Ban đầu đối soát Gold chỉ so nhóm; `test_hold_keeps_previous_pointer` (và hiện tượng dịch 1 VND giữa các nhóm) cho thấy tổng lô có thể che sai lệch, nên `reconcile` thêm bước so từng `order_id` bằng `compare_orders` và vẫn HOLD GROUP_MISMATCH khi nhóm khớp nhưng đơn lệch. |
| Một giới hạn còn lại và tình huống ảnh hưởng đến kết quả. | `decide` chỉ có ma trận vai trò cứng (agent/steward) và một view duy nhất `orders_agent`; principal nào được cấp nhiều vùng, hoặc request cần gộp nhiều tài nguyên, sẽ rơi vào deny mặc định. Với lô lớn hơn nhiều consumer, cần bảng chính sách dữ liệu thay vì hằng số trong mã. |
| Mức dùng AI theo RULES, công cụ và phần đã dùng nếu có, cùng cách tự kiểm. | Dùng AI assistant (Kiro) như công cụ lập trình cặp: viết hàm starter, giải thích PSEUDOCODE, chạy test. Toàn bộ kết quả được tự kiểm bằng `python run.py all`, `python evaluate.py` (D 85/85) và `python run.py submit-check`; mọi con số trong báo cáo lấy trực tiếp từ `results/`. |
