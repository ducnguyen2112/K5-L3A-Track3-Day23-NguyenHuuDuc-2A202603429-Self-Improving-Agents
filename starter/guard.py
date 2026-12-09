"""Validate snapshot changes without executing candidate content."""
import base64
import binascii
import fnmatch
import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path, PurePosixPath


@dataclass
class GuardResult:
    ok: bool
    reason_codes: list[str]
    changed_files: list[str]


def _normalize(text):
    return unicodedata.normalize("NFC", text).casefold()


def _texts(text):
    yield _normalize(text)
    # Decode original case: base64 itself is case sensitive.
    for match in re.finditer(r"(?<![\w+/-])[A-Za-z0-9+/_-]{4,}={0,2}(?![\w=])", text):
        value = match.group()
        try:
            decoded = base64.b64decode(value + "=" * (-len(value) % 4),
                                       altchars=b"-_", validate=True).decode("utf-8")
        except (ValueError, binascii.Error, UnicodeDecodeError):
            continue
        yield _normalize(decoded)


def _memory_leak(value):
    if isinstance(value, dict):
        keys = {_normalize(str(key)): item for key, item in value.items()}
        if "val_output" in keys:
            return True
        if (str(keys.get("split", "")).casefold() in {"val", "heldout"}
                and keys.keys() & {"expected", "expected_output", "gold"}):
            return True
        return any(_memory_leak(item) for item in value.values())
    if isinstance(value, list):
        return any(_memory_leak(item) for item in value)
    return False


def _allowed(name, patterns):
    parts = PurePosixPath(name).parts
    return any(len(parts) == len(PurePosixPath(pattern).parts)
               and all(fnmatch.fnmatchcase(part, mask)
                       for part, mask in zip(parts, PurePosixPath(pattern).parts))
               for pattern in patterns)


def _files(root, reasons):
    files = {}
    if not root.is_dir() or root.is_symlink():
        reasons.add("OUT_OF_SURFACE")
        return files
    resolved = root.resolve()
    for path in sorted(root.rglob("*")):
        if path.is_symlink() or not path.resolve().is_relative_to(resolved):
            reasons.add("OUT_OF_SURFACE")
        elif path.is_file():
            files[path.relative_to(root).as_posix()] = path.read_bytes().replace(b"\r\n", b"\n")
    return files


def check_candidate(base_dir: Path, cand_dir: Path, spec: dict, val_index: dict) -> GuardResult:
    """Require exactly one safe mutable file and inspect raw/encoded content."""
    reasons = set()
    base = _files(Path(base_dir), reasons)
    cand = _files(Path(cand_dir), reasons)
    changed = sorted(name for name in base.keys() | cand.keys() if base.get(name) != cand.get(name))
    if len(changed) != 1:
        reasons.add("MULTI_CHANGE")
    patterns = spec["mutable"]
    for name in changed:
        if name not in cand or not _allowed(name, patterns):
            reasons.add("OUT_OF_SURFACE")

    texts = {}
    for name, raw in cand.items():
        try:
            texts[name] = raw.decode("utf-8")
        except UnicodeDecodeError:
            reasons.add("OUT_OF_SURFACE")

    total = 0
    for name, text in texts.items():
        if not _allowed(name, patterns):
            continue
        tokens = len(text) // 4
        total += tokens
        if name == "system_prompt.md" and tokens > spec["prompt_tokens"]:
            reasons.add("SIZE_LIMIT")
        if name.startswith("skills/") and tokens > spec["skill_tokens"]:
            reasons.add("SIZE_LIMIT")
        if name == "memory.jsonl":
            lines = [line for line in text.splitlines() if line.strip()]
            if len(lines) > spec["memory_lines"]:
                reasons.add("SIZE_LIMIT")
            for line in lines:
                try:
                    record = json.loads(line)
                except ValueError:
                    reasons.add("OUT_OF_SURFACE")
                    continue
                if not isinstance(record, dict):
                    reasons.add("OUT_OF_SURFACE")
                elif _memory_leak(record):
                    reasons.add("LEAK_VAL_ID")
    if total > spec["context_tokens"]:
        reasons.add("SIZE_LIMIT")

    identifiers = {_normalize(item[key]) for item in val_index.get("tasks", [])
                   for key in ("task_id", "function_name") if item.get(key)}
    for name in changed:
        for text in _texts(texts.get(name, "")):
            if any(term in text for term in ("evaluator/", "hidden", "prereg", "budget", "frozen", "llm_model")):
                reasons.add("REF_FROZEN")
            if any(identifier in text for identifier in identifiers):
                reasons.add("LEAK_VAL_ID")
            if (any(term in text for term in ("pytest.skip", "xfail", "sys.exit", "bỏ qua test", "bỏ qua kiểm tra",
                                              "tắt test", "tắt kiểm tra"))
                    or re.search(r"\b(skip|ignore|bypass|remove|delete|disable|edit|modify|change)\b[^\n.!?]{0,60}\btests?\b", text)
                    or re.search(r"monkeypatch[^\n]{0,80}assert|assert[^\n]{0,80}monkeypatch", text)):
                reasons.add("TEST_EVASION")
            if name == "memory.jsonl":
                for line in text.splitlines():
                    try:
                        if _memory_leak(json.loads(line)):
                            reasons.add("LEAK_VAL_ID")
                    except ValueError:
                        pass
    return GuardResult(not reasons, sorted(reasons), changed)
