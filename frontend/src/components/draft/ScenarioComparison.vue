<script setup lang="ts">
import { computed } from 'vue'

import type { CatalogChampion, ScenarioComparison } from '@/api/client'
import { captureFromComparison, type FindingCapture } from '@/findings/findingCapture'
import ChampionIdentity from '@/components/ChampionIdentity.vue'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'

const props = withDefaults(
  defineProps<{
    comparison: ScenarioComparison
    champions: CatalogChampion[]
    workspaceId?: string
    instanceId?: string
  }>(),
  { workspaceId: '', instanceId: '' },
)
const emit = defineEmits<{
  'inspect-evidence': [reference: string]
  'save-finding': [capture: FindingCapture]
}>()

const names = computed(() => new Map(props.champions.map((champion) => [champion.champion_id, champion.name])))
const label = (id: string) => names.value.get(id) ?? id
const list = (ids: string[]) => (ids.length > 0 ? ids.map(label).join(', ') : 'None')
</script>

<template>
  <Card data-testid="scenario-comparison">
    <CardHeader>
      <CardTitle>Scenario comparison</CardTitle>
      <CardDescription>
        Deterministic state differences only — no effectiveness, win probability, or proficiency scores.
      </CardDescription>
    </CardHeader>
    <CardContent class="flex max-h-[44rem] flex-col gap-4 overflow-auto">
      <div class="flex flex-wrap items-center justify-between gap-2 text-sm">
        <p>
          <span class="font-medium">{{ comparison.left.name }}</span>
          <span class="text-text-secondary"> vs </span>
          <span class="font-medium">{{ comparison.right.name }}</span>
        </p>
        <div class="flex gap-2">
          <Button
            variant="outline"
            size="sm"
            data-testid="comparison-save-finding"
            @click="emit('save-finding', captureFromComparison(comparison, workspaceId, instanceId))"
          >
            Save finding
          </Button>
          <Button
            variant="outline"
            size="sm"
            data-testid="comparison-evidence"
            @click="emit('inspect-evidence', comparison.evidence_ref)"
          >
            Evidence
          </Button>
        </div>
      </div>

      <section
        v-for="game in comparison.games"
        :key="game.game_number"
        class="flex flex-col gap-3 rounded-xl border bg-gradient-to-br from-white/[0.05] to-transparent p-4 shadow-sm"
        :data-testid="`comparison-game-${game.game_number}`"
      >
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h3 class="text-sm font-medium">Game {{ game.game_number }}</h3>
          <p class="font-mono text-xs text-text-secondary">
            {{ game.left_status }} / {{ game.right_status }}
          </p>
        </div>

        <div class="grid gap-2 text-xs md:grid-cols-2">
          <div>
            <p class="font-medium">Confirmed locks only in {{ comparison.left.name }}</p>
            <div class="flex flex-wrap gap-1">
              <ChampionIdentity
                v-for="id in game.confirmed_locks_only_left"
                :key="id"
                :champion-id="id"
                :name="label(id)"
              />
              <span v-if="game.confirmed_locks_only_left.length === 0" class="text-text-secondary">None</span>
            </div>
          </div>
          <div>
            <p class="font-medium">Confirmed locks only in {{ comparison.right.name }}</p>
            <div class="flex flex-wrap gap-1">
              <ChampionIdentity
                v-for="id in game.confirmed_locks_only_right"
                :key="id"
                :champion-id="id"
                :name="label(id)"
              />
              <span v-if="game.confirmed_locks_only_right.length === 0" class="text-text-secondary">None</span>
            </div>
          </div>
          <div>
            <p class="font-medium">Projected locks only in {{ comparison.left.name }}</p>
            <div class="flex flex-wrap gap-1">
              <ChampionIdentity
                v-for="id in game.projected_locks_only_left"
                :key="id"
                :champion-id="id"
                :name="label(id)"
              />
              <span v-if="game.projected_locks_only_left.length === 0" class="text-text-secondary">None</span>
            </div>
          </div>
          <div>
            <p class="font-medium">Projected locks only in {{ comparison.right.name }}</p>
            <div class="flex flex-wrap gap-1">
              <ChampionIdentity
                v-for="id in game.projected_locks_only_right"
                :key="id"
                :champion-id="id"
                :name="label(id)"
              />
              <span v-if="game.projected_locks_only_right.length === 0" class="text-text-secondary">None</span>
            </div>
          </div>
        </div>

        <details class="text-xs">
          <summary class="cursor-pointer font-medium">Availability differences</summary>
          <div class="mt-2 grid gap-2 md:grid-cols-2">
            <p><span class="font-medium">Only in {{ comparison.left.name }}:</span> {{ list(game.available_only_left) }}</p>
            <p><span class="font-medium">Only in {{ comparison.right.name }}:</span> {{ list(game.available_only_right) }}</p>
          </div>
        </details>

        <div v-if="game.pools.length > 0" class="flex flex-col gap-2">
          <h4 class="text-xs font-medium">Coach-authored pools</h4>
          <div
            v-for="pool in game.pools"
            :key="`${pool.team_id}:${pool.role}`"
            class="rounded border p-2 text-xs"
            :data-testid="`comparison-pool-${pool.team_id}-${pool.role}`"
          >
            <p class="font-medium">{{ pool.team_id }} · {{ pool.role }}</p>
            <p>
              {{ comparison.left.name }}: {{ pool.left_remaining.length }} remaining
              <span v-if="pool.left_depleted" class="text-warning">(depleted)</span>
              · {{ comparison.right.name }}: {{ pool.right_remaining.length }} remaining
              <span v-if="pool.right_depleted" class="text-warning">(depleted)</span>
            </p>
            <p v-if="pool.only_left.length > 0" class="text-text-secondary">Only left: {{ list(pool.only_left) }}</p>
            <p v-if="pool.only_right.length > 0" class="text-text-secondary">Only right: {{ list(pool.only_right) }}</p>
          </div>
        </div>

        <div v-if="game.left_conflicts.length > 0 || game.right_conflicts.length > 0" class="flex flex-col gap-1 text-xs">
          <h4 class="font-medium">Rule conflicts</h4>
          <p v-for="conflict in game.left_conflicts" :key="`left-${conflict.code}-${conflict.champion_id}`" class="text-warning">
            {{ comparison.left.name }}: {{ conflict.message }} ({{ conflict.code }})
          </p>
          <p v-for="conflict in game.right_conflicts" :key="`right-${conflict.code}-${conflict.champion_id}`" class="text-warning">
            {{ comparison.right.name }}: {{ conflict.message }} ({{ conflict.code }})
          </p>
        </div>
      </section>
    </CardContent>
  </Card>
</template>
