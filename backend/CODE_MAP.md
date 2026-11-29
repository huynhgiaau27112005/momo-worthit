# Bản đồ code backend

Trang này giúp người quen JavaScript đọc code backend Python.

## Python khác JavaScript ở đâu

| JavaScript                   | Python ở repo này                                                                                        |
| ---------------------------- | -------------------------------------------------------------------------------------------------------- |
| `index.js` là file trung tâm | `__init__.py` chỉ để đánh dấu "đây là một package". Gần như luôn **rỗng**, đọc lướt qua cũng được.       |
| `types.ts`, `interface`      | `base.py`: chứa kiểu dữ liệu và interface của thư mục đó. **Trong mỗi thư mục, nên đọc file này trước.** |
| `import x from "./foo"`      | `from app.pipeline import scoring`. Đường dẫn luôn tính từ `app/`, dấu `.` thay cho dấu `/`.             |
| `server.js` / `app.js`       | `app/main.py`                                                                                            |
| `routes/`                    | `app/api/`: mỗi file là một nhóm endpoint                                                                |

**Quy ước đặt tên file:**

- **Tên file = tên component trong sơ đồ kiến trúc.** Ví dụ `orchestrator.py`, `input_guard.py`, `scoring.py`. Python viết tên file bằng `snake_case`.
- **File đặt tên giống thư mục** (như `orchestrator/orchestrator.py`) là file chính của thư mục đó.
- **Không có file trùng tên thư mục** thì không có file chính. Khi đó mỗi file là một bước riêng, như các bước trong `pipeline/`.

## Cây thư mục

⭐ là file nên đọc trước.

```
backend/
├── app/
│   ├── main.py ⭐               Điểm khởi động: tạo FastAPI app, gắn các router, tạo Orchestrator
│   ├── config.py                Đọc biến môi trường (.env)
│   ├── domain.py ⭐             Kiểu dữ liệu dùng chung: Requirement, Candidate, ProductCard...
│   │
│   ├── api/                     ── HTTP: chỉ nhận request rồi gọi Orchestrator ──
│   │   ├── sessions.py          Tạo phiên, gửi tin nhắn, stream SSE
│   │   ├── requirements.py      Trả lời chip, xác nhận Requirement để bắt đầu tìm
│   │   ├── runs.py              Trang chi tiết 1 sản phẩm
│   │   ├── vouchers.py          Upload ảnh voucher, xác nhận ví
│   │   ├── oauth.py             Liên kết / bỏ liên kết Shopee (mô phỏng)
│   │   └── deps.py              Hàm lấy Orchestrator, Repo... cho endpoint (dependency injection)
│   │
│   ├── orchestrator/            ── Bộ não: điều phối mọi thứ ──
│   │   ├── orchestrator.py ⭐   Chạy Pipeline theo thứ tự, xử lý timeout, lỗi, đổi ví
│   │   ├── input_guard.py       Lọc tin nhắn vào (dài quá, spam, lạc đề)
│   │   ├── followup_router.py   Câu hỏi sau khi có kết quả: chấm lại / trả lời / tìm mới
│   │   └── events.py            Gửi sự kiện SSE về Web Client
│   │
│   ├── pipeline/                ── Các bước xử lý, chạy theo đúng thứ tự dưới đây ──
│   │   ├── intake.py            1. Hiểu nhu cầu → Requirement
│   │   ├── sourcing.py          2. Tìm tối đa 8 ứng viên
│   │   ├── product_analyzer.py  3a. Đọc mô tả, kiểm tra sản phẩm có đúng yêu cầu không
│   │   ├── review_analyzer.py   3b. Tóm tắt review, tìm dấu hiệu review ảo
│   │   ├── pricing.py           4. Tính giá thật sau voucher
│   │   ├── scoring.py           5. Chấm 6 tiêu chí, xếp hạng
│   │   ├── recommendation.py    6. Làm 3 thẻ đề xuất và bảng so sánh
│   │   ├── run_data.py          Dữ liệu chuyển giữa các bước
│   │   └── text.py              Hàm xử lý chữ dùng chung
│   │
│   ├── shopee_adapter/          ── Lấy dữ liệu Shopee ──
│   │   ├── base.py ⭐           Interface ShopeeSource + kiểu Product, Shop, Review
│   │   ├── factory.py           Lắp sẵn một nguồn dữ liệu cho mỗi run (Orchestrator gọi file này)
│   │   ├── guarded.py           Lớp bọc: cache → gọi thật → bị chặn thì dùng snapshot
│   │   ├── live.py              Gọi Shopee thật (CHƯA LÀM, chờ Bảo)
│   │   ├── normalize.py         Dữ liệu thô của Shopee → kiểu chuẩn
│   │   ├── store.py             Đọc/ghi bảng products, shops, reviews
│   │   ├── snapshot.py          Đọc dữ liệu demo đã lưu sẵn
│   │   └── link_parser.py       Tách shop_id, item_id từ link Shopee
│   │
│   ├── voucher_source/          ── Lấy voucher của người dùng ──
│   │   ├── base.py ⭐           Kiểu Voucher
│   │   ├── screenshot.py        Cách 1: đọc voucher từ ảnh chụp màn hình
│   │   └── shopee_oauth.py      Cách 2: liên kết tài khoản Shopee (mô phỏng)
│   │
│   ├── llm/                     ── Gọi Claude ──
│   │   ├── client.py ⭐         Một hàm structured() dùng cho mọi lần gọi Claude
│   │   ├── schemas.py           Kiểu dữ liệu Claude phải trả về
│   │   └── prompts/*.md         Prompt của từng bước (sửa prompt ở đây, không cần sửa code)
│   │
│   ├── db/                      ── PostgreSQL ──
│   │   ├── models.py            Định nghĩa các bảng
│   │   ├── repo.py              Các hàm đọc/ghi (trừ bảng Shopee, phần đó do store.py lo)
│   │   ├── engine.py, session.py  Kết nối DB (Neon)
│   │   └── migrations/          Alembic
│   │
│   └── jobs/
│       └── snapshot_seed.py     Lệnh chạy tay để nạp dữ liệu demo
│
├── tests/                       Mỗi file test_*.py test một phần logic
├── README.md                    Cách chạy
├── TODO.md                      Việc còn thiếu
├── pyproject.toml               Giống package.json: khai báo thư viện Python, cấu hình công cụ
├── neon.ts, package.json         Cấu hình Neon (database); `neon checkout` ghi DATABASE_URL vào backend/.env
└── .env                         Cấu hình duy nhất (không commit), chép từ .env.example
```

## Đọc theo một luồng

Muốn hiểu code, đi theo đường đi của một lần tìm sản phẩm:

1. `api/sessions.py`: người dùng gửi tin nhắn.
2. `orchestrator/orchestrator.py` → `handle_message()`: lọc qua `input_guard.py`, gọi `pipeline/intake.py`, gửi thẻ Requirement về.
3. `api/requirements.py`: người dùng bấm "Xác nhận & tìm" → `orchestrator.confirm()`.
4. `orchestrator.py` → `_pipeline()`: hàm này gọi lần lượt các file trong `pipeline/`, từ trên xuống dưới. **Đây là hàm quan trọng nhất để đọc.**
5. Mỗi bước trong pipeline lấy dữ liệu qua `shopee_adapter/` và gọi Claude qua `llm/client.py`.
