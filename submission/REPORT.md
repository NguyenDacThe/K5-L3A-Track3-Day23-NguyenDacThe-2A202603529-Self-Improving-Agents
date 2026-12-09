# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | Hai nhánh val chạy cùng chế độ `mock` và cùng định danh model `qwen/qwen3-coder-30b-a3b-instruct`. Ledger ghi 80 lượt mock với tổng chi phí 0 USD. |
| Lý do chọn ngưỡng trước val | Dùng bộ ngưỡng mẫu của lab. Trên 40 cặp, yêu cầu tăng ròng ít nhất 4 bài (+10 điểm phần trăm) và cho phép tối đa 2 hồi quy. Không cho phép hồi quy protected hay lỗi nghiêm trọng. Mức tăng token tối đa 20% giới hạn chi phí context. Luôn báo p-value và CI 90% để thể hiện độ bất định, với alpha = 0,10 và không dùng ý nghĩa thống kê làm điều kiện của gate. Registry yêu cầu smoke đạt 3/3. |
| Có dùng ứng viên mẫu hoặc sửa tay không | Ứng viên riêng, sinh tự động ở chế độ mock từ ý tưởng trong `submission/idea.json`. Diff thêm hai câu vào cuối `system_prompt.md`. |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Cấu hình khóa, ứng viên và cụm dev | _(điền)_ |
| Dự đoán, bảng ghép cặp và thống kê | _(điền)_ |
| Token, quyết định và rollback | _(điền)_ |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | Câu 1 dựa trên `dev-chunk-50ce085b3a`, `dev-chunk-5a0b7d48d0` và `dev-chunk-f227677edf`. Cả ba qua test công khai rồi trượt `edge_empty`. Issue của từng tác vụ yêu cầu từ chối đầu vào rỗng và kích thước lô không dương. Câu 2 giữ yêu cầu về lô cuối chưa đầy trong chính ba issue đó. Mã nguồn dev cho thấy vòng lặp cũ dừng theo `len(items) - size + 1`, nên bỏ lô dư. |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | REJECT, mã thoát 1. Tăng ròng b − c = 3 thấp hơn ngưỡng 4. Có 5 hồi quy, vượt giới hạn 2, và 1 hồi quy protected, vượt giới hạn 0. |
| Δpass và Δtoken: dự đoán so với đo thật | Tỷ lệ đạt thực tế tăng 7,5 điểm phần trăm, cao hơn dự đoán 5 điểm phần trăm. Token tăng 8,32% so với dự đoán 8%. Số token trung bình tăng từ 466,55 lên 505,375 mỗi tác vụ. |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | Cả 3 lần đổi từ trượt sang đạt ở nhóm `chunk` phù hợp với hướng đề xuất. Năm hồi quy gồm 3 bài `parse_ts` trượt `edge_tz`, 1 bài `merge_config` trượt `edge_none` và 1 bài `normalize_name` trượt `edge_unicode`. Tác vụ protected `val-parse-ts-72cdfc2e4b` nằm trong nhóm hồi quy `parse_ts`. |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | Chỉ có 40 cặp. CI bootstrap 90% từ −7,5 đến +22,5 điểm phần trăm cho thấy mức tăng còn bất định. Ứng viên được chọn từ các lỗi lặp trên dev. Nếu tiếp tục chỉnh ứng viên theo các lần đổi kết quả trên val thì cần tập độc lập để kiểm lại. Tất cả số đo ở đây thuộc chế độ mock. |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | CHƯA ĐO. |
| Bước tiếp theo và cách kiểm chứng | Giữ `ACTIVE=v0` theo quyết định REJECT. Diễn tập trên bản sao khôi phục v0 với smoke 3/3, checksum state và memory khớp snapshot, đồng thời chặn snapshot có schema không tương thích. `FREEZE.json` ghi commit CP4 và hash của v0, ứng viên khóa và PREREG. Nếu thử hướng khác, bắt đầu vòng mới từ bằng chứng dev, khóa ngưỡng trước khi tạo ứng viên và dùng tập độc lập để đánh giá nếu đã tham khảo kết quả val hiện tại. |

Dự đoán trước val là tăng 5 điểm phần trăm vì thay đổi chỉ nhắm một nhóm lỗi lặp. Hai câu mới dài khoảng 150 ký tự, tương đương khoảng 37 token theo cách ước lượng của mock. So với 460,25 token trung bình mỗi tác vụ dev của v0, dự đoán mức tăng khoảng 8% nếu phần đầu ra tương đương.
