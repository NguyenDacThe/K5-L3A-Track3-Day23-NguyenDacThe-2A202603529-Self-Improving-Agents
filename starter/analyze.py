from dataclasses import dataclass

from harness.contracts import read_jsonl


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
    rows = read_jsonl(path)
    require_dev_split(rows)
    return rows


def require_dev_split(rows: list[dict]) -> None:
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Mỗi dòng trace phải là một object JSON")
        if row.get("split") != "dev":
            raise SplitError("Chỉ chấp nhận trace có split dev")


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
        raise ValueError("min_size phải lớn hơn hoặc bằng 1")
    require_dev_split(rows)

    clusters = {}
    task_ids_by_key = {}
    for row in rows:
        tags = row.get("failed_tags")
        if row["passed"] or not tags:
            continue
        key = f"{row['family']}:{tags[0]}"
        task_id = row["task_id"]
        cluster = clusters.setdefault(key, Cluster(key, [], []))
        task_ids_by_key.setdefault(key, set()).add(task_id)
        for event in row.get("events", []):
            if event.get("type") == "test_result":
                evidence = {"task_id": task_id, "split": "dev", "event": event}
                if evidence not in cluster.evidence:
                    cluster.evidence.append(evidence)

    result = []
    for key, cluster in sorted(clusters.items()):
        task_ids = task_ids_by_key[key]
        if len(task_ids) >= min_size and len(cluster.evidence) >= 2:
            cluster.task_ids = sorted(task_ids)
            result.append(cluster)
    return result
