"""Build a dev-only reflection request and materialize one snapshot change."""
import json
import shutil
from dataclasses import asdict
from pathlib import Path

from harness.contracts import atomic_text
from harness.proposals import Proposal, parse_proposal, write_candidate_record


def build_reflection_prompt(clusters: list[dict], config_dir: Path, max_cards: int = 3) -> list[dict]:
    if type(max_cards) is not int or max_cards < 0:
        raise ValueError("max_cards phải là số nguyên không âm")
    for cluster in clusters:
        if cluster.get("split") != "dev" or any(
                item.get("split") != "dev" for item in cluster.get("evidence", [])):
            raise ValueError("Proposer chỉ được nhận cụm và evidence dev")
    cards = []
    for cluster in clusters[:min(3, max_cards)]:
        events = [{key: item["event"][key]
                   for key in ("suite", "passed", "attempt", "failed_tags") if key in item["event"]}
                  for item in cluster.get("evidence", [])]
        cards.append({"key": cluster["key"], "count": len(set(cluster["task_ids"])), "events": events})
    config_dir = Path(config_dir)
    files = [config_dir / "system_prompt.md", *sorted((config_dir / "skills").glob("*.md")),
             config_dir / "memory.jsonl"]
    config = {}
    for path in files:
        if path.is_symlink() or not path.resolve().is_relative_to(config_dir.resolve()):
            raise ValueError("Cấu hình trỏ ra ngoài snapshot")
        config[path.relative_to(config_dir).as_posix()] = path.read_text(encoding="utf-8")
    return [{"role": "user", "content": json.dumps(
        {"split": "dev", "cards": cards, "config": config}, ensure_ascii=False, sort_keys=True)}]


def make_candidate(proposal: Proposal, base_dir: Path, out_dir: Path) -> Path:
    # Also validate callers which construct Proposal directly rather than parse JSON.
    proposal = parse_proposal(json.dumps(asdict(proposal), ensure_ascii=False))
    base_dir, out_dir = Path(base_dir), Path(out_dir)
    if out_dir.exists() or out_dir.is_symlink():
        raise ValueError("Không ghi đè thư mục ứng viên")
    if out_dir.resolve().is_relative_to(base_dir.resolve()):
        raise ValueError("Ứng viên phải nằm ngoài snapshot gốc")
    source = base_dir / proposal.target_file
    if source.is_symlink() or not source.resolve().is_relative_to(base_dir.resolve()):
        raise ValueError("Target trỏ ra ngoài snapshot")
    if proposal.change_type == "add_skill":
        if source.exists():
            raise ValueError("Skill đã tồn tại")
        before, after = "", proposal.content
    else:
        before = source.read_text(encoding="utf-8")
        if proposal.change_type == "edit_prompt":
            after = proposal.content
        else:
            separator = "\n" if before and not before.endswith("\n") else ""
            after = before + separator + proposal.content.rstrip("\r\n") + "\n"
    if before == after:
        raise ValueError("Thay đổi rỗng")
    shutil.copytree(base_dir, out_dir)
    atomic_text(out_dir / proposal.target_file, after)
    write_candidate_record(out_dir, proposal, before, after)
    return out_dir
