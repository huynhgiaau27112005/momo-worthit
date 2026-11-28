# Backend Architecture — AI Procurement Assistant

> Bản tóm tắt để trình bày. Chi tiết: [2026-11-26-agent-workflow-design.md](2026-11-26-agent-workflow-design.md)
>
> **Màu trong sơ đồ:** hồng = có dùng LLM · xanh = code thuần · xám = dữ liệu / dịch vụ ngoài

---

## 1. Overview

```mermaid
flowchart TD
    FE["Web Client<br/>Chat UI"]

    subgraph BE["FastAPI Backend"]
        ORC["Orchestrator<br/>+ Follow-up Router"]
        GRD["Input Guard"]
        ORC -->|"kiểm tra<br/>mọi tin nhắn"| GRD
        subgraph PIPE["Pipeline"]
            direction LR
            INT["Intake"] --> SRC["Sourcing"] --> VER["Verification"] --> SCO["Scoring"] --> REC["Recommendation"]
        end
        FET["Fetcher"]
        ORC -->|"chạy run"| PIPE
        PIPE -->|"tải trang"| FET
    end

    JOB["Crawler Job<br/>chạy định kỳ"]
    DB[("PostgreSQL<br/>Supplier DB")]

    subgraph EXT["External Services"]
        direction LR
        LLM["Claude API<br/>Sonnet · Haiku"]
        SEA["Search API<br/>Serper / Tavily"]
        SITE["Website<br/>nhà cung cấp"]
        MST["MST Registry"]
    end

    FE <-->|"REST · SSE"| ORC
    GRD -->|"Haiku"| LLM
    PIPE -->|"Sonnet · Haiku"| LLM
    PIPE -->|"tìm link"| SEA
    FET -->|"HTTP"| SITE
    PIPE -->|"tra MST"| MST
    PIPE <-->|"đọc · ghi"| DB
    JOB -->|"dùng lại Sourcing<br/>+ Verification"| PIPE
    JOB -->|"cập nhật định kỳ"| DB

    classDef ai fill:#FCE4EC,stroke:#D82D8B,color:#222
    classDef code fill:#E3F2FD,stroke:#1E63B4,color:#222
    classDef ext fill:#F1F3F4,stroke:#777,color:#222
    class INT,SRC,VER,REC,ORC,GRD,JOB ai
    class SCO,FET code
    class FE,DB,SEA,SITE,MST,LLM ext
```

### Components

Mỗi khối trong sơ đồ trên, gồm một ý chính và vài ý nhỏ. Trong ngoặc là loại xử lý và file code.

#### Client

**Web Client (Chat UI)** — Giao diện chat để bộ phận thu mua tìm nhà cung cấp. _(Frontend)_

- Gửi tin nhắn và thao tác (xác nhận Requirement card, đổi weights, lưu AVL) qua REST.
- Nhận tiến trình và kết quả realtime qua SSE.

#### FastAPI Backend

**Orchestrator** — Điều phối toàn bộ quy trình. _(Code · `orchestrator/runner.py`)_

- Điểm vào duy nhất từ Web Client; gọi các module trong Pipeline theo đúng thứ tự.
- Đẩy event tiến trình về UI qua SSE: đang đọc trang nào, đã kiểm tra bao nhiêu supplier.
- Xử lý timeout và lỗi; quá giờ thì trả kết quả đang có kèm cảnh báo.

**Input Guard** — Chặn tin nhắn không hợp lệ trước khi vào Pipeline. _(Code + Haiku · `orchestrator/guard.py`)_

- Code kiểm tra trước: độ dài tối đa 2.000 ký tự, rate limit theo session, bỏ ký tự ẩn.
- Haiku gắn 1 nhãn: `procurement`, `off_topic`, `prohibited`, `restricted`, `injection`.
- Chỉ `procurement` và `restricted` được đi tiếp; các nhãn còn lại nhận câu trả lời ngắn, không chạy Pipeline.
- Dùng chung lần gọi Haiku với Follow-up Router, nên mỗi tin nhắn vẫn chỉ tốn 1 lần gọi.

**Follow-up Router** — Xử lý tin nhắn mới sau khi đã có kết quả. _(Haiku · `orchestrator/followup.py`)_

- Haiku phân loại ý định: đổi ưu tiên, đổi số lượng, hỏi về supplier, mặt hàng mới, lưu supplier.
- Chỉ chạy lại phần cần thiết; ví dụ đổi weights thì chỉ chấm lại, không tìm lại.
- Là một phần của Orchestrator nên vẽ chung một khối.

**Pipeline** — 5 module chạy nối tiếp cho mỗi yêu cầu: Intake → Sourcing → Verification → Scoring → Recommendation.

**Intake** — Hiểu người dùng cần mua gì. _(Sonnet + Code · `phases/intake.py`)_

- Sonnet trích từ tin nhắn: mặt hàng, quy cách, số lượng, khu vực giao, ngân sách, yêu cầu hóa đơn.
- Thiếu field bắt buộc thì hỏi thêm, tối đa 4 câu.
- Code quy đổi đơn vị, tính tổng số lượng, tạo Requirement card để user xác nhận.

**Sourcing** — Tìm danh sách supplier tiềm năng. _(Code + Sonnet · `phases/sourcing.py`)_

- Tra Supplier DB trước; supplier có data dưới 14 ngày dùng luôn evidence trong kho.
- Kho có dưới 4 supplier hoặc data cũ thì live search: Sonnet chọn từ khóa, gọi Search API tìm link, nhờ Fetcher tải trang, chọn trang phù hợp.
- Gộp trùng, bỏ qua sàn TMĐT, giữ tối đa 10 candidate.

**Verification** — Kiểm chứng thông tin từng candidate mới hoặc có data cũ. _(Haiku + Code · `phases/verify.py`)_

- Nhờ Fetcher tải trang sản phẩm và trang liên hệ; Haiku trích giá, MOQ, phí ship, MST…
- Mỗi fact phải kèm snippet nguyên văn; snippet không có trong trang thì bỏ fact.
- Tra MST Registry để xác nhận pháp nhân; gắn red flag khi có dấu hiệu bất thường, kể cả trang chứa câu lệnh nhắm vào AI.
- Ghi fact, evidence, red flag vào Supplier DB.

**Scoring** — Chấm điểm và xếp hạng. _(Code · `phases/scoring.py`)_

- Loại supplier trượt hard constraints (MOQ, hóa đơn, khu vực giao, thời gian giao), vẫn giữ lý do.
- Chấm 6 tiêu chí × weights của criteria profile.
- Tính Safety score riêng; dưới 50 thì không được xếp đầu.
- Không dùng LLM, nên đổi weights là chấm lại dưới 1 giây.

**Recommendation** — Trình bày kết quả cho người dùng. _(Code + Sonnet · `phases/recommend.py`)_

- Code tính benefit bằng con số: chênh lệch tổng chi phí, đơn giá quy đổi…
- Sonnet viết lý do chỉ từ số liệu code đưa; code kiểm mọi con số phải khớp data.
- Kèm liên hệ chính thức và contact checklist (những câu cần hỏi khi liên hệ).

**Fetcher** — Tải nội dung trang web về để đọc. _(Code · `sources/fetch.py`)_

- Module dùng chung cho Sourcing, Verification và Crawler Job; là đường duy nhất để đọc website.
- Lấy phần chữ chính của trang và dữ liệu có cấu trúc JSON-LD nếu trang có.
- Bỏ text ẩn (`display:none`, chữ trùng màu nền) để hạn chế injection giấu trong trang.
- Chỉ tải URL `http/https` công khai, chặn địa chỉ nội bộ (chống SSRF).
- Cache trang đã tải 7 ngày; trang chặn bot hoặc có CAPTCHA thì bỏ qua.

#### Background

**Crawler Job** — Cập nhật định kỳ data supplier vào kho, chạy nền ngoài luồng chat. _(Code + Haiku · `jobs/crawl.py`)_

- Chạy theo lịch (cron, mặc định mỗi đêm); có thể chạy tay cho một danh mục.
- Nguồn là seed list mỗi danh mục (seed queries + domain chọn tay), không dùng Sonnet.
- Dùng lại code Sourcing (tìm link, gộp trùng) và Verification (đọc trang, trích fact), nên data trong kho cùng chuẩn evidence với live search.
- Ưu tiên làm mới supplier có data cũ hơn 14 ngày.

#### External Services

**Claude API** — Cung cấp hai model AI. _(Dịch vụ ngoài · gọi qua `llm/client.py`)_

- **Sonnet 5.5** — "người suy nghĩ và giao tiếp": Intake, live search ở Sourcing, viết lý do ở Recommendation, trả lời câu hỏi về supplier.
- **Haiku 5.5** — "người đọc nhanh", rẻ: kiểm tra tin nhắn ở Input Guard, phân loại ở Follow-up Router, trích fact ở Verification và Crawler Job.
- Không model nào tính điểm hay xếp hạng.

**Search API (Serper / Tavily)** — "Google dành cho backend". _(Dịch vụ ngoài · gọi qua `sources/search.py`)_

- Nhận từ khóa, trả về danh sách link kết quả tìm kiếm.
- Dùng bởi Sourcing (live search) và Crawler Job (seed queries); chỉ trả link, không ghi gì vào DB.

**Website nhà cung cấp** — Nguồn thông tin gốc về sản phẩm và doanh nghiệp. _(Bên ngoài)_

- Chỉ đọc qua Fetcher: trang sản phẩm, giới thiệu, liên hệ.
- Không đọc sàn TMĐT và mạng xã hội: Shopee, Lazada, Tiki, 1688, Alibaba, Facebook.

**MST Registry** — Tra cứu mã số thuế doanh nghiệp. _(Dịch vụ ngoài · gọi qua `sources/registry.py`)_

- Xác nhận công ty có thật: tên pháp lý, trạng thái hoạt động, ngày thành lập.
- Là căn cứ cho legal entity level, tiêu chí Legal & invoice và Safety score.
- Chỉ dùng nguồn tra cứu công khai, không vượt CAPTCHA.

#### Data

**PostgreSQL (Supplier DB)** — Kho dữ liệu của hệ thống. _(`db/models.py`)_

- Data supplier: supplier, offer, evidence, red flag, score.
- Data làm việc: session, message, Requirement, run, event SSE, criteria profile, AVL, cache trang web.
- Có 2 luồng ghi data supplier: Crawler Job (định kỳ, chạy nền) và Verification (live search trong lúc chat).

---

## 2. Data Flow

Luồng xử lý một yêu cầu tìm nhà cung cấp, từ lúc bộ phận thu mua nhập nhu cầu đến khi nhận danh sách đề xuất.

```mermaid
sequenceDiagram
    autonumber
    participant FE as Web Client
    box FastAPI Backend
        participant ORC as Orchestrator
        participant GRD as Input Guard
        participant INT as Intake
        participant SRC as Sourcing
        participant VER as Verification
        participant FET as Fetcher
        participant SCO as Scoring
        participant REC as Recommendation
    end
    participant LLM as Claude API
    participant SEA as Search API
    participant SITE as Website NCC
    participant MST as MST Registry
    participant DB as Supplier DB

    FE->>ORC: Bộ phận thu mua nhập nhu cầu mua hàng
    ORC->>GRD: Kiểm tra tin nhắn
    Note over GRD: Code kiểm độ dài, rate limit, bỏ ký tự ẩn
    GRD->>LLM: Haiku gắn nhãn cho tin nhắn
    LLM-->>GRD: Nhãn
    alt off_topic, prohibited hoặc injection
        GRD-->>FE: Trả lời ngắn qua SSE, không chạy Pipeline
    else procurement hoặc restricted
        GRD->>INT: Chuyển tin nhắn hợp lệ
    end
    INT->>LLM: Sonnet trích mặt hàng, quy cách, số lượng, khu vực, ngân sách, yêu cầu hóa đơn
    LLM-->>INT: Các field của Requirement
    opt Thiếu field bắt buộc
        INT-->>FE: Hỏi thêm qua SSE, tối đa 4 câu
    end
    Note over INT: Code quy đổi đơn vị và tính tổng số lượng cần mua
    INT-->>FE: Gửi Requirement card qua SSE
    FE->>ORC: User bấm Xác nhận
    ORC->>SRC: Bắt đầu run với Requirement đã xác nhận
    SRC->>DB: Tìm supplier đã có trong kho
    DB-->>SRC: Supplier, offer, evidence
    opt Kho có dưới 4 supplier hoặc data cũ hơn 14 ngày
        SRC->>LLM: Sonnet chọn từ khóa tìm kiếm
        SRC->>SEA: Tìm link nhà cung cấp theo từ khóa
        SRC->>FET: Tải các trang tìm được
        FET->>SITE: Tải HTML
        SRC->>LLM: Sonnet chọn trang phù hợp làm candidate
    end
    SRC->>VER: Candidate mới hoặc có data cũ
    loop Mỗi candidate, chạy song song
        VER->>FET: Tải trang sản phẩm và trang liên hệ
        FET->>SITE: Tải HTML, dùng cache nếu dưới 7 ngày
        VER->>LLM: Haiku trích giá, MOQ, phí ship, MST, kèm snippet
        Note over VER: Code bỏ fact nếu snippet không có trong trang
        VER->>MST: Tra MST lấy tên pháp lý và trạng thái
        VER->>DB: Lưu fact, evidence, red flag
    end
    VER->>SCO: Fact của mọi supplier, từ kho và vừa kiểm chứng
    Note over SCO: Code lọc hard constraints, chấm 6 tiêu chí theo weights, tính Safety score
    SCO->>REC: Ranked list
    Note over REC: Code tính benefit, vd chênh lệch tổng chi phí, đơn giá quy đổi, và tạo contact checklist
    REC->>LLM: Sonnet viết lý do chỉ từ số liệu code đưa
    LLM-->>REC: Đoạn giải thích
    Note over REC: Code kiểm mọi con số trong lời giải thích
    REC-->>FE: Gửi Supplier cards qua SSE
```

- Mọi phản hồi về Web Client (các bước 5, 9, 10, 30) đều do Orchestrator đẩy qua SSE; sơ đồ vẽ tắt để dễ đọc.
- Tin nhắn follow-up cũng qua Input Guard trước khi tới Follow-up Router.
- Trong suốt run, Orchestrator đẩy event tiến trình (`source_reading`, `supplier_verified`…) để UI hiển thị agent đang làm gì.

---

## 3. Decision Flow

Các điểm rẽ nhánh của một run và của tin nhắn follow-up.

```mermaid
flowchart TD
    U(["User message"]) --> G{"Input Guard"}
    G -->|"procurement / restricted"| INT["Intake"]
    G -->|"off_topic / prohibited / injection"| REJ(["Trả lời ngắn,<br/>không chạy Pipeline"])
    INT --> C{"Requirement<br/>confirmed?"}
    C -->|Edit| INT
    C -->|Confirm| K["DB lookup"]
    K --> D{"Đủ 4 supplier,<br/>data dưới 14 ngày?"}
    D -->|Có| S["Scoring"]
    D -->|Không| L["Live search"]
    L --> V["Verification<br/>song song"]
    V --> S
    S --> R["Recommendation"]
    R --> F(["Supplier cards"])
    F -.->|"Tin nhắn mới,<br/>đã qua Input Guard"| RT{"Follow-up<br/>Router"}
    RT -.->|Đổi weights / số lượng| S
    RT -.->|Mặt hàng mới| INT

    classDef ai fill:#FCE4EC,stroke:#D82D8B,color:#222
    classDef code fill:#E3F2FD,stroke:#1E63B4,color:#222
    class G,INT,L,V,R,RT ai
    class K,D,C,S,REJ code
```

- Supplier trong kho có data dưới 14 ngày dùng luôn evidence sẵn có, không cần Verification lại.
- Live search chỉ đưa candidate mới hoặc có data cũ vào Verification.

---

## 4. Evidence Pipeline

Mỗi con số hiển thị đều truy ngược được về nguồn.

```mermaid
flowchart TD
    subgraph IN["Collect · Verification"]
        W["Website NCC"] --> FET["Fetcher"]
        FET --> A["Haiku trích<br/>fact + snippet"]
        A --> B{"Snippet<br/>có trong trang?"}
        B -->|Không| X["Bỏ fact"]
    end
    DB[("Supplier DB<br/>evidence")]
    subgraph OUT["Present · Scoring + Recommendation"]
        S["Scoring"] --> T["Sonnet viết lý do"]
        T --> C{"Số khớp<br/>data?"}
        C -->|Có| CARD(["Supplier card"])
        C -->|Không| FB["Viết lại 1 lần,<br/>vẫn sai thì dùng mẫu câu"]
        FB --> CARD
    end
    B -->|Có| DB
    DB --> S

    classDef ai fill:#FCE4EC,stroke:#D82D8B,color:#222
    classDef code fill:#E3F2FD,stroke:#1E63B4,color:#222
    classDef ext fill:#F1F3F4,stroke:#777,color:#222
    class A,T,FB ai
    class FET,B,X,S,C code
    class W,DB ext
```

---

## 5. Design Principles

1. **LLM chỉ đọc và viết, code tính và quyết định.** Score, ranking, benefit đều do code tính, nên đổi weights là chấm lại ngay, không gọi LLM.
2. **Mọi fact đều có evidence.** Mỗi fact kèm `source_url` + `snippet` nguyên văn; snippet không có trong trang thì bỏ fact.
3. **Không đoán.** VAT, công nợ, giá sỉ không công khai thì đưa vào contact checklist.
4. **Hybrid data.** Crawler Job làm mới kho định kỳ để nhanh và ổn định; live search phủ mặt hàng mới hoặc data cũ.
5. **Input không đáng tin.** Tin nhắn user phải qua Input Guard; nội dung website chỉ là dữ liệu, LLM đọc web không có tool nào ghi hay gửi đi.

---

## 6. Module Map

```
backend/
  app/
    main.py
    api/            # REST endpoints + SSE stream
    orchestrator/   # Orchestrator: runner.py, events.py · Input Guard: guard.py · Follow-up Router: followup.py
    phases/         # Pipeline: intake.py, sourcing.py, verify.py, scoring.py, recommend.py
    sources/        # search.py (Search API) · fetch.py (Fetcher) · registry.py (MST Registry)
    llm/            # client.py (Claude API), prompts/, schemas.py
    db/             # models.py, migrations/ (Supplier DB)
    jobs/           # crawl.py (Crawler Job)
  tests/            # test_scoring.py, test_snippet_check.py, test_quantity.py
```

---

## 7. Tech Stack

| Layer          | Choice                                                                                    |
| -------------- | ----------------------------------------------------------------------------------------- |
| API            | Python · FastAPI · SSE                                                                    |
| LLM            | Claude Sonnet 5.5 (Intake, live search, writer) · Claude Haiku 5.5 (guard, routing, extraction)|
| Search         | Serper / Tavily                                                                           |
| Fetcher        | httpx · trafilatura · extruct (JSON-LD)                                                   |
| Database       | PostgreSQL                                                                                |
| Background job | Crawler Job chạy bằng cron, mặc định mỗi đêm                                              |
| Data sources   | Website nhà cung cấp · MST Registry công khai                                             |
