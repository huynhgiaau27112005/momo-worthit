# Backend: những việc còn thiếu

Backend hiện đã có đủ khung cho mọi module trong [thiết kế](../docs/2026-11-28-agent-workflow-design.md), nhưng **chưa chạy được từ đầu đến cuối**. Danh sách dưới đây ghi những chỗ còn để trống hoặc mới làm tạm, xếp theo mức cần làm trước.

Làm xong mục nào thì xoá mục đó khỏi file.

## 1. Chặn việc chạy demo

- [ ] **Lấy dữ liệu Shopee thật** (`app/shopee_adapter/live.py`, người phụ trách: Bảo)
  Chưa chốt cách lấy dữ liệu (gọi JSON công khai, headless browser hay dịch vụ ngoài). Hiện mọi hàm `fetch_*` báo lỗi `ShopeeUnavailable`, nên hệ thống tự chuyển sang dữ liệu snapshot. Vì chưa lấy được dữ liệu thật nên cũng **chưa nạp được snapshot nào**: `jobs/snapshot_seed.py` sẽ dừng với thông báo "Cần cài xong live.py trước".
- [ ] **Kiểm lại tên trường trong `app/shopee_adapter/normalize.py`**
  Tên trường dữ liệu thô (`itemid`, `item_rating`, giá nhân 100.000…) đang đoán theo dữ liệu Shopee hay gặp. Khi `live.py` xong cần so với dữ liệu thật và sửa cho khớp.
- [ ] **Tạo migration đầu tiên cho database**
  Chưa có file trong `app/db/migrations/versions/`. Chạy `uv run alembic revision --autogenerate -m "init"` rồi xem lại file sinh ra trước khi commit.
- [ ] **Thử các lời gọi Claude với API thật** (`app/llm/client.py`)
  Code viết theo tài liệu SDK nhưng chưa gọi thử lần nào. Cần chạy thử từng bước (Intake, Sourcing, Product/Review Analyzer, Scoring, Recommendation, đọc ảnh voucher) và chỉnh prompt trong `app/llm/prompts/` nếu kết quả chưa tốt.

## 2. Thiếu so với thiết kế

- [ ] **Giới hạn số lần gọi cho từng bước** (thiết kế §9)
  Chưa giới hạn thời gian và số lần gọi riêng cho từng bước, chưa đếm khoảng 40 request Shopee mỗi run. Hiện chỉ có giới hạn tổng 60 giây cho cả run.
- [ ] **Tín hiệu "sao cao nhưng nội dung chê"** (Review Analyzer, thiết kế §3.5)
  Mới có: review giống nhau, review dồn dập, câu nhắm vào AI. Chưa có tín hiệu này.
- [ ] **Dùng `risk_level` do Sonnet trả về** (Scoring)
  Hiện mức rủi ro chỉ tính từ các cờ (risk flag) bằng code; phần đánh giá rủi ro của Sonnet chưa được dùng.
- [ ] **Kiểm lại luật cộng dồn voucher của Shopee** (`app/pipeline/pricing.py`)
  Đang giả định: tối đa 1 voucher shop + 1 voucher sàn; voucher freeship chỉ ghi chú, chưa trừ vào giá. Cần đối chiếu luật thật.
- [ ] **Xoá token OAuth khi phiên hết hạn**
  Bỏ liên kết thì token đã bị xoá, nhưng phiên hết hạn thì chưa có job nào dọn.

## 3. Đang làm tạm

- [ ] **Shopee OAuth là mô phỏng** (`app/voucher_source/shopee_oauth.py`)
  Shopee chưa có OAuth cho người mua. Luồng hiện tại tự tạo mã và voucher giả, luôn ghi nhãn "Mô phỏng". Chờ hợp tác MoMo × Shopee.
- [ ] **Trạng thái phiên nằm trong bộ nhớ** (`app/orchestrator/orchestrator.py`)
  Yêu cầu đang soạn, kết quả run, ví voucher và trạng thái OAuth giữ trong RAM. Khởi động lại server là mất (DB vẫn còn bản ghi). Muốn chạy nhiều server thì phải chuyển sang DB hoặc Redis.

## 4. Test

- [ ] **Chưa có test tích hợp và test API**
  Mới test các hàm logic thuần (link parser, trọng số, Pricing, kiểm điểm Scoring, quote check, tín hiệu review ảo, guarded Adapter). Chưa có test cho Orchestrator, các endpoint trong `app/api/`, và việc đọc ghi database.
