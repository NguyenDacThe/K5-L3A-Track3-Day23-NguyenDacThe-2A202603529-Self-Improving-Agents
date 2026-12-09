import shutil
from dataclasses import asdict
from pathlib import Path

# Cho sẵn trong harness/proposals.py: schema Proposal, bộ đọc JSON nghiêm ngặt và
# hàm ghi diff cùng metadata. Nên đọc trước khi viết hai hàm bên dưới.
from harness.contracts import atomic_text, canonical, tree_hash
from harness.proposals import Proposal, parse_proposal, write_candidate_record


def summarize_event(event: dict) -> dict:
    summary = {}
    for field, kind in (("suite", str), ("passed", bool), ("attempt", int)):
        if type(event.get(field)) is kind:
            summary[field] = event[field]
    tags = event.get("failed_tags")
    if isinstance(tags, list):
        summary["failed_tags"] = [tag for tag in tags if isinstance(tag, str)]
    return summary


def snapshot_config(config_dir: Path) -> dict[str, str]:
    skills = config_dir / "skills"
    if config_dir.is_symlink() or skills.is_symlink():
        raise ValueError("Cấu hình proposer chứa liên kết")
    paths = [config_dir / "system_prompt.md", *sorted(skills.glob("*.md")), config_dir / "memory.jsonl"]
    config = {}
    for path in paths:
        if path.is_symlink() or not path.resolve().is_relative_to(config_dir.resolve()):
            raise ValueError("Cấu hình proposer chứa liên kết hoặc đường dẫn ngoài snapshot")
        if path.is_file():
            config[path.relative_to(config_dir).as_posix()] = path.read_text(encoding="utf-8")
    return config


def build_reflection_prompt(clusters: list[dict], config_dir: Path, max_cards: int = 3) -> list[dict]:
    """Nhận các cụm dev và snapshot v0, trả messages chứa role và content.

    Message cuối có content là chuỗi JSON với 3 khóa split ("dev"), cards và
    config. Card lấy từ các cụm đầu danh sách theo đúng thứ tự nhận vào, tối
    đa min(3, max_cards) và không âm. Mỗi card có key, count (len task_ids) và
    events tóm tắt từ dev (chỉ giữ suite, passed, attempt, failed_tags).
    config ánh xạ đường dẫn tương đối (system_prompt.md, skills/*.md,
    memory.jsonl) sang nội dung của snapshot. Không gửi nội dung test hoặc
    metadata riêng của evaluator. Từ chối cụm ngoài dev
    bằng ValueError. Ví dụ 5 cụm dev với max_cards=9 cho tối đa 3 card.

    Xem docs/GUIDE.md § CP3, docs/CONTRACTS.md § Proposer.
    """
    for cluster in clusters:
        if cluster.get("split") != "dev" or any(
            item.get("split", "dev") != "dev" for item in cluster.get("evidence", [])
        ):
            raise ValueError("Proposer chỉ nhận cụm và bằng chứng dev")

    cards = []
    for cluster in clusters[:max(0, min(3, max_cards))]:
        events = [summarize_event(item["event"]) for item in cluster.get("evidence", [])]
        cards.append({"key": cluster["key"], "count": len(cluster["task_ids"]), "events": events})

    fields = ", ".join(Proposal.__dataclass_fields__)
    instructions = (
        "Use the dev failure summaries and configuration to propose one reusable change. "
        "Choose edit_prompt for a complete replacement of system_prompt.md, "
        "add_skill for a new skills/*.md file, or add_memory to append one to five JSONL objects to memory.jsonl. "
        "Return a single JSON object with these fields: "
        f"{fields}. Estimate the change in pass rate in percentage points and the change in tokens in percent."
    )
    return [
        {"role": "system", "content": instructions},
        {"role": "user", "content": canonical({"split": "dev", "cards": cards, "config": snapshot_config(config_dir)})},
    ]


def make_candidate(proposal: Proposal, base_dir: Path, out_dir: Path) -> Path:
    """Áp Proposal lên bản sao snapshot base_dir và trả đường dẫn out_dir.

    Tạo đúng 1 thay đổi cấu hình, rồi gọi write_candidate_record(out_dir,
    proposal, before, after) với nội dung trước và sau của target_file để ghi
    diff cạnh out_dir và results/candidate.json. edit_prompt và add_skill thay
    hoặc tạo cả tệp, add_memory nối vào cuối memory.jsonl. Không sửa
    state.json: checksum memory do bước release tính lại, sửa ở đây sẽ thành
    tệp đổi thứ hai và bị guard từ chối. Giữ nguyên các tệp khác. Từ chối ghi đè thư mục
    ứng viên, skill trùng và thay đổi rỗng bằng ValueError. Lỗi đọc hoặc ghi
    có thể gây OSError. Ví dụ nối 3 dòng memory chỉ đổi 1 tệp và sinh 1 diff.

    Xem docs/GUIDE.md § CP3, docs/CONTRACTS.md § Proposer.
    """
    proposal = parse_proposal(canonical(asdict(proposal)))
    target = base_dir / proposal.target_file
    if out_dir.exists() or out_dir.is_symlink():
        raise ValueError("Thư mục ứng viên đã tồn tại")
    destination = out_dir.resolve()
    if destination.is_relative_to(base_dir.resolve()):
        raise ValueError("Thư mục ứng viên phải nằm ngoài snapshot cơ sở")
    tree_hash(base_dir)

    if proposal.change_type == "add_skill" and target.exists():
        raise ValueError("Tệp skill đã tồn tại")
    before = target.read_text(encoding="utf-8") if target.exists() else ""
    after = proposal.content.replace("\r\n", "\n")
    if proposal.change_type == "add_memory":
        separator = "\n" if before and not before.endswith("\n") else ""
        after = before + separator + after.strip() + "\n"
    if before == after:
        raise ValueError("Đề xuất không làm thay đổi cấu hình")

    diff = out_dir.with_suffix(".diff")
    old_diff = diff.read_bytes().decode("utf-8") if diff.exists() else None
    try:
        out_dir.mkdir(parents=True)
    except FileExistsError as exc:
        raise ValueError("Thư mục ứng viên đã tồn tại") from exc
    try:
        shutil.copytree(base_dir, out_dir, symlinks=True, dirs_exist_ok=True)
        atomic_text(out_dir / proposal.target_file, after)
        write_candidate_record(out_dir, proposal, before, after)
    except (OSError, ValueError):
        shutil.rmtree(destination)
        if old_diff is None:
            diff.unlink(missing_ok=True)
        else:
            atomic_text(diff, old_diff)
        raise
    return out_dir
