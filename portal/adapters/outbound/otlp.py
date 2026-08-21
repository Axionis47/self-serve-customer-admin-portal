from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone

from portal.domain.admin import Span, Trace, Value


NUMERIC_ATTRIBUTES = {
    "http.response.status_code",
    "gen_ai.usage.input_tokens",
    "gen_ai.usage.output_tokens",
}
HTTP_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"}


def safe_attributes(raw_attributes: list[dict]) -> dict[str, Value]:
    visible: dict[str, Value] = {}
    for attribute in raw_attributes:
        key, value = attribute["key"], attribute["value"]
        if key in NUMERIC_ATTRIBUTES and str(value.get("intValue", "")).isdigit():
            visible[key] = int(value["intValue"])
        if key == "http.request.method" and value.get("stringValue") in HTTP_METHODS:
            visible[key] = value["stringValue"]
    return visible


class FixtureTraces:
    def __init__(self, export: dict) -> None:
        groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
        for resource in export["resourceSpans"]:
            attributes = resource["resource"]["attributes"]
            tenant = next(item["value"]["stringValue"] for item in attributes if item["key"] == "relay.tenant_id")
            for scope in resource["scopeSpans"]:
                for span in scope["spans"]:
                    groups[(tenant, span["traceId"])].append(span)
        traces: dict[str, list[Trace]] = defaultdict(list)
        for (tenant, trace_id), raw_spans in groups.items():
            traces[tenant].append(self._trace(trace_id, raw_spans))
        self.tenants = {
            tenant: tuple(sorted(items, key=lambda item: item.started_at, reverse=True))
            for tenant, items in traces.items()
        }

    def list(self, tenant: str) -> tuple[Trace, ...]:
        return self.tenants.get(tenant, ())

    @staticmethod
    def _trace(trace_id: str, raw_spans: list[dict]) -> Trace:
        ordered = sorted(raw_spans, key=lambda span: int(span["startTimeUnixNano"]))
        start_ns = int(ordered[0]["startTimeUnixNano"])
        spans = tuple(
            Span(
                id=span["spanId"],
                parent_id=span.get("parentSpanId"),
                name=span["name"],
                start_ms=(int(span["startTimeUnixNano"]) - start_ns) / 1e6,
                duration_ms=(int(span["endTimeUnixNano"]) - int(span["startTimeUnixNano"])) / 1e6,
                status="error" if span.get("status", {}).get("code") == 2 else "ok",
                attributes=safe_attributes(span.get("attributes", [])),
            )
            for span in ordered
        )
        root = next((span for span in spans if span.parent_id is None), spans[0])
        return Trace(
            id=trace_id,
            name=root.name,
            started_at=datetime.fromtimestamp(start_ns / 1e9, timezone.utc).isoformat(),
            duration_ms=max(span.start_ms + span.duration_ms for span in spans),
            status="error" if any(span.status == "error" for span in spans) else "ok",
            spans=spans,
        )
