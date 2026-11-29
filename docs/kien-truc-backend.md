# Backend Architecture — WorthIt (Trợ lý mua sắm AI)

> Bản tóm tắt để trình bày. Chi tiết: [2026-11-28-agent-workflow-design.md](2026-11-28-agent-workflow-design.md) · Requirements: [requirements.md](../requirements.md)
>
> **Màu trong sơ đồ:** hồng = có dùng LLM · xanh = code thuần · xám = dữ liệu / dịch vụ ngoài

---

## 1. Overview

```mermaid
flowchart TB
    FE["Web Client<br/>Chat UI"]

    subgraph BE["FastAPI Backend"]
        ORC["Orchestrator<br/>+ Follow-up Router"]
        GRD["Input Guard"]
        VSR["Voucher Source<br/>ảnh · OAuth"]
        subgraph PIPE["Pipeline"]
            INT["Intake"] --> SRC["Sourcing"] --> ANA["Product Analyzer<br/>+ Review Analyzer"] --> PRC["Pricing"] --> SCO["Scoring"] --> REC["Recommendation"]
        end
        ADP["Shopee Adapter<br/>chuẩn hóa 1 lần khi tải"]
    end

    subgraph EXT["External Services"]
        LLM["Claude API<br/>Sonnet · Haiku"]
        SHP["Shopee<br/>shopee.vn"]
    end
    DB[("PostgreSQL<br/>dữ liệu đã chuẩn hóa")]
    SNB["Snapshot Seed<br/>chỉ dùng cho demo"]

    FE <-->|"REST · SSE"| ORC
    ORC -->|"kiểm tra<br/>mọi tin nhắn"| GRD
    ORC -->|"ảnh voucher<br/>hoặc lấy ví"| VSR
    ORC -->|"chạy run"| INT
    VSR -->|"voucher ví"| PRC
    PIPE -->|"tìm, đọc sản phẩm,<br/>bình luận, voucher shop"| ADP
    GRD -->|"Haiku"| LLM
    VSR -->|"Sonnet đọc ảnh"| LLM
    VSR -.->|"OAuth, chờ hợp tác"| SHP
    PIPE --->|"Sonnet · Haiku"| LLM
    ADP --->|"tải live<br/>(dữ liệu thô)"| SHP
    ADP <-->|"lưu · đọc lại<br/>bản đã chuẩn hóa"| DB
    PIPE <-->|"kết quả phân tích,<br/>giá, điểm"| DB
    SNB -->|"dùng lại Sourcing + Adapter:<br/>tải & lưu bản chuẩn hóa,<br/>gắn snapshot_id"| ADP
    SNB -->|"tạo kịch bản<br/>(bảng snapshots)"| DB

    %% liên kết ẩn chỉ để giữ bố cục; mũi tên ---> dài hơn để nhãn không đè nhau
    GRD ~~~ VSR
    REC ~~~ ADP

    classDef ai fill:#FCE4EC,stroke:#D82D8B,color:#222
    classDef code fill:#E3F2FD,stroke:#1E63B4,color:#222
    classDef ext fill:#F1F3F4,stroke:#777,color:#222
    class INT,SRC,ANA,SCO,REC,ORC,GRD,VSR ai
    class PRC,ADP,SNB code
    class FE,DB,LLM,SHP ext
```

### Components

Mỗi khối trong sơ đồ trên, gồm một ý chính và vài ý nhỏ. Trong ngoặc là loại xử lý và file code.

#### Client

**Web Client (Chat UI)** — Giao diện chat, mở web là vào chat ngay. _(Frontend)_

- Gửi tin nhắn, link Shopee, câu trả lời chip, nút "Xác nhận & tìm", ảnh voucher qua REST.
- Nút liên kết / hủy liên kết tài khoản Shopee qua OAuth (khi có hợp tác chính thức).
- Nhận tiến trình và kết quả realtime qua SSE: thẻ sản phẩm, bảng so sánh, trang chi tiết.
- Thẻ thanh toán MoMo ở bước cuối chỉ là giao diện mẫu, backend không xử lý thanh toán.

#### FastAPI Backend

**Orchestrator** — Điều phối toàn bộ quy trình. _(Code · `orchestrator/orchestrator.py`)_

- Điểm vào duy nhất từ Web Client; gọi các module trong Pipeline theo đúng thứ tự.
- Khi bắt đầu run, nếu người dùng đã liên kết OAuth thì lấy ví voucher song song với Sourcing.
- Đẩy event tiến trình về UI qua SSE: đang tìm, đang đọc bình luận, đang chấm điểm.
- Xử lý timeout và lỗi; quá giờ thì trả kết quả đang có kèm cảnh báo.

**Input Guard** — Chặn tin nhắn không hợp lệ trước khi vào Pipeline. _(Code + Haiku · `orchestrator/input_guard.py`)_

- Code kiểm tra trước: độ dài tối đa 2.000 ký tự, rate limit theo session, bỏ ký tự ẩn.
- Haiku gắn 1 nhãn: `shopping`, `off_topic`, `prohibited`, `injection`.
- Chỉ `shopping` được đi tiếp; các nhãn còn lại nhận câu trả lời ngắn, không chạy Pipeline.
- Dùng chung lần gọi Haiku với Follow-up Router, nên mỗi tin nhắn chỉ tốn 1 lần gọi.

**Follow-up Router** — Xử lý tin nhắn mới sau khi đã có kết quả. _(Haiku · `orchestrator/followup_router.py`)_

- Haiku phân loại ý định: đổi ưu tiên, hỏi về một sản phẩm, nhu cầu mới.
- Chỉ chạy lại phần cần thiết; ví dụ đổi ưu tiên thì chỉ chấm lại, không tìm lại.
- Là một phần của Orchestrator nên vẽ chung một khối.

**Pipeline** — Các module chạy nối tiếp cho mỗi yêu cầu: Intake → Sourcing → Product Analyzer + Review Analyzer → Pricing → Scoring → Recommendation.

**Intake** — Hiểu người dùng cần mua gì. _(Sonnet + Code · `pipeline/intake.py`)_

- Nhận 2 kiểu đầu vào: mô tả nhu cầu, hoặc link sản phẩm Shopee.
- Với link: code tách `shop_id`, `item_id`, Shopee Adapter đọc sản phẩm gốc để biết loại hàng và tầm giá.
- Sonnet trích nhu cầu và hỏi thêm 2–4 câu bằng chip: ngân sách, mục đích dùng, ưu tiên.
- Code tính weights từ ưu tiên, tạo Requirement card để người dùng bấm "Xác nhận & tìm".

**Sourcing** — Tìm danh sách sản phẩm ứng viên trên Shopee. _(Code + Haiku · `pipeline/sourcing.py`)_

- Gọi Shopee Adapter tìm theo 1–3 từ khóa do Intake đề xuất.
- Code lọc theo ngân sách, bỏ sản phẩm chưa có lượt bán, gộp sản phẩm trùng.
- Haiku chấm độ khớp của tên và thông số với nhu cầu, giữ tối đa 8 candidate.
- Chế độ link: sản phẩm gốc luôn nằm trong danh sách, cộng thêm 7 sản phẩm tương đương.

**Product Analyzer** — Đọc thông tin từng sản phẩm và shop. _(Code + Haiku · `pipeline/product_analyzer.py`)_

- Giá, lượt bán, điểm sao, thông tin shop, voucher của shop lấy thẳng từ dữ liệu Shopee, không qua LLM.
- Haiku đối chiếu mô tả với từng yêu cầu của người dùng (đạt / không đạt / chưa rõ), mỗi kết luận kèm trích dẫn nguyên văn.
- Trích dẫn không có trong mô tả thì bỏ, ghi "Chưa rõ".

**Review Analyzer** — Phân tích bình luận theo đúng nhu cầu người dùng. _(Code + Haiku · `pipeline/review_analyzer.py`)_

- Lấy tối đa 60 bình luận mỗi sản phẩm: mới nhất, sao thấp, có ảnh/video.
- Haiku tóm tắt khen/chê theo các khía cạnh người dùng quan tâm, mỗi ý kèm trích dẫn từ bình luận gốc.
- Code kiểm trích dẫn có thật trong bình luận, và tính tín hiệu review ảo: bình luận lặp, 5 sao không nội dung, dồn nhiều bình luận trong thời gian ngắn.
- Chạy song song với Product Analyzer cho cùng một sản phẩm.

**Pricing** — Tính giá hiệu lực cho từng sản phẩm. _(Code · `pipeline/pricing.py`)_

- Ghép giá sản phẩm + voucher shop (từ Product Analyzer) + voucher ví (từ Voucher Source, nếu có).
- Lọc voucher áp dụng được (đơn tối thiểu, phạm vi, hạn dùng), chọn tổ hợp cho giá thấp nhất.
- Ghi nguồn giá cho từng sản phẩm: giá niêm yết, sau voucher shop, hay sau voucher ví của người dùng.
- Ví voucher thay đổi (tải ảnh mới, liên kết OAuth) thì Pricing chạy lại, rồi Scoring chấm lại tiêu chí Giá trị.

**Scoring** — Chấm điểm "đáng mua" và xếp hạng. _(Sonnet + Code · `pipeline/scoring.py`)_

- Sonnet chấm 6 tiêu chí cho cả nhóm candidate trong 1 lần gọi, theo rubric cố định; mỗi điểm kèm lý do dẫn về dữ liệu đã phân tích.
- Code kiểm kết quả: đủ 6 tiêu chí, điểm 0–10, lý do phải trỏ tới dữ liệu có thật; thiếu dữ liệu thì 5/10 và ghi "Chưa rõ".
- Code nhân weights, xếp hạng; sản phẩm rủi ro cao bị cảnh báo đỏ và không vào top 3.
- Đổi ưu tiên chỉ cần code nhân lại weights, không gọi lại LLM.

**Recommendation** — Trình bày kết quả cho người dùng. _(Code + Sonnet · `pipeline/recommendation.py`)_

- Code chọn top 3, dựng bảng so sánh 3 cột và dữ liệu cho trang chi tiết.
- Sonnet viết 1 câu lý do cho mỗi sản phẩm, chỉ từ số liệu code đưa; code kiểm mọi con số phải khớp dữ liệu.
- Mỗi thẻ gồm: điểm đáng mua, giá, lý do, khen/chê nổi bật, cảnh báo, link Shopee, nhãn nguồn dữ liệu.

**Voucher Source** — Lấy voucher trong ví của người dùng. _(Sonnet + Code · `voucher_source/`)_

- 2 cách lấy, cùng trả về một kiểu `Voucher` đã chuẩn hóa:
  - `screenshot` (MVP): Sonnet đọc ảnh chụp ví voucher, người dùng xem lại và sửa nếu sai; ảnh xóa ngay sau khi đọc.
  - `shopee_oauth` (chờ hợp tác MoMo × Shopee): đọc ví qua OAuth, chỉ quyền đọc voucher.
- Voucher ví chuyển sang Pricing; nằm ngoài Pipeline vì không bắt buộc và có thể đến sau khi đã có kết quả.

**Shopee Adapter** — Lớp duy nhất tải, chuẩn hóa và lưu dữ liệu Shopee. _(Code · `shopee_adapter/`)_

- Giao diện cố định: `search`, `get_product` (kèm voucher shop), `get_shop`, `get_reviews`, trả dữ liệu đã chuẩn hóa.
- Chuẩn hóa đúng một lần, ngay sau khi tải từ Shopee; thứ ghi xuống DB đã ở dạng chuẩn (kèm bản thô `raw_json` để chuẩn hóa lại khi sửa lỗi, không phải cào lại).
- Đọc cache hay snapshot từ DB chỉ là đọc lại bản đã chuẩn hóa, không xử lý thêm.
- Pipeline không đọc thẳng bảng sản phẩm, shop, bình luận mà luôn hỏi Adapter, nên không cần biết dữ liệu đến từ live, cache hay snapshot.
- Cách lấy dữ liệu (gọi JSON, headless browser hay dịch vụ ngoài) nằm trong `live.py`, đổi được mà không sửa module khác.
- Giới hạn tốc độ, cache 24 giờ, retry có giãn cách.
- Bị chặn thì tự chuyển sang Snapshot và gắn nhãn ngày quét.

#### Background

**Snapshot Seed** — Nạp sẵn dữ liệu cho 3–5 kịch bản demo. **Chỉ dùng cho demo**, bỏ khi chạy thật. _(Code · `jobs/snapshot_seed.py`)_

- Chạy tay trước demo, không chạy định kỳ.
- Với mỗi kịch bản: chạy Sourcing và Shopee Adapter như một run thường; Adapter lưu sản phẩm, shop, bình luận đã chuẩn hóa, gắn `snapshot_id` và ngày quét.
- Là dữ liệu dự phòng khi Shopee chặn lúc giám khảo dùng thử.
- Khi chạy thật: bỏ job này, `snapshot.py`, bảng `snapshots` và cột `snapshot_id`; dự phòng chuyển sang dùng bản cache gần nhất, vẫn gắn ngày quét.

#### External Services

**Claude API** — Cung cấp hai model AI. _(Dịch vụ ngoài · gọi qua `llm/client.py`)_

- **Sonnet 5.5** — "người suy nghĩ và giao tiếp": Intake, chấm điểm ở Scoring, viết lý do ở Recommendation, đọc ảnh voucher ở Voucher Source, trả lời câu hỏi về sản phẩm.
- **Haiku 5.5** — "người đọc nhanh", rẻ: Input Guard, Follow-up Router, lọc candidate ở Sourcing, Product Analyzer, Review Analyzer.
- Model chấm điểm từng tiêu chí; tổng điểm, xếp hạng và giá sau voucher do code tính.

**Shopee (shopee.vn)** — Nguồn dữ liệu sản phẩm, shop, bình luận và voucher shop. _(Bên ngoài)_

- Chỉ đọc qua Shopee Adapter, chỉ dữ liệu công khai, không đăng nhập, không dùng cookie người dùng.
- Đọc ít và chậm có chủ đích: tối đa khoảng 40 request mỗi run, có cache.
- OAuth người mua (nét đứt trong sơ đồ) là hướng tương lai: Shopee hiện chưa mở OAuth công khai cho người mua, cần hợp tác chính thức.

#### Data

**PostgreSQL** — Kho dữ liệu của hệ thống. _(`db/models.py`)_

- Data Shopee (chỉ Shopee Adapter ghi): sản phẩm, shop, bình luận, đã chuẩn hóa.
- Data phân tích (chỉ Pipeline ghi): kết quả phân tích, risk flag, điểm.
- Data làm việc: session, tin nhắn, Requirement, run, event SSE.
- Data giá: voucher (shop, ảnh, OAuth), giá hiệu lực theo run, liên kết OAuth (token mã hóa).
- Snapshot nằm chung bảng với cache thường, tách bằng `snapshot_id` nên cache làm mới không ghi đè snapshot.

---

## 2. Data Flow

Luồng xử lý một yêu cầu, từ lúc người dùng nhập nhu cầu (hoặc dán link) đến khi nhận 3 sản phẩm đề xuất.

```mermaid
sequenceDiagram
    autonumber
    participant FE as Web Client
    box FastAPI Backend
        participant ORC as Orchestrator
        participant GRD as Input Guard
        participant INT as Intake
        participant SRC as Sourcing
        participant ANA as Product + Review Analyzer
        participant PRC as Pricing
        participant SCO as Scoring
        participant REC as Recommendation
        participant ADP as Shopee Adapter
        participant VSR as Voucher Source
    end
    participant LLM as Claude API
    participant SHP as Shopee
    participant DB as PostgreSQL

    FE->>ORC: Người dùng nhập nhu cầu hoặc dán link Shopee
    ORC->>GRD: Kiểm tra tin nhắn
    GRD->>LLM: Haiku gắn nhãn
    alt off_topic, prohibited hoặc injection
        GRD-->>FE: Trả lời ngắn qua SSE, không chạy Pipeline
    else shopping
        GRD->>INT: Chuyển tin nhắn hợp lệ
    end
    opt Tin nhắn là link sản phẩm
        INT->>ADP: Đọc sản phẩm gốc
    end
    INT->>LLM: Sonnet trích nhu cầu, đề xuất từ khóa tìm kiếm
    INT-->>FE: Hỏi thêm 2–4 câu bằng chip
    FE->>ORC: Người dùng bấm chip trả lời
    Note over INT: Code tính weights từ ưu tiên
    INT-->>FE: Requirement card và bộ tiêu chí
    FE->>ORC: Người dùng bấm Xác nhận & tìm
    par Run chính
        ORC->>SRC: Bắt đầu run
    and Nếu đã liên kết OAuth
        ORC->>VSR: Lấy ví voucher
        VSR->>SHP: Đọc ví qua OAuth
        VSR-->>PRC: Voucher ví
    end
    SRC->>ADP: Tìm theo từ khóa
    ADP->>SHP: Đọc kết quả tìm kiếm
    Note over ADP: Bị chặn thì chuyển sang Snapshot
    Note over SRC: Code lọc ngân sách, gộp trùng
    SRC->>LLM: Haiku chấm độ khớp, giữ tối đa 8 candidate
    SRC->>ANA: Danh sách candidate
    loop Mỗi candidate, chạy song song
        ANA->>ADP: Đọc sản phẩm, shop, voucher shop, tối đa 60 bình luận
        ADP->>SHP: Tải dữ liệu thô, bỏ qua nếu cache dưới 24 giờ
        ADP->>DB: Chuẩn hóa một lần rồi lưu (cache)
        ANA->>LLM: Haiku đối chiếu mô tả và tóm tắt khen/chê, kèm trích dẫn
        Note over ANA: Code kiểm trích dẫn, tính tín hiệu review ảo
        ANA->>DB: Lưu kết quả phân tích và risk flag
    end
    ANA->>PRC: Giá và voucher shop của mọi candidate
    Note over PRC: Code ghép voucher shop và voucher ví, tính giá hiệu lực
    PRC->>SCO: Kết quả phân tích + giá hiệu lực
    SCO->>LLM: Sonnet chấm 6 tiêu chí cho cả nhóm, kèm lý do
    Note over SCO: Code kiểm điểm, nhân weights, loại rủi ro cao khỏi top 3
    SCO->>REC: Ranked list
    Note over REC: Code chọn top 3, dựng bảng so sánh
    REC->>LLM: Sonnet viết lý do chỉ từ số liệu code đưa
    Note over REC: Code kiểm mọi con số trong lời giải thích
    REC-->>FE: 3 thẻ sản phẩm và bảng so sánh qua SSE
```

- Mọi phản hồi về Web Client (các bước 4, 8, 10, 29) đều do Orchestrator đẩy qua SSE; sơ đồ vẽ tắt để dễ đọc.
- Tin nhắn follow-up cũng qua Input Guard trước khi tới Follow-up Router.
- Nhánh OAuth chỉ chạy khi người dùng đã liên kết tài khoản; chưa liên kết thì Pricing chỉ dùng voucher shop.
- Tải ảnh voucher sau khi đã có kết quả là luồng riêng (xem 3.9).

---

## 3. Decision Flow

Các điểm rẽ nhánh của một run, của tin nhắn follow-up và của voucher.

```mermaid
flowchart TD
    U(["Tin nhắn / link"]) --> G{"Input Guard"}
    G -->|shopping| INT["Intake"]
    G -->|"off_topic / prohibited / injection"| REJ(["Trả lời ngắn,<br/>không chạy Pipeline"])
    INT --> C{"Người dùng bấm<br/>Xác nhận & tìm?"}
    C -->|Sửa| INT
    C -->|Xác nhận| SRC["Sourcing"]
    SRC --> B{"Shopee<br/>bị chặn?"}
    B -->|Không| A["Product + Review<br/>Analyzer"]
    B -->|Có| SN["Snapshot,<br/>gắn ngày quét"]
    SN --> A
    A --> P["Pricing"]
    P --> S["Scoring"]
    S --> R["Recommendation"]
    R --> F(["3 thẻ sản phẩm<br/>+ bảng so sánh"])
    F -.->|"Tin nhắn mới,<br/>đã qua Input Guard"| RT{"Follow-up<br/>Router"}
    RT -.->|Đổi ưu tiên| S
    RT -.->|Nhu cầu mới| INT
    F -.->|Tải ảnh voucher| V["Voucher Source"]
    OA(["Đã liên kết OAuth"]) -.->|Lấy ví khi bắt đầu run| V
    V -.->|Voucher ví| P

    classDef ai fill:#FCE4EC,stroke:#D82D8B,color:#222
    classDef code fill:#E3F2FD,stroke:#1E63B4,color:#222
    class G,INT,SRC,A,S,R,RT,V ai
    class C,B,SN,P,REJ code
```

---

## 4. Evidence Pipeline

Mỗi nhận xét hiển thị đều truy ngược được về mô tả hoặc bình luận gốc.

```mermaid
flowchart TD
    subgraph IN["Collect · Product + Review Analyzer"]
        W["Shopee"] --> AD["Shopee Adapter"]
        AD --> A["Haiku trích nhận xét<br/>+ trích dẫn"]
        A --> B{"Trích dẫn có trong<br/>mô tả / bình luận?"}
        B -->|Không| X["Bỏ, ghi Chưa rõ"]
    end
    DB[("PostgreSQL")]
    subgraph OUT["Present · Scoring + Recommendation"]
        S["Scoring<br/>Sonnet chấm theo rubric"] --> T["Sonnet viết lý do"]
        T --> C{"Số khớp<br/>dữ liệu?"}
        C -->|Có| CARD(["Thẻ sản phẩm"])
        C -->|Không| FB["Viết lại 1 lần,<br/>vẫn sai thì dùng mẫu câu"]
        FB --> CARD
    end
    B -->|Có| DB
    DB --> S

    classDef ai fill:#FCE4EC,stroke:#D82D8B,color:#222
    classDef code fill:#E3F2FD,stroke:#1E63B4,color:#222
    classDef ext fill:#F1F3F4,stroke:#777,color:#222
    class A,S,T,FB ai
    class AD,B,X,C code
    class W,DB ext
```

---

## 5. Design Principles

1. **LLM đọc, chấm và viết; code kiểm và quyết định.** Sonnet chấm từng tiêu chí theo rubric, mỗi điểm kèm lý do có nguồn; code kiểm kết quả, nhân weights, xếp hạng và tính giá sau voucher.
2. **Mọi kết luận đều có nguồn.** Mỗi nhận xét về chất lượng kèm trích dẫn nguyên văn từ bình luận gốc; trích dẫn không có thật thì bỏ.
3. **Không đoán.** Thiếu dữ liệu thì ghi "Chưa rõ", chấm tạm 5/10 và nói rõ trong phần lưu ý.
4. **Đứng về phía người mua.** Không xếp hạng theo quảng cáo, không cam kết rẻ nhất; rủi ro cao thì cảnh báo đỏ và loại khỏi top 3.
5. **Dữ liệu có dự phòng.** Shopee Adapter cắm-rút được; bị chặn thì dùng Snapshot, luôn ghi rõ ngày quét.
6. **Input không đáng tin.** Tin nhắn qua Input Guard; mô tả, bình luận và ảnh voucher chỉ là dữ liệu, không phải lệnh.
7. **Tôn trọng dữ liệu cá nhân.** Không dùng cookie; OAuth chỉ xin quyền đọc voucher, token mã hóa và xóa theo session; ảnh voucher xóa ngay sau khi đọc.

---

## 6. Module Map

```
backend/
  app/
    main.py
    api/            # REST endpoints + SSE stream
    orchestrator/   # Orchestrator: orchestrator.py, events.py · Input Guard: input_guard.py · Follow-up Router: followup_router.py
    pipeline/       # Pipeline: intake.py, sourcing.py, product_analyzer.py, review_analyzer.py, pricing.py, scoring.py, recommendation.py
    voucher_source/ # Voucher Source: base.py, screenshot.py (ảnh), shopee_oauth.py (Shopee OAuth)
    shopee_adapter/ # Shopee Adapter: base.py, live.py, normalize.py, store.py, snapshot.py, guarded.py, link_parser.py, factory.py
    llm/            # Claude API: client.py, prompts/, schemas.py
    db/             # PostgreSQL: models.py, repo.py, migrations/
    jobs/           # snapshot_seed.py (Snapshot Seed, chỉ dùng cho demo)
  tests/            # test_scoring_validation.py, test_weights.py, test_quote_check.py, test_fake_review_signals.py,
                    # test_pricing.py, test_link_parser.py, test_guarded_source.py
```

---

## 7. Tech Stack

| Layer          | Choice                                                                                                   |
| -------------- | -------------------------------------------------------------------------------------------------------- |
| API            | Python · FastAPI · SSE                                                                                   |
| LLM            | Claude Sonnet 5.5 (Intake, Scoring, writer, đọc ảnh voucher) · Claude Haiku 5.5 (guard, routing, phân tích)       |
| Shopee data    | Shopee Adapter cắm-rút: `live.py` (cách cào chờ chốt) → `normalize.py` (chuẩn hóa 1 lần) → DB · `snapshot.py` (đọc lại dữ liệu demo đã chuẩn hóa)                     |
| Database       | PostgreSQL                                                                                               |
| Demo fallback  | Snapshot Seed chạy tay trước demo, 3–5 kịch bản; bỏ khi chạy thật                                                 |
| Voucher        | Voucher shop từ trang sản phẩm · ảnh ví (Sonnet đọc ảnh) · Shopee OAuth (chờ hợp tác, demo mô phỏng)     |
