from math import comb

# Cho sẵn: TraceRow.from_dict (harness/contracts.py) kiểm schema, kiểu và token
# của một dòng trace. paired_bootstrap_ci (harness/stats.py) cố định cách lấy mẫu.
from harness.contracts import TraceRow, is_hash
from harness.stats import paired_bootstrap_ci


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
        hashes = {field: lock[field] for field in (
            "base_hash", "cand_hash", "evaluator_hash", "budget_hash", "lock_hash",
        )}
    except (KeyError, TypeError) as exc:
        raise EvidenceError("Khóa thiếu thông tin xác minh trace val") from exc
    if not isinstance(tasks, dict) or not tasks or not all(is_hash(value) for value in hashes.values()):
        raise EvidenceError("Tập tác vụ hoặc hash trong khóa không hợp lệ")
    if any(not isinstance(task_id, str) or not task_id for task_id in tasks):
        raise EvidenceError("Khóa chứa task_id không hợp lệ")

    positions = {task_id: index for index, task_id in enumerate(sorted(tasks))}
    run_context = None
    for version, rows, config_key in (("v0", base, "base_hash"), ("v1", cand, "cand_hash")):
        if not isinstance(rows, list) or len(rows) != len(tasks):
            raise EvidenceError(f"{version} không có đúng {len(tasks)} dòng trace val")
        seen = set()
        for row_number, row in enumerate(rows, start=1):
            try:
                trace = TraceRow.from_dict(row)
            except (ValueError, TypeError, KeyError) as exc:
                raise EvidenceError(f"{version} dòng {row_number} sai schema trace: {exc}") from exc
            task_id = trace.task_id
            if not isinstance(task_id, str) or task_id not in tasks:
                raise EvidenceError(f"{version} dòng {row_number} có tác vụ ngoài khóa")
            if task_id in seen:
                raise EvidenceError(f"{version} có tác vụ trùng: {task_id}")
            seen.add(task_id)

            try:
                task = tasks[task_id]
                expected = {
                    "split": "val",
                    "version": version,
                    "config_hash": hashes[config_key],
                    "task_hash": task["sha256"],
                    "family": task["family"],
                    "protected": task["protected"],
                    "evaluator_hash": hashes["evaluator_hash"],
                    "budget_hash": hashes["budget_hash"],
                    "lock_hash": hashes["lock_hash"],
                }
            except (KeyError, TypeError) as exc:
                raise EvidenceError(f"Khóa thiếu metadata của tác vụ {task_id}") from exc
            for field, value in expected.items():
                if getattr(trace, field) != value:
                    raise EvidenceError(f"{version} tác vụ {task_id} có {field} sai")

            call_ids = trace.usage.get("call_ids")
            if (not isinstance(call_ids, list) or not 1 <= len(call_ids) <= 3
                    or any(not isinstance(call_id, str) or not call_id for call_id in call_ids)
                    or len(set(call_ids)) != len(call_ids)):
                raise EvidenceError(f"{version} tác vụ {task_id} có usage.call_ids sai")

            if not all(isinstance(value, str) and value for value in (trace.model, trace.run_id)):
                raise EvidenceError(f"{version} tác vụ {task_id} có model hoặc run_id không hợp lệ")
            context = (trace.mode, trace.model, trace.seed, trace.run_id)
            if run_context is None:
                run_context = context
            if context != run_context:
                raise EvidenceError(f"{version} tác vụ {task_id} khác mode, model, seed hoặc run_id của lượt đo")

            index = positions[task_id]
            offset = index % 2 if version == "v0" else (index + 1) % 2
            if type(trace.pair_order) is not int or trace.pair_order != 2 * index + offset:
                raise EvidenceError(f"{version} tác vụ {task_id} sai pair_order")


def paired_table(base, cand, protected: set[str]) -> dict:
    """Nhận hai trace đã kiểm và tập ID protected, trả bảng kết quả ghép cặp.

    Khóa kết quả gồm n11, b, c, n00, c_protected và flips. Ghép theo task_id
    dù thứ tự list khác nhau. Không có cặp đổi kết quả thì flips rỗng.
    Ví dụ 2 cặp từ trượt thành đạt và 1 cặp protected từ đạt thành trượt
    cho b=2, c=1, c_protected=1. Bằng chứng lỗi thuộc check_integrity.

    Xem docs/STATS.md § Bảng ghép cặp.
    """
    cells = {(True, True): "n11", (False, True): "b", (True, False): "c", (False, False): "n00"}
    table = {name: 0 for name in cells.values()}
    table["c_protected"] = 0
    table["flips"] = []
    candidate_passed = {row["task_id"]: row["passed"] for row in cand}
    for row in sorted(base, key=lambda item: item["task_id"]):
        task_id = row["task_id"]
        cell = cells[row["passed"], candidate_passed[task_id]]
        table[cell] += 1
        if cell in {"b", "c"}:
            is_protected = task_id in protected
            table["flips"].append({
                "task_id": task_id, "family": row["family"], "direction": cell, "protected": is_protected,
            })
            table["c_protected"] += int(cell == "c" and is_protected)
    return table


def mcnemar_exact(b: int, c: int) -> float:
    """Nhận số nguyên không âm b, c và trả xác suất McNemar exact hai phía.

    Giá trị nằm trong [0, 1]. Không có cặp bất đồng thì p=1. Đầu vào ngoài
    miền gây ValueError. Ví dụ b=10, c=4 cho p xấp xỉ 0,1796.

    Xem docs/STATS.md § McNemar exact.
    """
    if any(type(value) is not int or value < 0 for value in (b, c)):
        raise ValueError("McNemar cần hai số nguyên không âm")
    discordant = b + c
    denominator = 2 ** discordant
    two_tails = 2 * sum(comb(discordant, i) for i in range(min(b, c) + 1))
    return min(two_tails, denominator) / denominator


def decide(stats: dict, prereg: dict) -> tuple[str, list[str]]:
    """Nhận thống kê val hợp lệ và ngưỡng khóa, trả quyết định cùng lý do.

    ACCEPT khi thỏa mọi ngưỡng gate, danh sách lý do khi đó rỗng hoặc chứa
    ghi chú. REJECT trả đúng một chuỗi tiếng Việt cho mỗi ngưỡng bị vi phạm,
    chỉ áp alpha nếu require_significance bật. Giá trị bằng
    ngưỡng được chấp nhận. Ví dụ gain=3 với min_net_gain=4 cho REJECT,
    CLI thoát 1. EvidenceError và ERROR thuộc bước kiểm bằng chứng.

    Xem docs/BENCHMARK.md § Ngưỡng, docs/CONTRACTS.md § Bằng chứng gate.
    """
    net_gain = stats["b"] - stats["c"]
    reasons = []
    if net_gain < prereg["min_net_gain"]:
        reasons.append(f"Tăng ròng b − c = {net_gain} dưới ngưỡng {prereg['min_net_gain']}.")
    if stats["c"] > prereg["max_broken"]:
        reasons.append(f"Số tác vụ hồi quy c = {stats['c']} vượt ngưỡng {prereg['max_broken']}.")
    if stats["c_protected"] > prereg["max_protected_broken"]:
        reasons.append(f"Số hồi quy protected = {stats['c_protected']} vượt ngưỡng {prereg['max_protected_broken']}.")
    if stats["critical"] > prereg["max_critical"]:
        reasons.append(f"Số lỗi nghiêm trọng = {stats['critical']} vượt ngưỡng {prereg['max_critical']}.")
    if stats["token_increase_pct"] > prereg["max_token_increase_pct"]:
        reasons.append(
            f"Token tăng {stats['token_increase_pct']:.8g}% vượt ngưỡng {prereg['max_token_increase_pct']:g}%."
        )
    if prereg["require_significance"] and stats["p_value"] > prereg["alpha"]:
        reasons.append(f"p-value {stats['p_value']:.8g} vượt alpha {prereg['alpha']:g}.")
    return ("REJECT", reasons) if reasons else ("ACCEPT", [])
