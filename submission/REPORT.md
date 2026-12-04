# Báo cáo công bố orders

## R1 · Chất lượng và đối soát

Trên dữ liệu tích hợp (4.262 envelope, 2.000 đơn), Q01 bắt 32/4.054 nhóm khóa sai số tiền so ledger, Q02 bắt 8/2.000 đơn lệch status với snapshot, Q03 bắt 9/4.252 lần nhận thiếu `customer_id`, Q04 bắt 27/4.252 lần nhận sai kiểu hoặc âm, Q05 báo 162/4.090 khóa nguồn trùng lặp, Q06 chỉ còn cảnh báo 60/4.252 lần nhận trễ (0,986 ≥ 0,95 nên PASS). Action nặng nhất của lô là HOLD do Q01 và Q02 ERROR; sau khi cách ly 107 dòng lỗi (10 envelope hỏng, 24 xung đột payload, 20 Q01, 17 Q02, 9 Q03, 27 Q04), Silver còn 1.992 hàng và cổng recovery công bố PUBLISH với 1.630 hàng Gold tổng 358.429.000 VND trên 42 nhóm.

Q05 và Q06 dùng WARN thay cho HOLD vì trùng lặp và trễ nhận đã được xử lý ở tầng khác: replay bị deduplicate giữ một hàng (150 replay), trễ nhận không làm sai số tiền. Nếu nâng hai rule này thành HOLD, lô sẽ chặn công bố chỉ vì 60 lần nhận trễ 301 giây, dù Gold vẫn đối soát khớp.

Gold so theo nhóm `(cutoff, order_date, region, currency)` vì đó là grain consumer đọc; tổng lô có thể che nhau khi dịch 1 VND từ nhóm này sang nhóm khác, nên đối soát còn so từng đơn `order_id`. Ca hold chứng minh điều này: ứng viên ngây thơ cộng O-1042 hai lần thành 480.000 VND, chênh Silver 240.000 (`results/gate.json` `hold.order_diffs`: `{"order_id": "O-1042", "silver_vnd": 240000, "candidate_vnd": 480000}`), nhóm NORTH 02/12 cũng lệch 460.000 so 700.000, con trỏ giữ `gold-prev`.

## R2 · Nguồn đối chứng

Đơn `O-00141/seq 2` (lần nhận `orders:0:816`, dòng `order_events.jsonl#L817`) bị Q01 bắt: envelope ghi `amount_vnd` 261.500 VND, status `paid`, đủ điều kiện Q04 (số nguyên, dương, status hợp lệ, customer có), nhưng `payments_ledger.csv` ghi 261.000 VND cùng khóa — lệch 500 VND. Q04 không bắt được vì validity chỉ kiểm hình dạng giá trị, không kiểm đúng giá trị; số 261.500 là số nguyên dương hợp lệ.

Validity không bảo đảm accuracy vì nó không có nguồn sự thật ngoài chuỗi: hệ thật cần đối chứng kế toán (ledger thanh toán) cho tiền, snapshot vận hành cho trạng thái, và khóa đối soát `(order_id, source_seq)`. Khi hai nguồn lệch nhau, cổng phải HOLD và Gold giữ bản trước, như ca hold của O-1042.

## R3 · Hợp đồng và RACI

Ba ca trong `results/ci/summary.json`: (1) `minor_rename` 1.5.0 bị BLOCK `BREAKING_REQUIRES_MAJOR` vì đổi tên `status` → `order_status` là REMOVE + ADD required, hai thay đổi BREAKING nhưng major không tăng; (2) `major_unapproved` 2.0.0 thiếu phê duyệt consumer nên BLOCK `MISSING_CONSUMER_APPROVAL`, fixture SKIPPED; (3) `major_approved` 2.0.0 có đủ ba phê duyệt gắn đúng `to_version` và SHA-256 của tệp candidate, migration `status → order_status` khớp, fixture đạt, nên PASS `MIGRATION_VERIFIED`.

Đề xuất cho bản đổi tên: nâng lên 2.0.0 (breaking), giữ song song hai cột ít nhất hai chu kỳ công bố (hai cutoff Gold), phê duyệt từ cả ba consumer bắt buộc `revenue_dashboard`, `cancel_training_set`, `orders_agent`. RACI từ `contracts/ownership.yaml`: `orders_owner` là A; `orders_steward` R, `platform_custodian` R, `privacy_officer` C — đúng một A.

## R4 · Lineage và độ phủ

Run thật của `normalize_orders` trong ca deck: runId `7924f02e-8cad-5692-bb04-7b3993fccb16` (`results/lineage/deck/events.jsonl`). Đường quan sát từ `bronze.order_events/after.status` tới `serving.orders_agent/order_status` đi qua `silver.orders/status`: ba cạnh, CONFIRMED_IMPACT (`results/lineage/deck/impact.json`).

Coverage 2/3 nghĩa là cạnh `source.orders/status → bronze.order_events/after.status` chưa quan sát được (job ingest chưa phát sự kiện), nên mọi cột xuôi từ source chỉ kết luận được POSSIBLE_IMPACT: view có thể bị ảnh hưởng nhưng chưa đủ bằng chứng. Để xác nhận, cần sự kiện COMPLETE của job `ingest_orders` mang facet column lineage của output Bronze — ca full có sự kiện này và coverage lên 3/3, cả ba cột CONFIRMED.

## R5 · Quyền đọc và lưu giữ

Cho phép: `req-01` (agent NORTH đọc orders_agent) → `ALLOW_REGION`, 1 lượt SQL, 1 hàng O-1042 với `masked_email` `n***@orders.invalid`. Từ chối: `req-05` (agent NORTH đọc `silver.orders`) → `RESOURCE_DENIED`, 0 lượt SQL — agent chỉ đọc qua view, không đọc bảng gốc. Ma trận 8 request cho 2 allow, 6 deny; deny nào cũng 0 truy vấn (`results/access.json`).

Detector trên bộ công khai 120 câu đạt precision 1,0 và recall 1,0, 0 câu lỗi (`results/pii.json`), nên lần chạy này không có ca bỏ sót hay báo nhầm. Nếu detector bỏ sót (ví dụ email dạng mới), nhãn `restricted` trong `contracts/customers.odcs.yaml` vẫn bắt view che cột `email`, `phone`, `national_id`, `full_name` — quyền đọc dựa trên nhãn, không dựa trên kết quả detector từng giá trị.

Theo Luật 91/2025/QH15 và Nghị định 356/2025/NĐ-CP (diễn giải trong `docs/LEGAL_NOTES.md`), `email`, `phone`, `national_id`, `full_name` là dữ liệu cá nhân phải bảo vệ; view agent đã che email thành `n***@orders.invalid`, che span trong `delivery_note` bằng `[PHONE]`/`[EMAIL]`/`[NATIONAL_ID]`, lọc theo vùng từ registry, và deny mặc định. Hồ sơ cách ly chứa giá trị thô nên giữ trong `quarantine` đúng 5 năm kể từ ngày hoàn tất xử lý mục đích (hạn khiếu nại theo Luật 91/2025/QH15), sau đó xóa hoặc ẩn danh.
