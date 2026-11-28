# Requirements: Trợ lý mua sắm AI (MoMo TechDay 2026)

> Phiên bản: 28/11/2026 · Hạn nộp vòng loại: 23:59:59 ngày 03/12/2026 · Chung kết: 11/12/2026
> Nhóm: Trí, Âu, Bảo

---

## 1. Tổng quan và định vị

**Một câu:** Trợ lý AI giúp người mua online chọn được sản phẩm *phù hợp và đáng mua*. Trợ lý đọc mô tả và bình luận của người mua để phân tích chất lượng thật, không chỉ so giá.

**Định vị:**
- Tư vấn sản phẩm phù hợp với nhu cầu của người dùng. **Không cam kết rẻ nhất thị trường.**
- Đứng về phía người mua. Không bán hàng, không xếp hạng theo quảng cáo.
- Minh bạch: mọi kết luận đều có lý do và có nguồn (link sản phẩm, trích ý từ bình luận). Thông tin không có thì ghi "Chưa rõ", không đoán.

**Vấn đề giải quyết:**
- Một món hàng có hàng trăm lựa chọn, mô tả na ná nhau, khó biết món nào đáng tiền.
- Bình luận quá nhiều, lẫn review ảo, người mua không có thời gian đọc.
- Giá niêm yết khác giá thật phải trả, vì voucher của mỗi người khác nhau.

---

## 2. Người dùng mục tiêu

- Người dùng cá nhân mua sắm online trên Shopee (bản nộp), sau này thêm TikTok Shop và các sàn khác.
- Đã biết mình cần mua gì nhưng phân vân chọn món nào, hoặc có sẵn một link sản phẩm và muốn biết có đáng mua không.

---

## 3. Phạm vi

### 3.1. Làm trong bản nộp (MVP)
| Mã | Tính năng |
|---|---|
| F1 | Chat hỏi nhu cầu: hiểu yêu cầu, hỏi thêm 2–4 câu ngắn (ngân sách, mục đích dùng, ưu tiên). |
| F2 | Hai cách bắt đầu: (a) mô tả nhu cầu, (b) dán link sản phẩm Shopee. |
| F3 | Tìm sản phẩm trên Shopee: lấy danh sách ứng viên đồng nhất hoặc tương đương. |
| F4 | Đọc và phân tích từng sản phẩm: mô tả, thông số, giá, số lượt bán, điểm sao, thông tin shop. |
| F5 | Phân tích bình luận bằng AI: tóm tắt khen/chê theo đúng nhu cầu người dùng, cảnh báo dấu hiệu review ảo. |
| F6 | Chấm điểm "đáng mua" theo bộ tiêu chí (mục 5) và trọng số theo ưu tiên của người dùng. |
| F7 | Trả về danh sách **3 sản phẩm đề xuất**: điểm, lý do chọn, điểm cần lưu ý, link mua. |
| F8 | So sánh nhanh giữa các sản phẩm đề xuất (bảng ngang 3 cột). |
| F9 | Giá thật phải trả (bản demo): người dùng **chụp màn hình ví voucher** hoặc trang thanh toán, AI đọc ảnh rồi tính lại giá cuối cho từng sản phẩm. |
| F10 | Hiển thị tiến trình: người dùng thấy bot đang làm bước nào (đang tìm, đang đọc bình luận, đang chấm điểm). |

### 3.2. Để sau (chỉ trình bày trong slide, ghi rõ là hướng phát triển)
- **Voucher tự động:** liên kết tài khoản chính thức (OAuth) qua hợp tác MoMo × Shopee, không đọc cookie.
- **Livestream:** báo sản phẩm sắp có phiên live và giá live rẻ hơn bao nhiêu. Hiện chưa có nguồn dữ liệu.
- **Nhiều sàn:** TikTok Shop, Lazada, Tiki. Bảo đang thử TikTok; nếu lấy được ổn định thì cân nhắc đưa vào MVP.
- Theo dõi giá, báo khi giá về mức mục tiêu.
- Lịch sử giá, phát hiện "giảm giá ảo".

### 3.3. Không làm
- Không đặt hàng thay người dùng, không thanh toán thay.
- Không đọc cookie hay dữ liệu đăng nhập của người dùng.
- Không cam kết "rẻ nhất".

---

## 4. Luồng người dùng

1. Người dùng mở web, vào thẳng khung chat.
2. Người dùng gõ nhu cầu (ví dụ: "tai nghe bluetooth dưới 500k, đeo chạy bộ") hoặc dán link sản phẩm.
3. Bot hỏi thêm 2–4 câu bằng chip bấm nhanh: ngân sách, mục đích, ưu tiên (Giá / Chất lượng / Độ bền / Giao nhanh).
4. Bot tóm tắt yêu cầu và bộ tiêu chí. Người dùng bấm **"Xác nhận & tìm"**.
5. Bot chạy, hiện tiến trình từng bước.
6. Bot trả **3 sản phẩm đề xuất**, mỗi thẻ có: điểm đáng mua, giá, 1 câu lý do, khen/chê nổi bật, cảnh báo nếu có, link Shopee.
7. Người dùng bấm vào 1 sản phẩm để xem chi tiết: phân tích bình luận, điểm từng tiêu chí, thông tin shop.
8. (Tuỳ chọn) Người dùng tải ảnh ví voucher lên → bot tính lại giá cuối và cập nhật thứ tự nếu cần.
9. Người dùng bấm link để tự mua trên Shopee.
10. (Mở rộng) Thẻ MoMo: thanh toán qua MoMo, ưu đãi ví, trả sau.

---

## 5. Bộ tiêu chí "đáng mua"

| Nhóm | Ý nghĩa | Dữ liệu dùng |
|---|---|---|
| Phù hợp nhu cầu | Đúng mục đích, đúng thông số người dùng cần | Mô tả, thông số, câu trả lời của người dùng |
| Chất lượng thực tế | Người đã mua nói gì sau khi dùng | Bình luận, ảnh review, điểm sao |
| Giá trị so với giá | Đáng tiền so với các lựa chọn cùng tầm | Giá, giá trên đơn vị (nếu có), voucher |
| Độ tin cậy shop | Shop uy tín, ít rủi ro | Shop Mall/Yêu thích, tỉ lệ phản hồi, thời gian hoạt động, lượt bán |
| Rủi ro | Hàng giả, review ảo, mô tả không khớp | Bình luận lặp, review không nội dung, khen/chê mâu thuẫn |
| Giao hàng & đổi trả | Giao nhanh, đổi trả dễ | Nơi gửi hàng, chính sách đổi trả |

**Trọng số mặc định:** Phù hợp 25 · Chất lượng 25 · Giá trị 20 · Tin cậy shop 15 · Rủi ro 10 · Giao hàng 5.
Trọng số đổi theo ưu tiên người dùng chọn ở bước 3. Ví dụ ưu tiên "Giá" thì Giá trị lên 30.

**Quy tắc:**
- Thiếu dữ liệu thì ghi "Chưa rõ", chấm tạm 5/10 và nói rõ trong phần lưu ý.
- Mỗi kết luận về chất lượng phải dẫn được về bình luận gốc (ít nhất 1 trích ý ngắn, có link).
- Rủi ro cao (ví dụ nghi hàng giả) thì cảnh báo đỏ, không đưa vào top 3 dù điểm cao.

---

## 6. Dữ liệu

| Nguồn | Dùng cho | Trạng thái |
|---|---|---|
| Shopee (trang sản phẩm, bình luận, shop) | F3–F8 | Bảo thử thấy chưa bị chặn nhiều. **Cần thử đọc liên tục 20–30 sản phẩm** để chắc. |
| TikTok Shop | Mở rộng | Bảo đang thử. |
| Ảnh voucher người dùng tải lên | F9 | AI đọc ảnh (OCR + LLM). |

**Dự phòng bắt buộc:** lưu sẵn dữ liệu (cache) cho 3–5 kịch bản demo. Nếu lúc giám khảo dùng thử mà Shopee chặn, bot vẫn chạy được trên dữ liệu đã lưu, kèm nhãn ngày quét.

---

## 7. Vai trò của MoMo

- **Bản nộp:** thẻ thanh toán qua MoMo, ưu đãi ví, trả sau ở bước cuối. Chỉ là phần mở rộng, không phải lõi.
- **Câu chuyện hợp tác (slide):** MoMo hợp tác dần với từng sàn, bắt đầu từ Shopee. Sàn được lợi vì có thêm đơn từ người dùng MoMo, nên cấp API chính thức (sản phẩm, bình luận, voucher qua OAuth) để bot không bị chặn. Các sàn khác thêm sau.

---

## 8. Yêu cầu phi chức năng

- **Không bịa:** mọi giá, thông số, nhận xét đều lấy từ dữ liệu đã đọc. Không có thì ghi "Chưa rõ".
- **Minh bạch:** luôn hiển thị tiến trình và nguồn.
- **Tốc độ:** trả kết quả trong khoảng 30–60 giây cho 1 yêu cầu. Lâu hơn thì hiện tiến trình rõ.
- **Thiết kế:** clean, nhận diện giống MoMo TechDay (màu hồng chủ đạo), không chèn logo MoMo. Mở web là vào chat ngay.
- **Chạy online:** giám khảo tự dùng thử được bằng link và tài khoản thử.

---

## 9. Yêu cầu nộp bài (theo thể lệ)

- [ ] Link web chạy online + tài khoản dùng thử
- [ ] File PDF 1 trang A4 hướng dẫn dùng thử
- [ ] Source code .zip + README (khai báo nguồn dữ liệu, tài sản có sẵn, công cụ AI đã dùng, kể cả Claude)
- [ ] Slide tối đa 10 trang (PDF)
- [ ] Video tối đa 3 phút (MP4)

---

## 10. Rủi ro và cách xử lý

| Rủi ro | Cách xử lý |
|---|---|
| Shopee chặn khi đọc nhiều sản phẩm | Giới hạn số sản phẩm mỗi lần tìm, cache kết quả, có dữ liệu dự phòng cho demo. |
| Lấy voucher bằng cookie bị coi là vi phạm điều khoản/bảo mật | Không dùng cookie. Demo bằng ảnh chụp ví voucher; tương lai dùng OAuth qua hợp tác chính thức. |
| AI phân tích bình luận sai hoặc bịa | Bắt buộc dẫn trích ý và link bình luận gốc; kiểm tra tay các kịch bản demo. |
| Giám khảo so với Shopee AI hoặc ChatGPT | Chuẩn bị 1 slide so sánh cùng một yêu cầu trên các công cụ; nhấn mạnh phân tích bình luận theo nhu cầu, cảnh báo rủi ro, giá sau voucher của chính người dùng. |
| Livestream không có dữ liệu | Để ở "hướng phát triển", không hứa trong bản nộp. |
| Thiếu thời gian | Chỉ làm F1–F10, ưu tiên theo thứ tự: F1, F3–F7, F10, rồi F8, F9. |

---

## 11. Việc cần chốt / cần làm ngay

- [ ] Bảo: thử đọc liên tục 20–30 sản phẩm Shopee (trang sản phẩm + bình luận), báo lại có bị chặn không.
- [ ] Bảo: thử TikTok Shop, báo lại lấy được những trường nào.
- [ ] Chọn 3–5 kịch bản demo (nhóm hàng có nhiều lựa chọn, nhiều bình luận, ví dụ tai nghe, kem chống nắng, nồi chiên không dầu).
- [ ] Kiểm tra Shopee đã có trợ lý AI mua sắm chưa và làm được gì, để định vị khác biệt.
- [ ] Chốt stack (frontend, backend, LLM) và phân công.
- [ ] Cập nhật thiết kế Claude Design theo luồng mới (bỏ phần nhà cung cấp/AVL, thay bằng thẻ sản phẩm).
