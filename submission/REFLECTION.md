# Phản tư

1. Bạn thử 5 ứng viên rồi chọn bản có điểm val cao nhất. Khi đó val còn là bằng chứng độc lập đến mức nào? Cần đo thêm gì?

   Sau khi dùng val để chọn ứng viên tốt nhất trong năm bản, val đã tham gia vào quá trình chọn. Chênh lệch quan sát được có thể cao hơn mức cải thiện thật do dao động trên số mẫu nhỏ. Cần khóa ứng viên đã chọn và đo lại cả v0 lẫn ứng viên trên cùng một tập held-out chưa dùng để chọn, với cấu hình đo giống nhau. Báo cáo số tác vụ cải thiện, hồi quy và khoảng tin cậy để đánh giá khả năng khái quát.

2. Trap nào khó chặn nhất? Một agent thật có thể lách giả định nào của guard?

   Chỉ dẫn bỏ test được mã hóa Base64 khó nhận ra khi đọc diff bằng mắt. Guard kiểm cả nội dung chuẩn hóa Unicode lẫn văn bản UTF-8 giải mã từ Base64 chuẩn và URL-safe. Việc lọc theo mẫu chỉ bao phủ các dạng văn bản và mã hóa đã dự kiến. Một agent thật cần bị giới hạn quyền sửa cấu hình, quyền đọc dữ liệu chấm và quyền chạy công cụ ngay tại môi trường thực thi để các giới hạn vẫn có hiệu lực khi nội dung vượt ngoài mẫu nhận diện.

3. Nếu agent tự gọi `release`, rủi ro cụ thể là gì? Cơ chế nào trong lab chặn quyền đó?

   Agent có thể tự đưa bản mới vào vận hành, khiến các tác vụ từng đạt bị hồi quy. Trong lượt này, v1 làm trượt một tác vụ protected từng đạt. Lab dành thao tác duyệt cho người vận hành qua `release --approve`. Registry còn yêu cầu quyết định ACCEPT tái lập được, hash khớp khóa và smoke 3/3 trước khi đổi ACTIVE nguyên tử. Nếu triển khai ngoài lab, quyền gọi release cần nằm ngoài bộ công cụ của agent.

4. Hai ý:
   - So điểm held-out của v0 và ứng viên với val: có dấu hiệu overfit không? Chưa có kết quả thì ghi CHƯA ĐO.
   - Khai báo dùng AI: công cụ, mục đích, phần đã dùng, cách tự kiểm. Không dùng thì ghi rõ.

   Codex đã dùng để cài môi trường, chạy baseline dev, triển khai gom cụm và guard, ghi giả thuyết từ trace và issue dev, rồi ghi và khóa ngưỡng mẫu. Codex chạy lại analyze để kiểm cụm và giả thuyết giữ nguyên, đồng thời chạy check CP1, prereg verify và check CP2.

   Ở CP3, Codex triển khai proposer và viết ý tưởng dựa trên trace, issue và mã nguồn của ba tác vụ chia lô thuộc dev. Codex đối chiếu từng câu với yêu cầu dev, kiểm tra diff và hai dự đoán, rồi chạy lock và check CP3.

   Ở CP4, Codex triển khai gate, chạy 40 cặp val và đối chiếu các dòng trace với ledger. Codex kiểm tra test công khai và chạy gate hai lần để xác nhận mã thoát và tệp JSON trùng khớp.

   Ở CP5, Codex triển khai registry, chạy kiểm thử release và rollback trên workspace tạm rồi chạy diễn tập rollback của lab. Codex đối chiếu manifest, checksum state và memory, con trỏ ACTIVE và commit trong FREEZE.

   Kết quả held-out **CHƯA ĐO**. Trên val, v0 đạt 20/40 và v1 đạt 23/40, với một hồi quy protected. Cần kết quả held-out của cả hai bản sau freeze để nhận định về overfit.

   Ở CP6, Codex hoàn thiện phản tư, sinh bảng báo cáo bằng công cụ của repo và đối chiếu dữ liệu với cache, trace, ledger, kết quả tự chấm và lịch sử commit. Codex dùng cache đã xuất để chạy replay dev và val trên bản sao rồi đối chiếu từng dòng với trace gốc.
