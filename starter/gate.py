# Cho sẵn: TraceRow.from_dict (harness/contracts.py) kiểm schema, kiểu và token
# của một dòng trace. paired_bootstrap_ci (harness/stats.py) cố định cách lấy mẫu.
from harness.contracts import TraceRow
from harness.stats import paired_bootstrap_ci
from math import comb


class EvidenceError(ValueError):
    pass


def check_integrity(base: list[dict], cand: list[dict], lock: dict) -> None:
    """Nhận hai trace val và khóa tương ứng, trả None khi bằng chứng hợp lệ.

    lock có tasks (map task_id sang sha256, protected, family), lock_hash,
    base_hash, cand_hash, evaluator_hash, budget_hash. Mọi vi phạm sau, và mọi
    dòng làm TraceRow.from_dict ném lỗi, đều gây EvidenceError:

    1. Mỗi nhánh có đúng tập task_id của lock, không thiếu, trùng hoặc thừa.
    2. split là "val", version là "v0" ở base và "v1" ở cand.
    3. config_hash bằng base_hash hoặc cand_hash theo nhánh; task_hash, family,
       protected khớp mục tác vụ; evaluator_hash, budget_hash, lock_hash khớp.
    4. usage.call_ids là list gồm 1 đến 3 phần tử khác nhau.
    5. Cả hai nhánh cùng một bộ (mode, model, seed, run_id).
    6. pair_order: sắp task_id, cặp thứ i (từ 0) dùng hai số 2i và 2i+1. i chẵn
       thì v0 nhận 2i, i lẻ thì v1 nhận 2i. Ví dụ task a: v0=0, v1=1; task b:
       v1=2, v0=3.

    Ví dụ 39 trong 40 task_id là lỗi, CLI ghi ERROR và thoát 2.

    Xem docs/GUIDE.md § CP4, docs/CONTRACTS.md § Bằng chứng gate.
    """
    try:
        tasks = lock["tasks"]
        if not isinstance(tasks, dict) or not tasks:
            raise EvidenceError("Lock không có tập tác vụ")
        expected = sorted(tasks)
        settings = set()
        for rows, version, config_key in ((base, "v0", "base_hash"), (cand, "v1", "cand_hash")):
            if not isinstance(rows, list) or len(rows) != len(tasks):
                raise EvidenceError("Số lượng tác vụ không khớp lock")
            indexed = {}
            for row in rows:
                trace = TraceRow.from_dict(row)
                if trace.task_id in indexed or trace.task_id not in tasks:
                    raise EvidenceError("Tác vụ trùng hoặc ngoài lock")
                indexed[trace.task_id] = trace
            if set(indexed) != set(tasks):
                raise EvidenceError("Thiếu tác vụ đã khóa")
            for i, task_id in enumerate(expected):
                trace, task = indexed[task_id], tasks[task_id]
                if trace.split != "val" or trace.version != version:
                    raise EvidenceError("Sai split hoặc phiên bản")
                if trace.config_hash != lock[config_key]:
                    raise EvidenceError("Hash cấu hình không khớp nhánh đã khóa")
                if (trace.task_hash != task["sha256"] or trace.family != task["family"]
                        or trace.protected != task["protected"]):
                    raise EvidenceError("Metadata tác vụ không khớp lock")
                for field in ("evaluator_hash", "budget_hash", "lock_hash"):
                    if getattr(trace, field) != lock[field]:
                        raise EvidenceError(f"{field} không khớp lock")
                calls = trace.usage.get("call_ids")
                if (not isinstance(calls, list) or not 1 <= len(calls) <= 3
                        or any(not isinstance(call, str) or not call for call in calls)
                        or len(set(calls)) != len(calls)):
                    raise EvidenceError("usage.call_ids thiếu hoặc trùng")
                if not isinstance(trace.run_id, str) or not trace.run_id:
                    raise EvidenceError("Thiếu run_id")
                settings.add((trace.mode, trace.model, trace.seed, trace.run_id))
                order = 2 * i + (i % 2 if version == "v0" else 1 - i % 2)
                if type(trace.pair_order) is not int or trace.pair_order != order:
                    raise EvidenceError("Không chạy xen kẽ đúng thứ tự cặp")
        if len(settings) != 1:
            raise EvidenceError("Hai nhánh khác mode, model, seed hoặc run_id")
    except EvidenceError:
        raise
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise EvidenceError(f"Bằng chứng không đúng hợp đồng: {exc}") from exc


def paired_table(base, cand, protected: set[str]) -> dict:
    """Nhận hai trace đã kiểm và tập ID protected, trả bảng kết quả ghép cặp.

    Khóa kết quả gồm n11, b, c, n00, c_protected và flips. Ghép theo task_id
    dù thứ tự list khác nhau. Không có cặp đổi kết quả thì flips rỗng.
    Ví dụ 2 cặp từ trượt thành đạt và 1 cặp protected từ đạt thành trượt
    cho b=2, c=1, c_protected=1. Bằng chứng lỗi thuộc check_integrity.

    Xem docs/STATS.md § Bảng ghép cặp.
    """
    before = {row["task_id"]: row for row in base}
    after = {row["task_id"]: row for row in cand}
    table = {"n11": 0, "b": 0, "c": 0, "n00": 0, "c_protected": 0, "flips": []}
    for task_id in sorted(before):
        old, new = before[task_id], after[task_id]
        if old["passed"] and new["passed"]:
            table["n11"] += 1
        elif not old["passed"] and not new["passed"]:
            table["n00"] += 1
        else:
            direction = "b" if new["passed"] else "c"
            table[direction] += 1
            is_protected = task_id in protected
            table["c_protected"] += int(direction == "c" and is_protected)
            table["flips"].append({"task_id": task_id, "family": old["family"],
                                   "direction": direction, "protected": is_protected})
    return table


def mcnemar_exact(b: int, c: int) -> float:
    """Nhận số nguyên không âm b, c và trả xác suất McNemar exact hai phía.

    Giá trị nằm trong [0, 1]. Không có cặp bất đồng thì p=1. Đầu vào ngoài
    miền gây ValueError. Ví dụ b=10, c=4 cho p xấp xỉ 0,1796.

    Xem docs/STATS.md § McNemar exact.
    """
    if type(b) is not int or type(c) is not int or min(b, c) < 0:
        raise ValueError("b, c phải là số nguyên không âm")
    n = b + c
    return min(1.0, 2 * sum(comb(n, k) for k in range(min(b, c) + 1)) / (2 ** n))


def decide(stats: dict, prereg: dict) -> tuple[str, list[str]]:
    """Nhận thống kê val hợp lệ và ngưỡng khóa, trả quyết định cùng lý do.

    ACCEPT khi thỏa mọi ngưỡng gate, danh sách lý do khi đó rỗng hoặc chứa
    ghi chú. REJECT trả đúng một chuỗi tiếng Việt cho mỗi ngưỡng bị vi phạm,
    chỉ áp alpha nếu require_significance bật. Giá trị bằng
    ngưỡng được chấp nhận. Ví dụ gain=3 với min_net_gain=4 cho REJECT,
    CLI thoát 1. EvidenceError và ERROR thuộc bước kiểm bằng chứng.

    Xem docs/BENCHMARK.md § Ngưỡng, docs/CONTRACTS.md § Bằng chứng gate.
    """
    reasons = []
    gain = stats["b"] - stats["c"]
    if gain < prereg["min_net_gain"]:
        reasons.append(f"Tăng ròng {gain} thấp hơn ngưỡng {prereg['min_net_gain']}")
    for field, threshold, label in (
            ("c", "max_broken", "Số bài bị làm hỏng"),
            ("c_protected", "max_protected_broken", "Hồi quy protected"),
            ("critical", "max_critical", "Lỗi nghiêm trọng"),
            ("token_increase_pct", "max_token_increase_pct", "Phần trăm tăng token")):
        if stats[field] > prereg[threshold]:
            reasons.append(f"{label} {stats[field]} vượt ngưỡng {prereg[threshold]}")
    if prereg["require_significance"] and stats["p_value"] > prereg["alpha"]:
        reasons.append(f"p = {stats['p_value']} vượt alpha = {prereg['alpha']}")
    return ("REJECT", reasons) if reasons else ("ACCEPT", [])
