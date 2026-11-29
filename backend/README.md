# WorthIt Backend

FastAPI backend theo [docs/2026-11-28-agent-workflow-design.md](../docs/2026-11-28-agent-workflow-design.md).

## Chạy

Cần Python 3.13, [uv](https://docs.astral.sh/uv/) và PostgreSQL 15+ (unique index dùng `NULLS NOT DISTINCT`). Database dùng chung của cả nhóm là branch `production` của project Neon `shiny-sound-86919547`.

Mọi lệnh dưới đây chạy trong `backend/`. Cấu hình chỉ nằm ở **một file `backend/.env`**.

```bash
cd backend
uv sync
npm install                        # công cụ Neon (neon.ts)
cp .env.example .env               # điền ANTHROPIC_API_KEY, OAUTH_TOKEN_KEY
npm i -g neon && neon login        # một lần
neon link --org-id org-lingering-wave-94749222 --project-id shiny-sound-86919547 -y   # một lần, tạo backend/.neon
neon checkout production           # điền DATABASE_URL của branch production vào backend/.env
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

API docs: http://localhost:8000/docs

## Kiểm tra

```bash
uv run pytest      # test các phần logic thuần
uv run mypy        # typecheck
uv run ruff check  # lint
```

## Trạng thái

Đã có khung đầy đủ cho mọi module trong thiết kế. Phần logic thuần đã chạy được và có test: link parser, weights, quote check, tín hiệu review ảo, Pricing, kiểm điểm Scoring, guarded Adapter.

Chưa chạy được end-to-end. Những việc còn thiếu nằm trong [TODO.md](TODO.md).

## Cấu trúc

Tên thư mục và file trùng với tên component trong sơ đồ kiến trúc ([docs/kien-truc-backend.md](../docs/kien-truc-backend.md)).
Giải thích chi tiết từng file và thứ tự nên đọc: [CODE_MAP.md](CODE_MAP.md).

```
app/
  main.py           # FastAPI app
  config.py         # settings từ env
  domain.py         # kiểu dữ liệu dùng chung của Pipeline
  api/              # REST endpoints + SSE
  orchestrator/     # Orchestrator: orchestrator.py, events.py · Input Guard: input_guard.py · Follow-up Router: followup_router.py
  pipeline/         # Pipeline: intake, sourcing, product_analyzer, review_analyzer, pricing, scoring, recommendation (+ text.py, run_data.py)
  voucher_source/   # Voucher Source: base.py, screenshot.py (ảnh), shopee_oauth.py (Shopee OAuth)
  shopee_adapter/   # Shopee Adapter: base, live, normalize, store, snapshot, guarded, link_parser, factory
  llm/              # Claude API: client.py, schemas.py, prompts/
  db/               # PostgreSQL: models.py, repo.py, engine.py, session.py, migrations/
  jobs/             # snapshot_seed.py (Snapshot Seed, chỉ dùng cho demo)
tests/
```
