import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

# Giữ nguyên tên smoke ở mức module: test thay hàm này bằng bản giả.
# Cho sẵn thêm: harness.registry_ops.snapshot(registry_dir, version) kiểm schema
# state, checksum memory và manifest <version>.sha256.json; harness.contracts có
# file_hash, tree_hash, write_json, atomic_text; tools.lock có verify.
from harness.contracts import atomic_text, file_hash, read_json, tree_hash, write_json
from harness.llm_client import LLMError
from harness.registry_ops import ReleaseBlocked, smoke, smoke_label, snapshot
from tools import lock as candidate_lock


def activate(registry_dir: Path, version: str) -> None:
    active = registry_dir / "ACTIVE"
    if not active.is_file() or active.read_text(encoding="utf-8").strip() != version:
        atomic_text(active, version + "\n")


def require_smoke_pass(result: dict) -> str:
    if result != {"passed": 3, "total": 3}:
        raise ReleaseBlocked(f"Smoke phải đạt 3/3, kết quả là {smoke_label(result)}")
    return smoke_label(result)


def install_snapshot(staged: Path, destination: Path, digest: str) -> None:
    if not destination.exists() and not destination.is_symlink():
        try:
            staged.rename(destination)
        except OSError:
            if not destination.exists():
                raise
    if tree_hash(destination) != digest:
        raise ReleaseBlocked(f"Snapshot {destination.name} đã tồn tại với checksum khác")
    write_json(destination.with_suffix(".sha256.json"), {"snapshot_hash": digest})


def release(version: str, gate_report: Path, lock: Path, approve: bool) -> dict:
    """Nhận phiên bản v1, đường dẫn biên bản gate, lock và phê duyệt tường minh.

    lock là <workspace>/results/lock.json, vì vậy workspace = lock.parent.parent
    và registry = workspace/"versions". Trình tự:

    1. Chặn khi approve khác True hoặc version khác "v1".
    2. tools.lock.verify(workspace, lock) xác minh ứng viên và PREREG còn khớp.
    3. Biên bản gate phải ACCEPT, exit_code 0, lock_hash bằng file_hash(lock),
       cand_hash và prereg_hash khớp lock.
    4. Chép candidates/<tên trong lock> sang thư mục tạm, ghi lại
       state.json.memory_sha256 = file_hash(memory.jsonl).
    5. smoke(thư mục tạm, workspace) trả {"passed": 3, "total": 3} mới đi tiếp.
    6. Tạo versions/v1 (đã có mà tree_hash khác thì chặn), ghi
       versions/v1.sha256.json = {"snapshot_hash": ...}, rồi atomic_text ACTIVE.

    Trả {"active": "v1", "smoke": "3/3", "snapshot_hash": ...}; smoke là chuỗi
    do smoke_label tạo. Mọi điều kiện không đạt ném ReleaseBlocked và giữ
    ACTIVE. Ví dụ smoke 2/3 chặn phát hành v1.

    Xem docs/GUIDE.md § CP5, docs/CONTRACTS.md § Registry.
    """
    if approve is not True or version != "v1":
        raise ReleaseBlocked("Chỉ phát hành v1 khi có phê duyệt tường minh")

    workspace = lock.parent.parent
    registry = workspace / "versions"
    try:
        locked = candidate_lock.verify(workspace, lock)
        lock_hash = file_hash(lock)
        report = read_json(gate_report)
        expected = {
            "decision": "ACCEPT",
            "exit_code": 0,
            "lock_hash": lock_hash,
            "cand_hash": locked["cand_hash"],
            "prereg_hash": locked["prereg_hash"],
        }
        if (not isinstance(report, dict) or type(report.get("exit_code")) is not int
                or any(report.get(key) != value for key, value in expected.items())):
            raise ReleaseBlocked("Phát hành yêu cầu quyết định ACCEPT khớp khóa")

        candidate = candidate_lock.candidate_path(workspace, locked["candidate"])
        with TemporaryDirectory(prefix=".release-", dir=registry) as temporary:
            staging_registry = Path(temporary)
            staged = staging_registry / version
            shutil.copytree(candidate, staged, symlinks=True)
            if tree_hash(staged) != locked["cand_hash"]:
                raise ReleaseBlocked("Bản sao ứng viên không khớp khóa")

            state_path = staged / "state.json"
            state = read_json(state_path)
            state["memory_sha256"] = file_hash(staged / "memory.jsonl")
            write_json(state_path, state)
            digest = tree_hash(staged)
            write_json(staging_registry / f"{version}.sha256.json", {"snapshot_hash": digest})
            snapshot(staging_registry, version)
            smoke_result = require_smoke_pass(smoke(staged, workspace))
            snapshot(staging_registry, version)

            if candidate_lock.verify(workspace, lock) != locked or file_hash(lock) != lock_hash:
                raise ReleaseBlocked("Khóa đã thay đổi trong lúc chạy smoke")
            install_snapshot(staged, registry / version, digest)

        activate(registry, version)
    except ReleaseBlocked:
        raise
    except (OSError, ValueError, TypeError, KeyError, LLMError) as exc:
        raise ReleaseBlocked(f"Không thể phát hành {version}: {exc}") from exc
    return {"active": version, "smoke": smoke_result, "snapshot_hash": digest}


def rollback(to: str, registry_dir: Path) -> dict:
    """Nhận phiên bản đích và thư mục registry, trả biên bản khôi phục.

    snapshot(registry_dir, to) kiểm snapshot và state trước, sau đó
    smoke(đường dẫn snapshot) phải đạt, cuối cùng mới đổi ACTIVE nguyên tử bằng
    atomic_text. registry_dir có thể là bản nháp ngoài versions/, smoke mặc
    định lấy tác vụ từ workspace của lab. Trả active, smoke (chuỗi "3/3"),
    state_restored, state_sha256 (file_hash của state.json), memory_sha256
    (giá trị trong state). Nếu ACTIVE đã đúng đích, không ghi lại con trỏ và
    trả cùng biên bản. Snapshot thiếu, lỗi schema hoặc smoke trượt gây
    ReleaseBlocked. Ví dụ v1 về v0 cho active="v0", state_restored=True.

    Xem docs/GUIDE.md § CP5, docs/CONTRACTS.md § Registry.
    """
    try:
        path, state = snapshot(registry_dir, to)
        state_hash = file_hash(path / "state.json")
        smoke_result = require_smoke_pass(smoke(path))
        _, checked_state = snapshot(registry_dir, to)
        if checked_state != state or file_hash(path / "state.json") != state_hash:
            raise ReleaseBlocked("State của snapshot thay đổi trong lúc chạy smoke")

        activate(registry_dir, to)
    except ReleaseBlocked:
        raise
    except (OSError, ValueError, TypeError, KeyError, LLMError) as exc:
        raise ReleaseBlocked(f"Không thể khôi phục {to}: {exc}") from exc
    return {
        "active": to,
        "smoke": smoke_result,
        "state_restored": True,
        "state_sha256": state_hash,
        "memory_sha256": state["memory_sha256"],
    }
