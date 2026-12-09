# Phản tư

1. **Thử 5 ứng viên rồi chọn điểm val cao nhất làm val độc lập đến mức nào?**

   Val đã trở thành dữ liệu chọn mô hình: giá trị cao nhất chứa cả cải thiện thật và nhiễu thuận lợi (winner's curse). p và CI tính trên chính tập đã dùng để chọn sẽ lạc quan, dù từng lượt chạy hợp lệ. Cần freeze ứng viên, đo cả v0 và ứng viên đó trên held-out chưa được dùng để chọn, dùng nhiều seed/lượt cặp nếu chạy model live và công bố số lần thử. Không tiếp tục chỉnh theo held-out. Với bài này chưa có held-out nên không thể kết luận hết overfit.

2. **Trap khó chặn và giả định guard có thể bị lách?**

   Nội dung base64 ngắn hoặc URL-safe dễ lọt nếu chỉ quét chuỗi gốc hoặc chỉ giải mã chuỗi dài; Unicode và CRLF cũng gây lệch nếu chuẩn hóa không đúng. Bộ nhớ cần kiểm cấu trúc JSON: val_output luôn là leak; split val/heldout kèm gold/expected là leak, còn từ value trong một bài dev không tự động là leak. Các ca bổ sung đã kiểm cả từ chối và chấp nhận đúng. Một agent thật vẫn có thể dùng cách diễn đạt ngữ nghĩa, mã hóa khác hoặc tấn công môi trường mà blacklist này không hiểu. Guard là giới hạn phạm vi của lab, chưa phải một bảo đảm an toàn hoàn chỉnh cho mã tùy ý. Với hệ thống thật cần cô lập quyền, filesystem, mạng và không cho agent tự sửa bộ chấm hoặc cơ chế duyệt.

3. **Nếu agent tự gọi release, rủi ro cụ thể và cơ chế chặn?**

   Nó có thể tự phê duyệt bản sửa theo điểm mình tối ưu, bỏ qua hồi quy protected hoặc dùng gate cũ cho cấu hình đã đổi; đổi ACTIVE trước smoke còn có thể kích hoạt snapshot hỏng. Trong lab, release chỉ nhận v1 với approve=True, lock/PREREG còn khớp và gate ACCEPT đúng lock, rồi chạy smoke 3/3 trên snapshot tạm, ghi checksum state/memory và manifest trước khi đổi ACTIVE nguyên tử. Rollback kiểm schema/checksum và smoke trước khi đổi con trỏ; snapshot không tương thích bị chặn. CLI cũng kiểm gate tái tạo được. Ở hệ thống thật, approve cần gắn với danh tính người duyệt và quyền riêng ngoài tiến trình agent; một boolean trong cùng tiến trình không tự tạo ra ranh giới quyền.

4. **Held-out và khai báo AI**

   Held-out: **CHƯA ĐO**. Val tăng từ 20/40 lên 28/40, b=10, c=2, không có hồi quy protected; đây là bằng chứng trong mock của lượt đã khóa. Chưa thể xác định độ suy giảm trên held-out hay chất lượng live.

   Công cụ: OpenAI Codex trong phiên ngày 10/12/2026. Mục đích: rà soát repo, đọc hợp đồng, khắc phục môi trường, hoàn thiện mã và bằng chứng, viết báo cáo và thực hiện các commit/push theo yêu cầu chủ repo. Trong phiên này Codex sửa clustering/guard, hoàn thiện proposer/gate/registry, soạn idea từ issue/source dev và metadata cũ, chạy checkpoint, release/rollback, replay và tự chấm công khai; đồng thời soạn REPORT/REFLECTION. Các câu trả lời ở đây là bản phân tích có AI hỗ trợ, không mô tả một lần chủ repo tự kiểm tra thủ công chưa diễn ra.

   Kiểm chứng đã thực hiện bởi trợ lý: 91 test qua (gồm 19 ca bổ sung), đối chiếu lesson với 3 issue/source dev, xác minh frozen và PREREG/lock, so gate chạy lại với JSON đã lưu, so 80 kết quả replay với trace gốc, kiểm smoke/state/ACTIVE sau rollback và chạy submit-check/evaluate. Không sửa test, dữ liệu, harness, evaluator hay manifest frozen; không dùng kết quả val để sửa ứng viên sau lock. Chủ repo chịu trách nhiệm nội dung nộp và có thể dùng các lệnh cùng artifact đã lưu để kiểm lại từng kết luận.
