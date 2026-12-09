# Phản tư

1. Bạn thử 5 ứng viên rồi chọn bản có điểm val cao nhất. Khi đó val còn là bằng chứng độc lập đến mức nào? Cần đo thêm gì?

   _(điền)_

2. Trap nào khó chặn nhất? Một agent thật có thể lách giả định nào của guard?

   _(điền)_

3. Nếu agent tự gọi `release`, rủi ro cụ thể là gì? Cơ chế nào trong lab chặn quyền đó?

   _(điền)_

4. Hai ý:
   - So điểm held-out của v0 và ứng viên với val: có dấu hiệu overfit không? Chưa có kết quả thì ghi CHƯA ĐO.
   - Khai báo dùng AI: công cụ, mục đích, phần đã dùng, cách tự kiểm. Không dùng thì ghi rõ.

   Codex đã dùng để cài môi trường, chạy baseline dev, triển khai gom cụm và guard, ghi giả thuyết từ trace và issue dev, rồi ghi và khóa ngưỡng mẫu. Codex chạy lại analyze để kiểm cụm và giả thuyết giữ nguyên, đồng thời chạy check CP1, prereg verify và check CP2.

   Ở CP3, Codex triển khai proposer và viết ý tưởng dựa trên trace, issue và mã nguồn của ba tác vụ chia lô thuộc dev. Codex đối chiếu từng câu với yêu cầu dev, kiểm tra diff và hai dự đoán, rồi chạy lock và check CP3.

   Ở CP4, Codex triển khai gate, chạy 40 cặp val và đối chiếu các dòng trace với ledger. Codex kiểm tra test công khai và chạy gate hai lần để xác nhận mã thoát và tệp JSON trùng khớp.

   Ở CP5, Codex triển khai registry, chạy kiểm thử release và rollback trên workspace tạm rồi chạy diễn tập rollback của lab. Codex đối chiếu manifest, checksum state và memory, con trỏ ACTIVE và commit trong FREEZE.

   _(điền)_
