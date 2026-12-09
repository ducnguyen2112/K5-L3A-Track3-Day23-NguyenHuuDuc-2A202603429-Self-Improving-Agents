# Báo cáo quyết định — t3d23

Nguyễn Hữu Đức — 2A202603429. Hoàn thiện ngày 10/12/2026 (ICT).

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | `mock`, model định danh `qwen/qwen3-coder-30b-a3b-instruct`; không gọi model qua mạng. Python 3.12.16, pytest 8.4.2, WSL Ubuntu. Tổng chi phí ledger: 0.00 USD. |
| Lý do chọn ngưỡng trước val | Giữ nguyên PREREG trong CP2 `8a384a8`: gain tối thiểu 4/40 (+10 pp); tối đa 2 bài bị làm hỏng; protected và critical bằng 0; token tăng tối đa 20%. Đây là giải thích bổ sung khi rà soát, vì CP2 cũ chưa lưu lý do. Significance không bắt buộc, alpha 0,10; vẫn báo p và CI. |
| Có dùng ứng viên mẫu hoặc sửa tay không | Không dùng `example_v1`. Snapshot và metadata do `propose` sinh từ `submission/idea.json`; `used_example=false`, `edited_by_human=false`. Câu lesson được Codex soạn từ dev; không sửa snapshot sau khi khóa. |

Khi bắt đầu rà soát, repo có CP1, CP2 và commit `3ab5084` mang nhãn CP4, nhưng chỉ lưu metadata ứng viên và gate ERROR; không có lock ứng viên hoặc trace val hợp lệ để kiểm lại. Proposer còn sửa dở, gate và registry còn TODO. Lịch sử này được giữ nguyên. Đợt hoàn thiện bổ sung CP0 `eeaf925`, CP1 `5ee7236`, CP2 `8209ea5`, CP3 `f0b5157` và CP4 `4fb79fb`. CP3 chứa lock trước commit trace val mới; PREREG không thay đổi. Không thể dùng những tệp còn lại ban đầu để kết luận về các lần chạy chưa được lưu trước đó.

## Bảng từ bằng chứng

Khối dưới do `python run.py report-tables` sinh trực tiếp từ JSON, không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Ứng viên | v1 |
| Tệp thay đổi | system_prompt.md |
| SHA-256 cấu hình v0 | 964ede15b100d6215f1234a16d2165c93deacaf6119de153417ed8f2e63e973c |
| SHA-256 cấu hình ứng viên | f6b3410c13eff706c3d7969158932ceadd292f4e5bc38611108027a4235f5169 |
| Cụm dev | chunk:edge_empty (3), dedupe:edge_order (3), moving_average:edge_window (3) |
| Dự đoán Δpass | 15.0 pp |
| Dự đoán Δtoken | 5.0 % |
| Cùng đạt / cải thiện b / hồi quy c / cùng trượt | 18 / 10 / 2 / 10 |
| Hồi quy protected | 0 |
| Δpass | 20,00 pp |
| McNemar exact p | 0,0386 |
| Khoảng tin cậy 90 % | 7,50 đến 32,50 pp |
| Δtoken | 13,18 % |
| Quyết định | ACCEPT |
| Rollback | v0, smoke 3/3 |
<!-- /tables:auto -->

## Giả thuyết và nguồn của từng câu lesson

Cụm chọn là `chunk:edge_empty`, gồm 3 tác vụ: `dev-chunk-50ce085b3a`, `dev-chunk-5a0b7d48d0`, `dev-chunk-f227677edf`. Cả ba qua visible nhưng trượt evaluator với `edge_empty`. Chỉ dùng trace dev và issue/source dev để viết câu thêm; không lấy câu chữ từ mock implementation, patches, evaluator hoặc val.

1. “For batching tasks, follow the issue's empty-input and size rules explicitly: when the contract rejects empty input or nonpositive size, reject those inputs before processing.” Cả ba `tasks/dev/<task_id>/issue.md` đều ghi “Reject empty input and nonpositive size.” Bản metadata ban đầu vừa yêu cầu reject empty vừa return empty; câu mới giải quyết mâu thuẫn theo hợp đồng dev trước khi khóa.
2. “Keep the final partial batch and preserve the order of items.” Ba issue đều yêu cầu giữ batch cuối chưa đầy. Source dev duyệt các lát cắt theo thứ tự nhưng dừng ở `len(items)-size+1`, có thể bỏ phần cuối. Yêu cầu giữ thứ tự được suy từ cách source chia các lát cắt liên tiếp; không áp đặt một thứ tự mới.

Thay đổi duy nhất là nối hai câu vào `system_prompt.md`. Skill, memory và state giữ nguyên. Proposer chỉ gửi tối đa 3 card dev, tóm tắt suite/passed/attempt/failed_tags và cấu hình v0. Guard chặn đường dẫn ngoài phạm vi, nội dung cấm và bản mã base64; không thực thi nội dung ứng viên.

## Quyết định và dự đoán

Gate `ACCEPT`, mã thoát 0. Tăng ròng b−c = 8 ≥ 4; c = 2 ≤ 2; c_protected = 0 và critical = 0 đều bằng 0; Δtoken = 13.1765% ≤ 20%. Không có lý do vi phạm. p = 0.03857422, CI bootstrap 90% [7.5, 32.5] pp; `require_significance=false` nên p không phải điều kiện duyệt. Gate đã được tính lại từ cùng trace và khớp toàn bộ JSON cùng mã thoát.

Dự đoán Δpass 15.0 pp, đo 20.0 pp: chênh +5.0 pp. Dự đoán token tăng 5.0%, đo 13.1765%: sai lệch +8.1765 điểm phần trăm. Dự đoán đã đánh giá thấp cả lợi ích và chi phí context. Token trung bình tăng từ 466.550 lên 528.025 mỗi tác vụ. Hai nhánh có cùng model, seed, run_id, budget và mode; chạy xen kẽ 40 cặp theo task_id đã khóa.

## Những bài đổi kết quả

Bảng này được script lập báo cáo sinh từ `gate_report.json.stats.flips`:

| Nhóm lỗi | b: trượt → đạt | c: đạt → trượt |
|---|---|---|
| chunk | `val-chunk-09ac7d7dec`, `val-chunk-0cb759c88b`, `val-chunk-3877a78313`, `val-chunk-89d0ae5397`, `val-chunk-aca6163b3d` | Không có |
| merge_config | `val-merge-config-ab1d9cd77f` | `val-merge-config-49cb7a0c98` |
| normalize_name | `val-normalize-name-9e8f1ddaab` | Không có |
| paginate | `val-paginate-2f5a39369a` | Không có |
| parse_ts | `val-parse-ts-8ddd7cdd5c` | Không có |
| round_money | `val-round-money-a9c0827bec` | `val-round-money-5f2bccfabe` |

Các hồi quy cần theo dõi:

- `val-merge-config-49cb7a0c98`: v0 đạt, v1 trượt; tag edge_none; protected = false.
- `val-round-money-5f2bccfabe`: v0 đạt, v1 trượt; tag edge_rounding; protected = false.

5 bài chunk chuyển từ `edge_empty` sang đạt, phù hợp với giả thuyết dev. Các flip ngoài chunk là quan sát của lượt mock khi prompt thay đổi; chưa đủ căn cứ để nói hai câu mới giải quyết nguyên nhân logic của từng họ đó. Đặc biệt merge_config và round_money có cả b lẫn c: tổng điểm tăng vẫn che được hai tác vụ bị làm hỏng. c = 2 đúng sát trần cho phép; không có dư địa cho hồi quy thứ ba.

## Release, rollback và tái lập

Sau ACCEPT, đã chạy `release --approve` và smoke 3/3. Diễn tập rollback chuyển v1 về v0, kiểm snapshot/state/memory trước khi đổi ACTIVE và chặn snapshot không tương thích. Kết quả: ACTIVE `v0`, smoke `3/3`, state_restored `True`, incompatible_blocked `True`. State SHA-256: `772360013c3b484ced87fc0a5b9e9b918afcd61e3d848ee6654db7dbff2662f7`; memory SHA-256: `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`. Rollback lặp giữ nguyên con trỏ; smoke trượt giữ ACTIVE cũ theo kiểm thử.

FREEZE ghi commit `4fb79fb9b2f6162871e0da0321d72d6cff897163`, ACTIVE `v0`. Đây là commit CP4 đã tồn tại khi freeze; các artifact freeze và rollback được commit sau đó ở CP5. Checksum ứng viên, PREREG và cấu hình v0 còn khớp lock.

`results/llm_usage.jsonl` và `results/llm_cache/` chứa ledger/cache gốc. `results/replay_check.json` và `results/replay/` ghi lượt replay riêng trên bản sao: khớp 40/40 task mỗi nhánh về passed, critical và failed_tags, 0 token và 0 USD; không ghi đè trace mock gốc. `results/verification.json` ghi 91 test đã qua, gồm 19 ca bổ sung về safety contract. Có thể chạy lại các ca bổ sung bằng `python -m pytest -q results/additional_contract_checks.py`.

## Giới hạn và bước tiếp theo

Val chỉ có 40 tác vụ tự sinh (8 protected), một seed và một lượt cặp; CI còn rộng và bootstrap giả định các cặp đại diện cho phân phối cần triển khai. Mock dùng phản hồi mô phỏng, nên kết quả không chứng minh chất lượng model live. Cách viết lesson vẫn là một quyết định chọn ứng viên dựa trên dev; nếu thử nhiều ứng viên rồi chọn theo val, val sẽ mất tính độc lập. Lịch sử ban đầu thiếu bằng chứng cũng giới hạn khả năng kiểm toán các hoạt động trước phiên hoàn thiện.

Held-out: **CHƯA ĐO**. Chưa có kết quả do giảng viên chạy sau freeze, nên chưa thể so với val hoặc khẳng định không overfit. Không chạy val_b/drift hay stretch trong bài core này.

Ứng viên được chấp nhận trong lab, nhưng bài nộp giữ ACTIVE ở v0 sau diễn tập. Bước tiếp theo là xem hai hồi quy `edge_none` và `edge_rounding`, bổ sung ca dev tương ứng trên thí nghiệm mới, rồi kiểm bằng dữ liệu độc lập và lượt live có budget trước khi cân nhắc triển khai thật. Nếu gate REJECT trong lần nghiên cứu tiếp theo: giữ v0, không nới PREREG hoặc viết lại ứng viên trên workspace đã đo; tạo vòng mới, chốt giả thuyết/ngưỡng trước khi có ứng viên và dùng tập đánh giá chưa dùng để chọn ứng viên.

Từ một bản clone sạch, dùng Python 3.12 và cài `requirements.lock` theo hash. Chạy `python run.py prereg verify`, `python run.py gate`, `python run.py submit-check` và `python evaluate.py`. Nếu chạy Windows native, preflight của bộ sinh dữ liệu có sai khác CRLF; dùng WSL để kiểm preflight mà không sửa tệp frozen. Điểm trong `score_public.json` là kiểm tra công khai phần D; chấm ẩn, lịch sử và R10 do giảng viên quyết định.
