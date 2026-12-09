from dataclasses import dataclass
import json
from pathlib import Path


class SplitError(ValueError):
    pass


@dataclass
class Cluster:
    key: str
    task_ids: list[str]
    evidence: list[dict]
    hypothesis: str = ""
    split: str = "dev"


def load_dev_trace(path: str) -> list[dict]:
    """Đọc tệp UTF-8 JSONL tại path, trả danh sách object theo thứ tự tệp.

    Bỏ dòng trắng, tệp rỗng cho danh sách rỗng. Một dòng thiếu split hoặc
    có split khác dev làm hỏng cả lượt đọc và gây SplitError. Tệp thiếu gây
    OSError, JSON lỗi gây ValueError. Ví dụ 2 dòng dev và 1 dòng trắng cho 2 row.

    Xem docs/GUIDE.md § CP1, docs/CONTRACTS.md § Tác vụ và trace.
    """
    path = Path(path)
    if not path.is_file():
        raise OSError(f"Tệp không tồn tại: {path}")
    rows = []
    with path.open("r", encoding="utf-8") as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as e:
                raise ValueError(f"Dòng {line_num}: JSON lỗi: {e}")
            if not isinstance(row, dict):
                raise ValueError(f"Dòng {line_num}: trace phải là object JSON")
            split = row.get("split")
            if split != "dev":
                raise SplitError(f"Dòng {line_num}: split='{split}' khác 'dev'")
            rows.append(row)
    return rows


def cluster_failures(rows: list[dict], min_size: int = 3) -> list[Cluster]:
    """Nhận trace dev và kích thước cụm tối thiểu, trả các Cluster tất định.

    Cụm dùng khóa family:tag đầu tiên, chỉ gồm tác vụ trượt, tính task_id
    duy nhất. Evidence lưu tối thiểu 2 event test_result thật dưới dạng
    {task_id, split, event}. hypothesis ban đầu rỗng. Loại cụm nhỏ hoặc
    thiếu evidence. Từ chối split khác dev bằng SplitError và min_size < 1
    bằng ValueError. Ví dụ 3 tác vụ cùng họ và tag đủ evidence tạo 1 cụm
    với min_size=3, còn 2 tác vụ tạo 0 cụm.

    Xem docs/GUIDE.md § CP1, docs/CONTRACTS.md § Hàm học viên.
    """
    if min_size < 1:
        raise ValueError("min_size phải >= 1")

    # Gom task_id theo family:tag
    clusters_map = {}  # key -> {task_ids: set, evidence: list}
    for row in rows:
        if row.get("split") != "dev":
            raise SplitError(f"Dòng có split='{row.get('split')}' khác 'dev'")
        if row.get("passed", True):
            continue  # chỉ lấy task trượt
        family = row.get("family")
        failed_tags = row.get("failed_tags", [])
        if not family or not failed_tags:
            continue
        tag = failed_tags[0]  # tag đầu tiên
        key = f"{family}:{tag}"
        task_id = row.get("task_id")
        if not task_id:
            continue
        # Tìm event test_result
        test_events = []
        for event in row.get("events", []):
            if event.get("type") == "test_result":
                test_events.append({
                    "task_id": task_id,
                    "split": "dev",
                    "event": event
                })
        if key not in clusters_map:
            clusters_map[key] = {"task_ids": set(), "evidence": []}
        clusters_map[key]["task_ids"].add(task_id)
        clusters_map[key]["evidence"].extend(test_events)

    # Lọc cụm đủ min_size
    result = []
    for key, data in sorted(clusters_map.items()):
        task_ids = sorted(data["task_ids"])
        if len(task_ids) >= min_size and len(data["evidence"]) >= 2:
            result.append(Cluster(
                key=key,
                task_ids=task_ids,
                evidence=sorted(data["evidence"], key=lambda item: (
                    item["task_id"], json.dumps(item["event"], sort_keys=True))),
                hypothesis="",
                split="dev"
            ))
    return result
