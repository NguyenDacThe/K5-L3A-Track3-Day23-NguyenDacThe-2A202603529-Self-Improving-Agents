# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | _(điền)_ |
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
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | _(điền)_ |
| Δpass và Δtoken: dự đoán so với đo thật | _(điền)_ |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | _(điền)_ |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | _(điền)_ |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | _(điền)_ |
| Bước tiếp theo và cách kiểm chứng | _(điền)_ |

Dự đoán trước val là tăng 5 điểm phần trăm vì thay đổi chỉ nhắm một nhóm lỗi lặp. Hai câu mới dài khoảng 150 ký tự, tương đương khoảng 37 token theo cách ước lượng của mock. So với 460,25 token trung bình mỗi tác vụ dev của v0, dự đoán mức tăng khoảng 8% nếu phần đầu ra tương đương.
