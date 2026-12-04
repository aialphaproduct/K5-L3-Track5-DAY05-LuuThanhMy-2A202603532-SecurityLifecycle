from collections import defaultdict, deque

from lib.runevent import column_lineage_facet, dataset, to_wire
from lib.types import ColumnEdge, ColumnRef, DatasetRef, ImpactResult, RunContext


def reachable(origin: ColumnRef, edges: set[ColumnEdge]) -> dict[ColumnRef, list[ColumnRef]]:
    """Cấp sẵn: duyệt theo chiều rộng, trả {cột tới được: đường đi từ origin}, kể cả origin."""
    neighbors = defaultdict(list)
    for edge in sorted(edges):
        neighbors[edge.source].append(edge.target)
    visited = {origin: [origin]}
    queue = deque([origin])
    while queue:
        node = queue.popleft()
        for child in neighbors[node]:
            if child not in visited:
                visited[child] = visited[node] + [child]
                queue.append(child)
    return visited


def build_run_event(context: RunContext, event_type: str, inputs: list[DatasetRef],
                    outputs: list[DatasetRef], column_edges: list[ColumnEdge]) -> dict:
    """Nhận ngữ cảnh run, loại sự kiện, danh sách dataset vào, ra và cạnh cấp cột.
    Trả đối tượng RunEvent hợp lệ theo schema OpenLineage kèm facet thích hợp.
    FAIL và START không công bố output thành công. Dataset thiếu version bỏ qua facet version.
    Một job thành công có 2 sự kiện chung runId, START và COMPLETE, với input có thể mang delta:14.
    Helper: dataset(ref) hoặc dataset(ref, column_lineage_facet(ref, column_edges)) và
    to_wire(context, event_type, inputs, outputs). dataset tự thêm facet version khi ref.version có giá trị.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch5 s45–s58, Ch7 s75–s77 và s96.
    """
    if event_type not in {"START", "COMPLETE", "FAIL"}:
        raise ValueError("Loại sự kiện lineage chưa được hỗ trợ")
    sources = [dataset(ref) for ref in sorted(inputs)]
    targets = []
    if event_type == "COMPLETE":
        for ref in sorted(outputs):
            facet = column_lineage_facet(ref, column_edges)
            targets.append(dataset(ref, facet))
    return to_wire(context, event_type, sources, targets)


def trace_impact(events: list[dict], origin: ColumnRef, run_ids: set[str],
                 expected_edges: set[ColumnEdge]) -> ImpactResult:
    """Nhận RunEvent, cột gốc, tập runId của lô và tập cạnh kỳ vọng.
    Trả ImpactResult(coverage, observed_edges, impacts, paths):
    coverage là chuỗi "n/m"; observed_edges là danh sách ColumnEdge không trùng, đã sắp xếp;
    impacts là {"serving.orders_agent/order_status": "CONFIRMED_IMPACT" hoặc "POSSIBLE_IMPACT"},
    khóa dạng "<dataset>/<field>", không gồm origin; paths cùng khóa, giá trị là list[ColumnRef].
    Hàm reachable ở trên đã cấp phần duyệt đồ thị.
    Bỏ run thiếu terminal thành công. Đồ thị có thể lặp cạnh hoặc có chu trình.
    Quan sát 2 trong 3 cạnh kỳ vọng cho độ phủ 2/3. Đường phụ thuộc cạnh thiếu chỉ có thể là POSSIBLE_IMPACT.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch5 s45–s58, Ch7 s75–s77 và s96.
    """
    runs: dict[str, list[dict]] = defaultdict(list)
    for event in events:
        run_id = event.get("run", {}).get("runId")
        if run_id in run_ids:
            runs[run_id].append(event)
    observed: set[ColumnEdge] = set()
    for group in runs.values():
        ordered = sorted(group, key=lambda event: event.get("eventTime", ""))
        if [event.get("eventType") for event in ordered] != ["START", "COMPLETE"]:
            continue
        complete = ordered[-1]
        job_names = {event["job"]["name"] for event in ordered if "job" in event}
        if len(job_names) != 1:
            continue
        for output in complete.get("outputs", []):
            facet = output.get("facets", {}).get("columnLineage") or {}
            for field, spec in (facet.get("fields") or {}).items():
                for item in spec.get("inputFields", []):
                    observed.add(ColumnEdge(
                        ColumnRef(item["namespace"], item["name"], item["field"]),
                        ColumnRef(output["namespace"], output["name"], field)))
    confirmed_paths = reachable(origin, observed)
    possible_paths = reachable(origin, observed | expected_edges)
    covered = len(observed & expected_edges)
    impacts: dict[str, str] = {}
    paths: dict[str, list[ColumnRef]] = {}
    for node in sorted(possible_paths, key=lambda item: (item.name, item.field)):
        if node == origin:
            continue
        key = f"{node.name}/{node.field}"
        impacts[key] = "CONFIRMED_IMPACT" if node in confirmed_paths else "POSSIBLE_IMPACT"
        paths[key] = confirmed_paths.get(node) or possible_paths[node]
    coverage = f"{covered}/{len(expected_edges)}"
    return ImpactResult(coverage, sorted(observed), impacts, paths)
