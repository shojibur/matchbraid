"""Evidence DNA: one record per executed query, addressed by an opaque application reference.

The reference is a digest of the exact execution context (workspace revision and digest, component,
metric and calculation version, dataset version, applied filters, and parameters), so the record
always describes the query that actually ran. Records live in a small bounded in-memory store; a
reference never encodes a file path or source identifier and is lost on restart (clients re-query).
"""

from __future__ import annotations

import hashlib
import re
import threading
from collections import OrderedDict
from typing import Literal

from pydantic import BaseModel

from matchbraid.analytics.lol_draft import (
    MetricSourceReference,
    SampleSummary,
    UsageSampleSummary,
    ValorantSampleSummary,
)
from matchbraid.registries import EvidenceClassification
from matchbraid.workspaces.spec import canonical_json

EVIDENCE_REF_PATTERN = re.compile(r"^ev_[a-f0-9]{40}$")
MAX_EVIDENCE_RECORDS = 512


class AppliedFilter(BaseModel):
    filter_id: str
    kind: str
    label: str
    value: str | None
    value_label: str | None


class RuleFinding(BaseModel):
    code: str
    message: str
    game_id: str | None
    team_id: str | None
    champion_id: str | None
    projected: bool


class ScenarioComparisonContext(BaseModel):
    left_scenario_id: str
    left_name: str
    left_digest: str
    right_scenario_id: str
    right_name: str
    right_digest: str
    differing_games: int
    workspace_binding_verified: bool = False
    scenario_persisted: bool = False
    instance_id: str | None = None


class RuleEvidenceContext(BaseModel):
    rules_profile_id: str
    rules_profile_version: int
    rules_source_title: str
    rules_source_url: str
    scenario_digest: str
    source_scenario_digest: str | None = None
    workspace_binding_verified: bool = False
    scenario_persisted: bool = False
    findings: list[RuleFinding]


class EvidenceRecord(BaseModel):
    evidence_ref: str
    classification: EvidenceClassification
    data_mode: Literal["synthetic", "grid_metadata"]
    synthetic: bool
    metric_id: str
    metric_name: str
    metric_version: int
    calculation_version: str
    calculation_definition: str
    unit_of_analysis: str
    eligibility_policy: list[str]
    dataset_id: str
    dataset_version: str
    dataset_digest: str
    registry_version: str
    workspace_id: str
    workspace_revision: int
    spec_digest: str
    instance_id: str
    component_id: str
    applied_filters: list[AppliedFilter]
    parameters: dict[str, object]
    sample: SampleSummary | UsageSampleSummary | ValorantSampleSummary
    source_references: list[MetricSourceReference]
    source_references_truncated: bool
    limitations: list[str]
    rule_context: RuleEvidenceContext | None = None
    comparison_context: ScenarioComparisonContext | None = None


def evidence_ref(context: dict[str, object]) -> str:
    return "ev_" + hashlib.sha256(canonical_json(context).encode("utf-8")).hexdigest()[:40]


class EvidenceStore:
    def __init__(self, capacity: int = MAX_EVIDENCE_RECORDS) -> None:
        self._capacity = capacity
        self._records: OrderedDict[str, EvidenceRecord] = OrderedDict()
        self._payloads: dict[str, dict[str, object]] = {}
        self._lock = threading.Lock()

    def put(self, record: EvidenceRecord) -> None:
        with self._lock:
            self._records[record.evidence_ref] = record
            self._payloads.pop(record.evidence_ref, None)
            self._records.move_to_end(record.evidence_ref)
            while len(self._records) > self._capacity:
                evicted, _ = self._records.popitem(last=False)
                self._payloads.pop(evicted, None)

    def put_with_result(self, record: EvidenceRecord, result: dict[str, object]) -> None:
        """Retain the exact displayed result alongside its evidence for durable findings."""
        with self._lock:
            self._records[record.evidence_ref] = record
            self._payloads[record.evidence_ref] = result
            self._records.move_to_end(record.evidence_ref)
            while len(self._records) > self._capacity:
                evicted, _ = self._records.popitem(last=False)
                self._payloads.pop(evicted, None)

    def get(self, reference: str) -> EvidenceRecord | None:
        if not EVIDENCE_REF_PATTERN.fullmatch(reference):
            return None
        with self._lock:
            return self._records.get(reference)

    def get_with_result(self, reference: str) -> tuple[EvidenceRecord, dict[str, object]] | None:
        """Return the evidence and its server-captured result, or None when unavailable."""
        if not EVIDENCE_REF_PATTERN.fullmatch(reference):
            return None
        with self._lock:
            record = self._records.get(reference)
            if record is None:
                return None
            payload = self._payloads.get(reference)
            if payload is None:
                return None
            return record, payload

    def clear(self) -> None:
        with self._lock:
            self._records.clear()
            self._payloads.clear()
