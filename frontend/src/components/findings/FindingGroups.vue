<script setup lang="ts">
import { computed } from 'vue'

import type { SavedFinding, WorkspaceLink } from '@/api/client'
import { Badge } from '@/components/ui/badge'
import { formatTimestamp } from '@/components/status'
import {
  classificationFor,
  classificationGroupLabel,
  classificationOrder,
} from '@/findings/classification'
import { snapshotPreview, snapshotRuleProfile, snapshotSample, snapshotSource } from '@/findings/findingCapture'

const props = withDefaults(
  defineProps<{
    findings: SavedFinding[]
    workspaceLinks?: WorkspaceLink[]
    testIdPrefix?: string
  }>(),
  { workspaceLinks: () => [], testIdPrefix: 'brief-finding' },
)

const groups = computed<Array<{ classification: string; label: string; items: SavedFinding[] }>>(() => {
  const grouped: Array<{ classification: string; label: string; items: SavedFinding[] }> = classificationOrder
    .map((classification) => ({
      classification,
      label: classificationGroupLabel(classification),
      items: props.findings.filter((finding) => finding.classification === classification),
    }))
    .filter((group) => group.items.length > 0)
  const known = new Set(classificationOrder)
  const other = props.findings.filter((finding) => !known.has(finding.classification))
  if (other.length > 0) grouped.push({ classification: 'other', label: 'Other evidence', items: other })
  return grouped
})

function sourceLine(finding: SavedFinding): string {
  const source = snapshotSource(finding)
  return [
    source.metricName ?? finding.title,
    source.workspaceId ? `workspace ${source.workspaceId}` : null,
    source.instanceId ? `instance ${source.instanceId}` : null,
    source.datasetVersion ? `dataset ${source.datasetVersion}` : null,
  ]
    .filter(Boolean)
    .join(' · ')
}

function sampleLine(finding: SavedFinding): string {
  const sample = snapshotSample(finding)
  if (!sample || sample.eligible === null || sample.inScope === null) return 'Sample details unavailable in the saved snapshot.'
  return `${sample.eligible} eligible of ${sample.inScope} games in scope (${sample.excluded ?? 0} excluded)`
}

function linkedTitle(finding: SavedFinding): string | null {
  const workspaceId = snapshotSource(finding).workspaceId
  if (!workspaceId) return null
  return props.workspaceLinks.find((link) => link.workspace_id === workspaceId)?.title ?? null
}

function revisionNote(finding: SavedFinding): string | null {
  const source = snapshotSource(finding)
  if (source.workspaceRevision === null) return null
  const link = props.workspaceLinks.find((item) => item.workspace_id === source.workspaceId)
  if (!link) return `Saved at workspace revision ${source.workspaceRevision}; source workspace is not linked.`
  if (link.revision !== source.workspaceRevision || link.spec_digest !== source.specDigest) {
    return `Saved at workspace revision ${source.workspaceRevision}; current link is revision ${link.revision}.`
  }
  return `Saved at workspace revision ${source.workspaceRevision}.`
}
</script>

<template>
  <div v-if="groups.length === 0" class="text-sm text-text-secondary" data-testid="findings-empty">
    No saved findings in this section.
  </div>
  <div v-else class="flex flex-col gap-4">
    <section
      v-for="group in groups"
      :key="group.classification"
      class="flex flex-col gap-2"
      :data-testid="`classification-group-${group.classification}`"
      :data-classification="group.classification"
    >
      <h3 class="text-sm font-medium">
        {{ group.label }} <span class="font-normal text-text-secondary">({{ group.items.length }})</span>
      </h3>
      <ul class="flex flex-col gap-2">
        <li
          v-for="finding in group.items"
          :key="finding.finding_id"
          class="flex flex-col gap-1.5 rounded-md border p-3 text-sm"
          :data-testid="`${testIdPrefix}-${finding.finding_id}`"
        >
          <div class="flex flex-wrap items-start justify-between gap-2">
            <div>
              <p class="font-medium">{{ finding.title }}</p>
              <p class="font-mono text-xs text-text-secondary">
                {{ finding.evidence_ref }} · {{ finding.kind === 'scenario_comparison' ? 'scenario comparison' : 'analytical' }}
              </p>
            </div>
            <Badge variant="outline">{{ classificationFor(finding.classification).label }}</Badge>
          </div>
          <p class="text-xs text-text-secondary">{{ sourceLine(finding) }}</p>
          <p class="text-xs text-text-secondary">{{ sampleLine(finding) }}</p>
          <p v-if="revisionNote(finding)" class="text-xs text-text-secondary" data-testid="finding-revision-note">
            {{ revisionNote(finding) }}
          </p>
          <p v-if="snapshotRuleProfile(finding)" class="text-xs text-info" data-testid="finding-rule-context">
            Deterministic rule validation · {{ snapshotRuleProfile(finding) }}
          </p>
          <p v-if="linkedTitle(finding)" class="text-xs text-text-secondary">Linked workspace: {{ linkedTitle(finding) }}</p>
          <p v-else class="text-xs text-warning" data-testid="finding-source-missing">
            Source workspace is no longer linked; the preserved evidence snapshot is still available.
          </p>
          <p v-if="finding.note" class="whitespace-pre-wrap" data-testid="finding-note-text">Coach note: {{ finding.note }}</p>
          <p v-else class="text-xs text-text-secondary">No coach note.</p>
          <details class="text-xs" :data-testid="`brief-snapshot-${finding.finding_id}`">
            <summary class="cursor-pointer font-medium">Preserved snapshot (raw JSON)</summary>
            <p class="mt-1 text-text-secondary">
              Captured {{ formatTimestamp(finding.snapshot.captured_at) }} · schema {{ finding.snapshot.schema_version }}
            </p>
            <pre class="mt-1 max-h-72 overflow-auto rounded-md border bg-app p-2 font-mono text-[11px]">{{ snapshotPreview(finding) }}</pre>
          </details>
        </li>
      </ul>
    </section>
  </div>
</template>