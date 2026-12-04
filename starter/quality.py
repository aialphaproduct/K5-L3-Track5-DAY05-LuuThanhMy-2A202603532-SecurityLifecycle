from lib.types import BatchAction, RuleResult, RuleSpec

SEVERITY_ORDER: dict[str, int] = {"PASS": 0, "WARN": 1, "QUARANTINE": 2, "HOLD": 3}


def summarize_rule(rule: RuleSpec, eligible_count: int, bad_ids: list[str]) -> RuleResult:
    """Nhận đặc tả rule, số đơn vị đủ điều kiện và danh sách ID lỗi có thể lặp.
    Trả RuleResult có ID chuẩn hóa, tỷ lệ đạt, outcome, severity và action.
    Mẫu số 0 cho NO_DATA và tỷ lệ None. Báo lỗi nếu số ID lỗi phân biệt vượt mẫu số.
    """
    if eligible_count < 0:
        raise ValueError("Số đơn vị đủ điều kiện không được âm")
    unique_bad = sorted(set(bad_ids))
    if len(unique_bad) > eligible_count:
        raise ValueError(f"Số ID lỗi {len(unique_bad)} vượt mẫu số {eligible_count}")
    if eligible_count == 0:
        action: BatchAction = "WARN" if rule.severity == "WARN" else "HOLD"
        return RuleResult(rule.rule_id, 0, [], None, "NO_DATA", rule.severity, action)
    bad = len(unique_bad)
    good = eligible_count - bad
    pass_rate = good / eligible_count
    outcome = "PASS" if good * 100 >= rule.threshold * eligible_count else "FAIL"
    action = "PASS" if outcome == "PASS" else rule.action
    return RuleResult(rule.rule_id, eligible_count, unique_bad, pass_rate, outcome,
                      rule.severity, action)


def decide_action(results: list[RuleResult]) -> BatchAction:
    """Trả BatchAction nghiêm trọng nhất theo thứ tự của rule. Danh sách rỗng trả PASS."""
    worst = "PASS"
    for result in results:
        if SEVERITY_ORDER[result.action] > SEVERITY_ORDER[worst]:
            worst = result.action
    return worst
