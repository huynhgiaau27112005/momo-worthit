# Trợ lý Thu mua AI cho Hộ kinh doanh & Doanh nghiệp nhỏ — Tổng quan ý tưởng

> Bài dự thi **MoMo TechDay 2026** — chủ đề _Imagine the Future Workspace (Human Centered. AI Powered)_
> Tài liệu này dành cho: (1) người thiết kế hệ thống, (2) Claude Design để thiết kế giao diện.

---

## 1. Tóm tắt một câu

**"Phòng thu mua bỏ túi cho hộ kinh doanh."**
Trợ lý AI hiểu nhu cầu mua hàng của doanh nghiệp, tự quét thông tin công khai về các nhà cung cấp, chấm điểm theo bộ tiêu chí của phòng thu mua, rồi đưa ra **danh sách nhà cung cấp PHÙ HỢP** (không phải rẻ nhất hay tốt nhất thị trường) kèm lý do và lợi ích. **Doanh nghiệp tự liên hệ và mua theo danh sách đề xuất.**

---

## 2. Bối cảnh cuộc thi (ràng buộc thiết kế)

- **Chủ đề đề bài:** sản phẩm AI thuộc ít nhất 1 trong 3 nhóm: Trợ lý AI · An ninh mạng · Chống lừa đảo.
  - Sản phẩm này thuộc **Trợ lý AI → Trợ lý mua sắm** ("đại diện người dùng trong hành trình mua sắm trực tuyến"), có thêm yếu tố **Chống lừa đảo** (Điểm an toàn nhà cung cấp).
- **Sản phẩm phải dùng được thật, trực tuyến:** giám khảo tự truy cập và dùng thử, không phải bản mẫu.
- **AI là thành phần cốt lõi**, không phải tính năng phụ.
- **Bài nộp:** hướng dẫn sử dụng ≤1 trang A4 (PDF, có link + tài khoản dùng thử) · mã nguồn .zip + README (khai báo công nghệ, tài sản có sẵn, thư viện, công cụ AI đã dùng) · slide ≤10 trang PDF (không sửa sau khi nộp) · video ≤3 phút MP4 quay sản phẩm chạy thật.
- **Tiêu chí chấm:** sáng tạo · chất lượng & độ hoàn thiện tại thời điểm nộp · tác động khi mở rộng. Top 5 vào chung kết.
- **Hạn nộp:** 23:59:59 ngày 03/12/2026. Chung kết 11/12/2026.

---

## 3. Vấn đề

- Doanh nghiệp lớn có **phòng thu mua** và **AVL (Approved Vendor List)**: danh sách nhà cung cấp đã được thẩm định và chấm điểm theo bộ tiêu chí (chất lượng, giao hàng, chi phí, tài chính, tuân thủ…).
- **Hộ kinh doanh và doanh nghiệp nhỏ không có phòng này**, nên mua theo cảm tính, lướt từng shop, khó so sánh, dễ mua dư, dễ gặp hàng nhái hoặc nhà cung cấp thiếu uy tín.
- **Thời điểm cấp bách:** từ 01/01/2026 bỏ thuế khoán, hộ kinh doanh phải tự kê khai và dùng hóa đơn điện tử. Vì vậy câu hỏi "nhà cung cấp có xuất hóa đơn, chứng từ rõ ràng không" trở thành tiêu chí quan trọng.

## 4. Người dùng mục tiêu

**Mọi hộ kinh doanh và doanh nghiệp nhỏ**, không phụ thuộc họ đang dùng nền tảng thanh toán nào.

| Persona | Mô tả | Ưu tiên |
| --- | --- | --- |
| **Chủ hộ kinh doanh (persona chính)** | Tự lo việc mua hàng, không có bộ phận thu mua riêng; 1–10 nhân viên | Giá, MOQ thấp, giao nhanh, có hóa đơn, không phải ôm hàng |
| **Bộ phận thu mua doanh nghiệp nhỏ** | Nhân viên/bộ phận thu mua tìm và so sánh nhà cung cấp theo yêu cầu của doanh nghiệp | Chất lượng, chứng nhận, năng lực cung ứng, pháp lý, công nợ |

---

## 5. Phạm vi của trợ lý

**Trợ lý làm (cốt lõi):**

1. Hiểu nhu cầu → 2. Tìm nguồn → 3. Thẩm định & chấm điểm → 4. **Đưa ra danh sách nhà cung cấp đề xuất** (xếp hạng, lý do, lợi ích, thông tin liên hệ, những điều cần hỏi khi liên hệ).

**Trợ lý KHÔNG làm:** liên hệ/đàm phán thay người dùng · đặt hàng · thanh toán · nhận hàng, đối chiếu · quản lý tồn kho. Doanh nghiệp **tự liên hệ và mua** theo danh sách.

---

## 6. Điểm khác biệt

1. **Đứng về phía người mua, trung lập giữa các nguồn.** Khác với Accio (trợ lý AI của Alibaba) vốn nằm trong hệ sinh thái Alibaba, trợ lý này so sánh nhiều nguồn và dám nói "mua ở đại lý trong nước lợi hơn".
2. **"Phù hợp, không phải tốt nhất":** trọng số chấm điểm thay đổi theo quy mô và ưu tiên của từng doanh nghiệp.
3. **Chấm điểm có bằng chứng:** mỗi điểm số đi kèm nguồn công khai và độ tin cậy, có phát hiện dữ liệu mâu thuẫn.
4. **Lợi ích được nói rõ bằng con số:** không chỉ nói "nên chọn A", mà nói chọn A thì được gì (tiết kiệm bao nhiêu, giảm rủi ro gì, giảm vốn kẹt ra sao).
5. **Lớp chống lừa đảo:** Điểm an toàn riêng cho từng nhà cung cấp, cảnh báo cờ đỏ trước khi người dùng liên hệ.
6. **Tuân thủ thuế:** lọc theo khả năng xác minh pháp nhân và xuất hóa đơn.

**Học từ Accio:** thu đủ yêu cầu ngay từ đầu (giá mục tiêu, hạn cần hàng, quy cách) · gói trong một cuộc hội thoại · cảnh báo giá bất thường so với mặt bằng thị trường.

---

## 7. Quy trình 4 bước

| #   | Bước                      | Trợ lý làm                                                                                                                                                       | Người dùng làm                      |
| --- | ------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------- |
| 1   | **Hiểu nhu cầu**          | Hỏi tối đa 4 câu (mặt hàng, quy cách, số lượng, khu vực giao, có cần hóa đơn, ngân sách); quy đổi đơn vị, tính tổng số lượng → **Phiếu nhu cầu**                | Xác nhận hoặc sửa số lượng, ưu tiên |
| 2   | **Tìm nguồn**             | Quét website đại lý, danh bạ doanh nghiệp, web; gom danh sách dài                                                                                                | —                                   |
| 3   | **Thẩm định & chấm điểm** | Lọc điều kiện bắt buộc → chấm điểm có trọng số → Điểm an toàn; mỗi điểm có bằng chứng                                                                            | Có thể chỉnh trọng số               |
| 4   | **Danh sách đề xuất**     | Xếp hạng, nêu lý do + lợi ích cụ thể, phương án dự phòng, thông tin liên hệ chính thức, **checklist điều cần hỏi khi liên hệ** (VAT, công nợ, giá sỉ, hạn dùng…) | **Tự liên hệ và mua**               |

---

## 8. Bộ tiêu chí chấm điểm nhà cung cấp

**Điều kiện bắt buộc (không đạt → loại, nhưng vẫn hiển thị lý do):** MOQ ≤ nhu cầu · xác minh được pháp nhân / xuất được hóa đơn (nếu người dùng yêu cầu) · giao được tới khu vực · kịp thời gian cần hàng.

**Trọng số mặc định cho hộ kinh doanh / doanh nghiệp nhỏ cần hóa đơn** (thay đổi theo persona):

| Tiêu chí                                            | Trọng số |
| --------------------------------------------------- | -------- |
| Tổng chi phí                                        | 25%      |
| Chất lượng & nguồn gốc                              | 20%      |
| Pháp lý & hóa đơn                                   | 20%      |
| Giao hàng & cung ứng                                | 15%      |
| Độ tin cậy (thâm niên, đánh giá, dữ liệu nhất quán) | 15%      |
| Công nợ                                             | 5%       |

_(Doanh nghiệp lớn dùng khung AVL chuẩn: chất lượng 30% · năng lực/giao đúng hạn 25% · tổng chi phí 25% · tài chính 10% · tuân thủ 10%.)_

**Điểm an toàn (0–100), tách riêng:** cờ đỏ gồm giá thấp bất thường so với mặt bằng, shop mới lập, đánh giá trùng lặp, không có pháp nhân, tên/thông tin mâu thuẫn, nhiều số liên hệ khác nhau.

**Thông tin không công khai** (VAT, công nợ, giá sỉ theo số lượng) → không đoán, mà đưa vào **checklist cần hỏi khi liên hệ** và đánh dấu "chưa xác nhận".

---

## 9. Kịch bản demo

**Người dùng:** nhân viên thu mua (hoặc chủ) của một hộ kinh doanh / doanh nghiệp nhỏ, cần tìm nhà cung cấp cho một mặt hàng.

**Bước 1 — Phiếu nhu cầu:** người dùng mô tả nhu cầu bằng lời: mặt hàng, quy cách, số lượng, khu vực giao, có cần hóa đơn hay không. Trợ lý hỏi bổ sung tối đa 4 câu, quy đổi đơn vị, tính tổng số lượng cần mua và hiển thị **Phiếu nhu cầu** để người dùng xác nhận.

**Bước 2–3 — Tìm nguồn và thẩm định:** khu vực Tiến trình hiển thị trợ lý đang đọc nguồn nào, đã thẩm định bao nhiêu nhà cung cấp. Kết quả là bảng so sánh, trong đó demo cần có đủ 3 trường hợp:

| Nhà cung cấp | Giá | Pháp lý | Kết luận |
| --- | --- | --- | --- |
| NCC A | Giá hợp lý, chính sách giao hàng rõ | MST đã xác minh, nguồn gốc rõ | ✅ Đề xuất số 1 |
| NCC B | Rẻ nhất | Không xác định được pháp nhân | ❌ Trượt điều kiện hóa đơn |
| NCC C | Giá trên trang mâu thuẫn | Có MST | ⚠️ Dự phòng, cần xác minh giá |

Mỗi dòng có điểm theo 6 tiêu chí, Điểm an toàn và link bằng chứng.

**Bước 4 — Danh sách đề xuất:**

- **Lý do và lợi ích bằng con số:** chênh lệch tổng chi phí so với nơi rẻ nhất, đơn giá quy đổi, phương án chia đợt mua để giảm vốn kẹt.
- **Liên hệ qua kênh chính thức** của nhà cung cấp.
- **Checklist khi liên hệ:** có xuất VAT không, có công nợ không, giá khi mua số lượng lớn, hạn dùng/bảo hành, tài khoản nhận tiền có đứng tên công ty không.
- **Dự phòng và minh bạch:** nêu NCC dự phòng; nói rõ NCC rẻ hơn bị loại vì lý do gì.

**Bước 5 — Điều chỉnh:** người dùng đổi trọng số (ví dụ ưu tiên giao nhanh) thì xếp hạng cập nhật ngay; lưu nhà cung cấp phù hợp vào AVL.

> Dữ liệu nhà cung cấp trong demo lấy từ kết quả quét thật. UI hiển thị ngày cập nhật dữ liệu; thông tin chưa công khai ghi rõ "cần hỏi".

---

## 10. Nguồn dữ liệu & phát hiện kỹ thuật (cho người thiết kế hệ thống)

| Nguồn                                      | Tình trạng thực tế                                                                                   | Hướng xử lý                                                                        |
| ------------------------------------------ | ---------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------- |
| **Website đại lý trong nước**              | Công khai giá; nhiều trang có dữ liệu giá có cấu trúc (schema.org offers)                            | **Nguồn chính:** tìm kiếm web + trích xuất bằng AI                                 |
| Danh bạ doanh nghiệp (Trang Vàng, tra MST) | Xác minh pháp nhân, năm thành lập                                                                    | Dùng cho điểm Pháp lý                                                              |
| Shopee                                     | Chặn bot ngay bằng CAPTCHA; Open Platform là API cho người bán, không có API tìm sản phẩm chính thức | Chỉ dùng làm giá tham chiếu, qua dịch vụ dữ liệu bên thứ ba nếu có (phải khai báo) |
| 1688 / Alibaba                             | 1688 bắt đăng nhập; API chính thức cần đăng ký và được duyệt                                         | Lộ trình sau                                                                       |
| VAT, công nợ, giá sỉ                       | **Gần như không bao giờ công khai**                                                                  | Đưa vào checklist "cần hỏi khi liên hệ"                                            |

**Yêu cầu chất lượng dữ liệu:** đối chiếu chéo nhiều nguồn; phát hiện giá vô lý hoặc thông tin mâu thuẫn; hiển thị độ tin cậy và ngày cập nhật cho từng con số.

---

## 11. Cấu trúc sản phẩm (chức năng)

> Giao diện chi tiết (bố cục, màu, font, nội dung mẫu) nằm trong file riêng **design-brief-claude-design.md**, dùng để đưa cho Claude Design.

**Dạng sản phẩm:** website chatbot. Mở link là vào **khung chat ngay**, không có onboarding hay form đăng ký. Thông tin doanh nghiệp (loại hình, quy mô, khu vực, có cần hóa đơn không) được AI hỏi dần trong cuộc trò chuyện.

**4 khu vực chức năng:**

| Khu vực                        | Chức năng                                                                                                                                                                                                 | Dữ liệu/API backend cần có                                         |
| ------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------ |
| **Chat**                       | Thu nhu cầu, hiển thị Phiếu nhu cầu, trả danh sách đề xuất dạng thẻ                                                                                                                                       | Lưu hội thoại; LLM điều phối các bước 1–4                          |
| **Tiến trình**                 | Hiển thị agent đang làm bước nào, đang đọc nguồn nào, đã tìm/thẩm định bao nhiêu nhà cung cấp                                                                                                             | Luồng sự kiện thời gian thực (SSE/WebSocket) từ agent              |
| **Thông tin nhà cung cấp**     | Hồ sơ khai thác được: pháp lý (MST, năm thành lập), liên hệ chính thức, giá & chính sách, điểm theo 6 tiêu chí, Điểm an toàn, cờ đỏ, bằng chứng (link + ngày + độ tin cậy), checklist cần hỏi khi liên hệ | Bảng `suppliers`, `evidence`, `scores`; tác vụ quét + trích xuất   |
| **AVL (Nhà cung cấp tin cậy)** | (a) Bộ tiêu chí: trọng số, điều kiện bắt buộc, mẫu theo loại hình; (b) danh sách nhà cung cấp đã lưu/duyệt theo mặt hàng, trạng thái, ghi chú                                                             | Bảng `criteria_profiles`, `avl_entries`; chấm lại khi đổi trọng số |

**Nguyên tắc sản phẩm:**

- Con người quyết định: trợ lý chỉ đề xuất, người dùng tự liên hệ và mua.
- Minh bạch: mỗi con số có nguồn; dữ liệu cũ hoặc mâu thuẫn được đánh dấu; thông tin chưa xác nhận ghi rõ "cần hỏi".
- Ngôn ngữ đơn giản, tiếng Việt đời thường trên UI.
- Nhận diện hình ảnh theo phong cách MoMo TechDay (màu, font, bo góc) nhưng **không dùng logo MoMo**. Chi tiết trong design brief.

---

## 12. Phần mở rộng: tích hợp MoMo (không phải cốt lõi)

**Ý tưởng:** tại danh sách đề xuất, trợ lý biết doanh nghiệp **sắp mua gì, của ai, khoảng bao nhiêu tiền**. Đây là thời điểm phù hợp để MoMo **kích cầu gói vay nhập hàng** hoặc **mua trước trả sau (BNPL) với các nhà cung cấp trong danh sách**.

**MoMo được lợi:**

- Tiếp cận khách hàng vay đúng lúc có nhu cầu thật, với mục đích vay rõ ràng (nhập hàng từ nhà cung cấp đã được thẩm định).
- Dữ liệu nhu cầu nhập hàng của hộ kinh doanh, hỗ trợ đánh giá tín dụng.
- Có lý do để mời nhà cung cấp tham gia MoMo (nhận thanh toán, chấp nhận trả sau).

**Vì sao chỉ là mở rộng:** phụ thuộc nhiều yếu tố bên ngoài, như việc mời nhà cung cấp dùng MoMo và chấp nhận BNPL, chính sách cho vay và đối tác tài chính. Sản phẩm cốt lõi phải hoạt động đầy đủ **mà không cần MoMo**.

---

## 13. Phạm vi bản dự thi

**Làm thật:** bước 1–4, quét dữ liệu thật từ website đại lý trong nước và danh bạ doanh nghiệp.
**Trình bày như lộ trình:** module tài chính MoMo (mục 12) · thêm nguồn 1688/Alibaba qua API chính thức · thêm ngành hàng.

## 14. Câu hỏi còn mở

- Đội dùng stack gì (frontend/backend), mô hình AI nào, API tìm kiếm web nào?
- Demo tập trung vào những danh mục mặt hàng nào (để quét sẵn dữ liệu)?
- Nhắc: README phải khai báo nguồn dữ liệu, dịch vụ bên thứ ba và công cụ AI đã dùng (kể cả Claude).
