<script setup lang="ts">
import { computed } from 'vue'

import type { ComponentInstance, DraftScenario } from '@/api/client'
import { captureFromDraftAssessment, type FindingCapture } from '@/findings/findingCapture'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { useDraftStore } from '@/stores/draft'

withDefaults(
  defineProps<{
    instance: ComponentInstance
    state?: unknown
    scenario?: DraftScenario | null
    workspaceId?: string
  }>(),
  { workspaceId: '' },
)
const emit = defineEmits<{
  'inspect-evidence': [reference: string]
  'scenario-updated': [scenario: DraftScenario]
  'save-finding': [capture: FindingCapture]
}>()

const store = useDraftStore()
const assessment = computed(() => store.assessment)
const profile = computed(() => assessment.value?.rules_profile ?? store.profile)
const valid = computed(() => assessment.value?.valid ?? false)
const findings = computed(() => assessment.value?.issues ?? [])

function inspectEvidence(): void {
  const reference = assessment.value?.evidence_ref
  if (reference) emit('inspect-evidence', reference)
}
</script>

<template>
  <div class="flex flex-col gap-4" data-testid="draft-validation-summary">
    <section class="flex flex-col gap-2" aria-labelledby="draft-validation-heading">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <h4 id="draft-validation-heading" class="text-sm font-medium">Rule validation</h4>
        <Badge v-if="assessment" :variant="valid ? 'default' : 'destructive'" data-testid="draft-validity">
          {{ valid ? 'Valid coach-authored plan' : 'Rule issues detected' }}
        </Badge>
        <Badge v-else variant="outline">Not assessed</Badge>
      </div>
      <p class="text-xs text-text-secondary" data-testid="draft-validation-provenance">
        Coach-authored hypothetical input. Findings are deterministic rule outcomes, not historical evidence.
      </p>
      <p v-if="store.status === 'loading' && !assessment" role="status" class="text-xs text-text-secondary">
        Loading the rules profile and assessing this scenario…
      </p>
      <p v-if="store.error" role="alert" class="text-xs text-error">{{ store.error.message }}</p>
      <div v-if="assessment && findings.length === 0" class="text-xs text-success" data-testid="draft-no-findings">
        No rule violations detected.
      </div>
      <ul v-else-if="assessment" class="flex flex-col gap-1 text-xs" data-testid="draft-assessment-issues">
        <li
          v-for="issue in findings"
          :key="`${issue.code}:${issue.game_id}:${issue.team_id}:${issue.champion_id}`"
          class="rounded border border-error/40 p-2"
        >
          <span class="font-mono text-error">{{ issue.code }}</span>
          <span class="text-text-secondary"> · {{ issue.game_id ?? 'scenario' }}</span>
          <p>{{ issue.message }}</p>
          <p v-if="issue.projected" class="text-warning">Projected restriction — earlier hypothetical pick.</p>
        </li>
      </ul>
    </section>

    <section v-if="profile" class="flex flex-col gap-1" aria-labelledby="draft-profile-heading" data-testid="draft-profile">
      <h4 id="draft-profile-heading" class="text-sm font-medium">Rules profile and applicability</h4>
      <p>{{ profile.name }}</p>
      <p class="font-mono text-xs text-text-secondary">{{ profile.profile_id }}</p>
      <p class="text-xs text-text-secondary">{{ profile.applicability }}</p>
      <p class="text-xs">
        Source:
        <a :href="profile.source_url" target="_blank" rel="noreferrer noopener" class="underline" data-testid="draft-profile-source">
          {{ profile.source_title }}
        </a>
      </p>
      <p class="text-xs text-text-secondary">
        {{ profile.picks_per_team }} picks and {{ profile.standard_bans_per_team }} standard bans per team/game.
      </p>
    </section>

    <section v-if="assessment" class="flex flex-col gap-1" aria-labelledby="draft-digest-heading">
      <h4 id="draft-digest-heading" class="text-sm font-medium">Assessment evidence</h4>
      <p class="font-mono text-xs break-all text-text-secondary" data-testid="draft-scenario-digest">
        {{ assessment.scenario_digest }}
      </p>
      <p class="text-xs text-text-secondary">
        Classification: {{ assessment.evidence_classification.replaceAll('_', ' ') }}
      </p>
      <div class="flex flex-wrap gap-2">
        <Button
          variant="outline"
          size="sm"
          data-testid="draft-save-finding"
          @click="emit('save-finding', captureFromDraftAssessment(assessment, workspaceId, instance.instance_id))"
        >
          Save finding
        </Button>
        <Button
          variant="outline"
          size="sm"
          class="self-start"
          data-testid="draft-evidence-button"
          @click="inspectEvidence"
        >
          Open Evidence DNA
        </Button>
      </div>
    </section>
  </div>
</template>
