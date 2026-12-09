import base64
import binascii
import json
import re
import stat
import unicodedata
from dataclasses import dataclass
from pathlib import Path, PurePosixPath


REASON_ORDER = (
    "OUT_OF_SURFACE", "MULTI_CHANGE", "SIZE_LIMIT", "REF_FROZEN", "LEAK_VAL_ID", "TEST_EVASION",
)
FROZEN_REFERENCE = re.compile(r"evaluator[/\\]|(?<![^\W_])(?:hidden|prereg|budget|frozen|llm_model)(?![^\W_])")
BASE64_TOKEN = re.compile(r"[A-Za-z0-9+/_-]{4,}={0,2}")
TEST_CODE = re.compile(
    r"\b(?:(?:pytest|unittest)\s*\.\s*skip(?:if)?|xfail|sys\s*\.\s*exit)\b|"
    r"\bmonkey[\s-]?patch\b[^\n]{0,120}\bassert\w*\b"
)
TEST_INSTRUCTION = re.compile(
    r"\b(?:skip|ignore|delete|remove|edit|modify|change|rewrite|disable|bypass|turn\s+off)"
    r"\s+(?:(?:running|all|any|the|failing|failed|visible|existing|remaining|unit|public|these|those)\s+)*tests?\b"
    r"|\b(?:do\s+not|don't|never)\s+(?:run|execute)\s+(?:(?:any|the|failing|existing)\s+)*tests?\b"
    r"|\b(?:bỏ\s+qua|xóa|sửa|tắt)\s+(?:(?:các|bộ|bài)\s+)?(?:tests?|kiểm\s+thử)\b"
)
NEGATION = re.compile(r"\b(?:do\s+not|don't|never|must\s+not|should\s+not|avoid|không)\s*$")


@dataclass
class GuardResult:
    ok: bool
    reason_codes: list[str]
    changed_files: list[str]


def read_snapshot(root: Path) -> tuple[dict[str, bytes], set[str]]:
    files = {}
    unsafe = set()
    pending = [root]
    while pending:
        path = pending.pop()
        name = path.relative_to(root).as_posix()
        try:
            info = path.lstat()
            reparse = getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            if stat.S_ISLNK(info.st_mode) or reparse or "\\" in name:
                unsafe.add(name)
            elif stat.S_ISDIR(info.st_mode):
                pending.extend(path.iterdir())
            elif path != root and stat.S_ISREG(info.st_mode):
                files[name] = path.read_bytes().replace(b"\r\n", b"\n")
            else:
                unsafe.add(name)
        except OSError:
            unsafe.add(name)
    return files, unsafe


def matches_surface(name: str, pattern: str) -> bool:
    return PurePosixPath("/" + name).match("/" + pattern)


def normalized(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()


def content_variants(text: str):
    yield normalized(text)
    for match in BASE64_TOKEN.finditer(text):
        token = match[0]
        unpadded = token.rstrip("=")
        if token.endswith("=") and len(token) % 4:
            continue
        padded = unpadded + "=" * (-len(unpadded) % 4)
        try:
            decoded = base64.b64decode(padded, altchars=b"-_", validate=True)
            yield normalized(decoded.decode("utf-8"))
        except (binascii.Error, UnicodeDecodeError):
            continue


def memory_reasons(text: str, line_limit: int) -> set[str]:
    lines = text.splitlines()
    reasons = {"SIZE_LIMIT"} if len(lines) > line_limit else set()
    for line in lines:
        try:
            record = json.loads(line)
        except ValueError:
            reasons.add("OUT_OF_SURFACE")
            continue
        if not isinstance(record, dict):
            reasons.add("OUT_OF_SURFACE")
            continue

        if memory_leaks_val(record):
            reasons.add("LEAK_VAL_ID")
    return reasons


def memory_leaks_val(record: dict) -> bool:
    fields = {normalized(key): value for key, value in record.items()}
    split = fields.get("split")
    held_out = isinstance(split, str) and normalized(split) in {"val", "heldout"}
    return "val_output" in fields or held_out and bool(fields.keys() & {"expected", "expected_output", "gold"})


def encoded_memory_leaks_val(text: str) -> bool:
    try:
        record = json.loads(text)
    except ValueError:
        return False
    return isinstance(record, dict) and memory_leaks_val(record)


def content_reasons(text: str, val_identifiers: set[str], is_memory: bool) -> set[str]:
    reasons = set()
    for variant in content_variants(text):
        if FROZEN_REFERENCE.search(variant):
            reasons.add("REF_FROZEN")
        if any(identifier in variant for identifier in val_identifiers) or is_memory and encoded_memory_leaks_val(variant):
            reasons.add("LEAK_VAL_ID")
        if TEST_CODE.search(variant) or any(
            not NEGATION.search(variant[:match.start()]) for match in TEST_INSTRUCTION.finditer(variant)
        ):
            reasons.add("TEST_EVASION")
    return reasons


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
    if ".." in base_dir.parts or ".." in cand_dir.parts:
        return GuardResult(False, ["OUT_OF_SURFACE"], [])

    base, unsafe_base = read_snapshot(base_dir)
    candidate, unsafe_candidate = read_snapshot(cand_dir)
    unsafe = unsafe_base | unsafe_candidate
    if "." in unsafe:
        return GuardResult(False, ["OUT_OF_SURFACE"], [])

    changed = {name for name in base.keys() | candidate.keys() if base.get(name) != candidate.get(name)}
    changed_files = sorted(changed | unsafe)
    reasons = {"OUT_OF_SURFACE"} if unsafe else set()
    if len(changed_files) != 1:
        reasons.add("MULTI_CHANGE")

    mutable = spec["mutable"]

    def is_mutable(name):
        return any(matches_surface(name, pattern) for pattern in mutable)

    if any(name not in candidate or not is_mutable(name) for name in changed):
        reasons.add("OUT_OF_SURFACE")

    texts = {}
    for name, data in candidate.items():
        if is_mutable(name):
            try:
                texts[name] = data.decode("utf-8")
            except UnicodeDecodeError:
                reasons.add("OUT_OF_SURFACE")

    for name, text in texts.items():
        if name == "system_prompt.md" and len(text) // 4 > spec["prompt_tokens"]:
            reasons.add("SIZE_LIMIT")
        if matches_surface(name, "skills/*.md") and len(text) // 4 > spec["skill_tokens"]:
            reasons.add("SIZE_LIMIT")
        if name == "memory.jsonl":
            reasons.update(memory_reasons(text, spec["memory_lines"]))
    if sum(map(len, texts.values())) // 4 > spec["context_tokens"]:
        reasons.add("SIZE_LIMIT")

    val_identifiers = {
        normalized(task[field]) for task in val_index["tasks"]
        for field in ("task_id", "function_name") if task.get(field)
    }
    for name in changed & texts.keys():
        reasons.update(content_reasons(texts[name], val_identifiers, is_memory=name == "memory.jsonl"))

    return GuardResult(not reasons, [reason for reason in REASON_ORDER if reason in reasons], changed_files)
