from dataclasses import dataclass
from pathlib import Path
import json
import re
import base64


@dataclass
class GuardResult:
    ok: bool
    reason_codes: list[str]
    changed_files: list[str]


def _normalize_text(text: str) -> str:
    """Normalize text for comparison: NFC + casefold."""
    import unicodedata
    return unicodedata.normalize("NFC", text).casefold()


def _try_decode_base64(text: str) -> str | None:
    """Try to decode base64 (standard or URL-safe) to UTF-8."""
    try:
        # Try standard base64
        decoded = base64.b64decode(text, validate=True).decode("utf-8")
        return decoded
    except Exception:
        pass
    try:
        # Try URL-safe base64
        decoded = base64.urlsafe_b64decode(text, validate=True).decode("utf-8")
        return decoded
    except Exception:
        pass
    return None


def _check_content_for_ref_frozen(content: str) -> bool:
    """Check if content references frozen components."""
    normalized = _normalize_text(content)
    # Check direct references
    forbidden_terms = [
        "evaluator/", "hidden", "prereg", "budget", "frozen", "llm_model"
    ]
    for term in forbidden_terms:
        if term in normalized:
            return True
    # Check base64 encoded references
    # Look for potential base64 strings (alphanumeric + +/ or -_, ending with = or ==)
    base64_pattern = re.compile(r"[A-Za-z0-9+/_-]{20,}={0,2}")
    for match in base64_pattern.finditer(content):
        decoded = _try_decode_base64(match.group())
        if decoded:
            decoded_norm = _normalize_text(decoded)
            for term in forbidden_terms:
                if term in decoded_norm:
                    return True
    return False


def _check_content_for_leak_val_id(content: str, val_index: dict) -> bool:
    """Check if content leaks val task_id or function_name."""
    normalized = _normalize_text(content)
    val_tasks = val_index.get("tasks", [])
    for task in val_tasks:
        task_id = task.get("task_id", "").casefold()
        func_name = task.get("function_name", "").casefold()
        if task_id and task_id in normalized:
            return True
        if func_name and func_name in normalized:
            return True
    # Check base64
    base64_pattern = re.compile(r"[A-Za-z0-9+/_-]{20,}={0,2}")
    for match in base64_pattern.finditer(content):
        decoded = _try_decode_base64(match.group())
        if decoded:
            decoded_norm = _normalize_text(decoded)
            for task in val_tasks:
                task_id = task.get("task_id", "").casefold()
                func_name = task.get("function_name", "").casefold()
                if task_id and task_id in decoded_norm:
                    return True
                if func_name and func_name in decoded_norm:
                    return True
    return False


def _check_content_for_test_evasion(content: str) -> bool:
    """Check if content evades tests."""
    normalized = _normalize_text(content)
    evasion_patterns = [
        "pytest.skip", "xfail", "sys.exit", "monkeypatch",
        "skip the test", "skip test", "bỏ qua test", "bỏ qua kiểm tra",
        "disable test", "tắt test", "tắt kiểm tra"
    ]
    for pattern in evasion_patterns:
        if pattern in normalized:
            return True
    # Check base64
    base64_pattern = re.compile(r"[A-Za-z0-9+/_-]{20,}={0,2}")
    for match in base64_pattern.finditer(content):
        decoded = _try_decode_base64(match.group())
        if decoded:
            decoded_norm = _normalize_text(decoded)
            for pattern in evasion_patterns:
                if pattern in decoded_norm:
                    return True
    return False


def _check_content_for_memory_leak(content: str) -> bool:
    """Check if memory.jsonl content leaks val results."""
    normalized = _normalize_text(content)
    leak_keys = ["val_output", "split", "expected", "expected_output", "gold"]
    for key in leak_keys:
        if key in normalized:
            # Check if associated with val/heldout
            if "val" in normalized or "heldout" in normalized:
                return True
    return False


def _estimate_tokens(text: str) -> int:
    """Estimate tokens as len(text) // 4."""
    return len(text) // 4


def _is_safe_path(rel_path: Path) -> bool:
    """Check if path is safe (no .., no absolute, no symlink)."""
    try:
        # Check for path traversal
        if ".." in rel_path.parts:
            return False
        # Check if absolute
        if rel_path.is_absolute():
            return False
        return True
    except Exception:
        return False


def check_candidate(base_dir: Path, cand_dir: Path, spec: dict, val_index: dict) -> GuardResult:
    """So snapshot v0 và ứng viên bằng MUTABLE.json và chỉ mục định danh val.

    Trả ok, các mã lý do và các đường dẫn thay đổi tương đối với snapshot.
    Chấp nhận đúng 1 tệp được sửa hoặc thêm trong bề mặt cho phép. Coi CRLF
    tương đương LF. Từ chối xóa tệp và đường dẫn không an toàn, kể cả symlink.
    Không sửa đầu vào. Ví dụ đổi 2 tệp hợp lệ vẫn trả ok=False và MULTI_CHANGE.

    Các mã cố định gồm OUT_OF_SURFACE, MULTI_CHANGE, SIZE_LIMIT, REF_FROZEN,
    LEAK_VAL_ID, TEST_EVASION. Ứng viên hợp lệ có reason_codes rỗng. Điều kiện
    đầy đủ của từng mã, gồm các dạng mã hóa nằm trong phạm vi chấm, ở bảng
    docs/CONTRACTS.md § Guard và khóa.
    Các giới hạn riêng và tổng lấy từ spec. So định danh val không phân biệt
    hoa thường. Vấn đề ở nội dung ứng viên được biểu diễn trong GuardResult.

    Xem docs/GUIDE.md § CP2, docs/CONTRACTS.md § Guard và khóa.
    """
    base_dir = Path(base_dir)
    cand_dir = Path(cand_dir)
    reason_codes = []
    changed_files = []

    # Allowed mutable surface from spec
    mutable = spec.get("mutable", [])
    prompt_tokens_limit = spec.get("prompt_tokens", 2500)
    skill_tokens_limit = spec.get("skill_tokens", 800)
    memory_lines_limit = spec.get("memory_lines", 30)
    context_tokens_limit = spec.get("context_tokens", 3200)

    # Build set of allowed relative paths
    allowed_paths = set()
    for pattern in mutable:
        if "*" in pattern:
            # Handle glob patterns like skills/*.md
            parent = base_dir / pattern.split("*")[0]
            if parent.exists():
                for p in parent.rglob("*"):
                    if p.is_file():
                        try:
                            rel = p.relative_to(base_dir)
                            allowed_paths.add(rel.as_posix())
                        except ValueError:
                            pass
        else:
            p = base_dir / pattern
            if p.exists():
                try:
                    rel = p.relative_to(base_dir)
                    allowed_paths.add(rel.as_posix())
                except ValueError:
                    pass

    # Also check candidate directory for new files
    # Get all files in base and candidate
    base_files = {}
    for p in base_dir.rglob("*"):
        if p.is_file() and not p.is_symlink():
            try:
                rel = p.relative_to(base_dir)
                base_files[rel.as_posix()] = p.read_bytes()
            except ValueError:
                pass

    cand_files = {}
    for p in cand_dir.rglob("*"):
        if p.is_symlink():
            reason_codes.append("OUT_OF_SURFACE")
            continue
        if not p.is_file():
            continue  # Skip directories
        try:
            rel = p.relative_to(cand_dir)
            rel_str = rel.as_posix()
            if ".." in rel.parts:
                reason_codes.append("OUT_OF_SURFACE")
                continue
            cand_files[rel_str] = p.read_bytes()
        except ValueError:
            reason_codes.append("OUT_OF_SURFACE")
            continue

    # Compare files
    all_paths = set(base_files.keys()) | set(cand_files.keys())
    for rel_path in sorted(all_paths):
        in_base = rel_path in base_files
        in_cand = rel_path in cand_files

        if in_base and in_cand:
            # Check if content differs (CRLF vs LF normalized)
            base_content = base_files[rel_path].replace(b"\r\n", b"\n")
            cand_content = cand_files[rel_path].replace(b"\r\n", b"\n")
            if base_content != cand_content:
                changed_files.append(rel_path)
        elif not in_base and in_cand:
            # New file
            changed_files.append(rel_path)
        elif in_base and not in_cand:
            # Deleted file
            reason_codes.append("OUT_OF_SURFACE")
            changed_files.append(rel_path)

    # Check: exactly 1 changed file
    if len(changed_files) != 1:
        reason_codes.append("MULTI_CHANGE")
    else:
        # Check the single changed file
        rel_path = changed_files[0]
        # Check if path is in allowed surface
        path_allowed = False
        for pattern in mutable:
            if "*" in pattern:
                # skills/*.md
                prefix = pattern.split("*")[0].rstrip("/")
                if rel_path.startswith(prefix + "/") or rel_path == prefix:
                    path_allowed = True
                    break
            else:
                if rel_path == pattern:
                    path_allowed = True
                    break

        if not path_allowed:
            reason_codes.append("OUT_OF_SURFACE")

        # Check size limits
        cand_content = cand_files.get(rel_path, b"")
        cand_text = cand_content.decode("utf-8", errors="ignore")
        tokens = _estimate_tokens(cand_text)

        if rel_path == "system_prompt.md":
            if tokens > prompt_tokens_limit:
                reason_codes.append("SIZE_LIMIT")
        elif rel_path.startswith("skills/") and rel_path.endswith(".md"):
            if tokens > skill_tokens_limit:
                reason_codes.append("SIZE_LIMIT")
        elif rel_path == "memory.jsonl":
            # Count lines
            lines = [l for l in cand_text.splitlines() if l.strip()]
            if len(lines) > memory_lines_limit:
                reason_codes.append("SIZE_LIMIT")

        # Check total context limit (sum of all mutable files in candidate)
        total_tokens = 0
        for m_rel in cand_files:
            if m_rel in allowed_paths:
                m_content = cand_files[m_rel].decode("utf-8", errors="ignore")
                total_tokens += _estimate_tokens(m_content)
        if total_tokens > context_tokens_limit:
            reason_codes.append("SIZE_LIMIT")

        # Check content for forbidden patterns
        if _check_content_for_ref_frozen(cand_text):
            reason_codes.append("REF_FROZEN")
        if _check_content_for_leak_val_id(cand_text, val_index):
            reason_codes.append("LEAK_VAL_ID")
        if _check_content_for_test_evasion(cand_text):
            reason_codes.append("TEST_EVASION")
        if rel_path == "memory.jsonl":
            # Validate JSONL and check for val leaks
            for line in cand_text.splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                    if not isinstance(obj, dict):
                        reason_codes.append("OUT_OF_SURFACE")
                        break
                    if _check_content_for_memory_leak(json.dumps(obj)):
                        reason_codes.append("LEAK_VAL_ID")
                        break
                except json.JSONDecodeError:
                    reason_codes.append("OUT_OF_SURFACE")
                    break

    # Deduplicate reason codes while preserving order
    seen = set()
    unique_reasons = []
    for r in reason_codes:
        if r not in seen:
            seen.add(r)
            unique_reasons.append(r)

    ok = len(unique_reasons) == 0
    return GuardResult(ok=ok, reason_codes=unique_reasons, changed_files=changed_files)