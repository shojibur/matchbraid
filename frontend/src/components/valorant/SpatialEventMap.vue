<script setup lang="ts">
import { computed, ref } from 'vue'

import type { QueryState } from '@/analytics/useWorkspaceQueries'
import type { QueryResult } from '@/api/client'
import type { FindingCapture } from '@/findings/findingCapture'
import QueryStateView from '@/components/analytics/QueryStateView.vue'
import AgentIdentity from '@/components/AgentIdentity.vue'
import EmptyState from '@/components/EmptyState.vue'
import { Button } from '@/components/ui/button'

type AbilityResult = Extract<QueryResult['result'], { kind: 'val.ability-casts' }>
type OperatorResult = Extract<QueryResult['result'], { kind: 'val.operator-events' }>
type SpatialResult = AbilityResult | OperatorResult
type AbilityRow = AbilityResult['rows'][number]
type OperatorRow = OperatorResult['rows'][number]
type SpatialRow = AbilityRow | OperatorRow
type Geometry = NonNullable<SpatialResult['geometry']>

const props = defineProps<{
  instance: {
    instance_id: string
    parameters: { region_id?: string | null; show_density?: boolean; marker_size?: number; density_bins?: number }
  }
  state?: QueryState
}>()
const emit = defineEmits<{
  'inspect-evidence': [reference: string]
  'save-finding': [capture: FindingCapture]
}>()

const scale = ref(1)
const offsetX = ref(0)
const offsetY = ref(0)
const selectedRegion = ref<string | null>(props.instance.parameters.region_id ?? null)
const selectedEvent = ref<SpatialRow | null>(null)
const density = ref(props.instance.parameters.show_density === true)
const markerSize = computed(() => props.instance.parameters.marker_size ?? 6)
const timeline = ref(100)

const result = computed<SpatialResult | null>(() => {
  if (props.state?.status !== 'ready') return null
  const value = props.state.result.result
  return value.kind === 'val.ability-casts' || value.kind === 'val.operator-events' ? value : null
})
const geometry = computed<Geometry | null>(() => result.value?.geometry ?? null)
const isAbility = computed(() => result.value?.kind === 'val.ability-casts')
const viewBox = computed(() => {
  const current = geometry.value
  if (!current) return '0 0 1000 1000'
  return `${offsetX.value} ${offsetY.value} ${current.width / scale.value} ${current.height / scale.value}`
})
const totalRows = computed(() => {
  const current = result.value
  if (!current) return 0
  return current.kind === 'val.ability-casts'
    ? current.rows.length
    : current.rows.filter((row) => row.x !== null && row.y !== null).length
})
const markerRows = computed<SpatialRow[]>(() => {
  const current = result.value
  if (!current) return []
  const rows =
    current.kind === 'val.ability-casts'
      ? current.rows
      : current.rows.filter((row) => row.x !== null && row.y !== null)
  const ordered = [...rows].sort(
    (a, b) =>
      a.game_id.localeCompare(b.game_id) ||
      a.round_id.localeCompare(b.round_id) ||
      a.event_id.localeCompare(b.event_id),
  )
  const limit = Math.ceil((ordered.length * timeline.value) / 100)
  return ordered.slice(0, limit)
})
const maxDensity = computed(() => {
  if (result.value?.kind !== 'val.ability-casts') return 1
  return Math.max(1, ...result.value.density_cells.map((cell) => cell.count))
})

function pointInPolygon(x: number, y: number, polygon: number[][]): boolean {
  let inside = false
  for (let index = 0; index < polygon.length; index += 1) {
    const point = polygon[index]
    const next = polygon[(index + 1) % polygon.length]
    if (!point || !next) continue
    const x1 = point[0] ?? 0
    const y1 = point[1] ?? 0
    const x2 = next[0] ?? 0
    const y2 = next[1] ?? 0
    if ((y1 > y) !== (y2 > y) && x < ((x2 - x1) * (y - y1)) / ((y2 - y1) || 1e-9) + x1) {
      inside = !inside
    }
  }
  return inside
}

const visibleRows = computed(() => {
  const current = result.value
  if (!current) return []
  const region = geometry.value?.regions.find((item) => item.region_id === selectedRegion.value)
  if (!region) return markerRows.value
  return markerRows.value.filter(
    (row) => row.x !== null && row.y !== null && pointInPolygon(row.x, row.y, region.polygon),
  )
})
const visibleDensity = computed(() => {
  if (result.value?.kind !== 'val.ability-casts') return []
  const region = geometry.value?.regions.find((item) => item.region_id === selectedRegion.value)
  const width = geometry.value?.width ?? 0
  const height = geometry.value?.height ?? 0
  if (!width || !height) return []
  const bins = Math.max(4, Math.min(20, props.instance.parameters.density_bins ?? 10))
  const counts = new Map<string, { x: number; y: number; w: number; h: number; count: number; group: 'primary' | 'comparison' }>()
  for (const row of visibleRows.value) {
    if (row.x === null || row.y === null) continue
    const column = Math.min(bins - 1, Math.max(0, Math.floor((row.x / width) * bins)))
    const rowIndex = Math.min(bins - 1, Math.max(0, Math.floor((row.y / height) * bins)))
    const group = 'group' in row && row.group === 'comparison' ? 'comparison' : 'primary'
    const key = `${group}:${column}:${rowIndex}`
    const existing = counts.get(key)
    if (existing) existing.count += 1
    else {
      counts.set(key, {
        x: (column * width) / bins,
        y: (rowIndex * height) / bins,
        w: width / bins,
        h: height / bins,
        count: 1,
        group,
      })
    }
  }
  const cells = [...counts.values()]
  if (!region) return cells
  return cells.filter((cell) =>
    pointInPolygon(cell.x + cell.w / 2, cell.y + cell.h / 2, region.polygon),
  )
})
const selectedRegionName = computed(
  () => geometry.value?.regions.find((region) => region.region_id === selectedRegion.value)?.name ?? null,
)

function zoom(factor: number): void {
  const current = geometry.value
  if (!current) return
  const next = Math.min(6, Math.max(1, scale.value * factor))
  const oldWidth = current.width / scale.value
  const oldHeight = current.height / scale.value
  const newWidth = current.width / next
  const newHeight = current.height / next
  offsetX.value += (oldWidth - newWidth) / 2
  offsetY.value += (oldHeight - newHeight) / 2
  scale.value = next
}

function pan(dx: number, dy: number): void {
  const current = geometry.value
  if (!current) return
  offsetX.value += dx * current.width / scale.value
  offsetY.value += dy * current.height / scale.value
}

function resetView(): void {
  scale.value = 1
  offsetX.value = 0
  offsetY.value = 0
}

let dragging = false
let lastX = 0
let lastY = 0
function onPointerDown(event: PointerEvent): void {
  dragging = true
  lastX = event.clientX
  lastY = event.clientY
}
function onPointerMove(event: PointerEvent): void {
  if (!dragging || !geometry.value) return
  const svg = event.currentTarget as SVGSVGElement
  const dx = ((event.clientX - lastX) * (geometry.value.width / scale.value)) / svg.clientWidth
  const dy = ((event.clientY - lastY) * (geometry.value.height / scale.value)) / svg.clientHeight
  offsetX.value -= dx
  offsetY.value -= dy
  lastX = event.clientX
  lastY = event.clientY
}
function onPointerUp(): void {
  dragging = false
}

function eventLabel(row: SpatialRow): string {
  if ('ability_name' in row) return `${row.player_name} · ${row.ability_name}`
  return `${row.player_name} · ${row.event_type.replaceAll('_', ' ')}`
}

function eventColor(row: SpatialRow): string {
  return 'group' in row && row.group === 'comparison' ? 'var(--color-warning, #f59e0b)' : 'var(--color-brand, #14b8a6)'
}

function inspect(): void {
  if (props.state?.status === 'ready') emit('inspect-evidence', props.state.result.evidence_ref)
}
</script>

<template>
  <QueryStateView
    :instance-id="instance.instance_id"
    :state="state"
    @inspect-evidence="emit('inspect-evidence', $event)"
    @save-finding="emit('save-finding', $event)"
  >
    <template #default="{ result: queryResult }">
      <div class="flex h-full min-h-[28rem] flex-col gap-2" :data-result-kind="queryResult.result.kind">
        <template v-if="geometry">
          <div class="flex flex-wrap items-center gap-2">
            <Button variant="outline" size="sm" aria-label="Zoom out" data-testid="spatial-zoom-out" @click="zoom(1 / 1.25)">
              −
            </Button>
            <Button variant="outline" size="sm" aria-label="Zoom in" data-testid="spatial-zoom-in" @click="zoom(1.25)">
              +
            </Button>
            <Button variant="outline" size="sm" aria-label="Pan left" @click="pan(-0.2, 0)">←</Button>
            <Button variant="outline" size="sm" aria-label="Pan right" @click="pan(0.2, 0)">→</Button>
            <Button variant="outline" size="sm" aria-label="Pan up" @click="pan(0, -0.2)">↑</Button>
            <Button variant="outline" size="sm" aria-label="Pan down" @click="pan(0, 0.2)">↓</Button>
            <Button variant="outline" size="sm" data-testid="spatial-reset" @click="resetView">Reset view</Button>
            <Button
              v-if="isAbility"
              variant="outline"
              size="sm"
              :aria-pressed="density"
              data-testid="spatial-density-toggle"
              @click="density = !density"
            >
              {{ density ? 'Show markers' : 'Show density' }}
            </Button>
            <label class="flex items-center gap-1 text-xs">
              Region
              <select
                v-model="selectedRegion"
                class="h-8 rounded-md border bg-transparent px-1 text-xs"
                data-testid="spatial-region-select"
              >
                <option :value="null">All regions</option>
                <option v-for="region in geometry.regions" :key="region.region_id" :value="region.region_id">
                  {{ region.name }}
                </option>
              </select>
            </label>
            <Button v-if="selectedRegion" variant="ghost" size="sm" @click="selectedRegion = null">
              Clear region
            </Button>
          </div>
          <div class="flex flex-wrap items-center gap-2 text-xs">
            <label for="spatial-timeline" class="font-medium">Event timeline</label>
            <input
              id="spatial-timeline"
              v-model.number="timeline"
              type="range"
              min="0"
              max="100"
              step="1"
              class="min-w-40 flex-1"
              :aria-label="`Show first ${timeline}% of events`"
              data-testid="spatial-timeline"
            />
            <span class="font-mono text-text-secondary">
              {{ visibleRows.length }} / {{ totalRows }} events
            </span>
            <Button variant="ghost" size="sm" @click="timeline = 100">All events</Button>
          </div>
          <p class="text-xs text-text-secondary" data-testid="spatial-legend">
            <template v-if="isAbility">
              Recorded cast location at ability use (synthetic) — not a landing point, projectile endpoint, or
              effect area. Density counts cast snapshots in a {{ result?.kind === 'val.ability-casts' ? '10 by 10' : '' }}
              grid.
              <span class="text-[#14b8a6]">Primary markers</span> use teal;
              <span class="text-[#f59e0b]">comparison markers</span> use amber.
            </template>
            <template v-else>
              Recorded operator-event location where present (synthetic) — not continuous movement, exact
              sightlines, or purchase inference.
            </template>
            <span v-if="selectedRegionName"> · Region: {{ selectedRegionName }} ({{ visibleRows.length }} events)</span>
          </p>
          <div class="grid min-h-0 flex-1 gap-3 lg:grid-cols-[minmax(0,1fr)_16rem]">
            <svg
              class="h-full min-h-80 w-full touch-none rounded-md border bg-black/20"
              :viewBox="viewBox"
              role="img"
              :aria-label="`${geometry.map_name} spatial event map`"
              data-testid="spatial-map"
              @wheel.prevent="zoom($event.deltaY < 0 ? 1.25 : 1 / 1.25)"
              @pointerdown="onPointerDown"
              @pointermove="onPointerMove"
              @pointerup="onPointerUp"
              @pointercancel="onPointerUp"
              @pointerleave="onPointerUp"
            >
              <rect x="0" y="0" :width="geometry.width" :height="geometry.height" fill="transparent" />
              <g>
                <polygon
                  v-for="region in geometry.regions"
                  :key="region.region_id"
                  :points="region.polygon.map(([x, y]) => `${x},${y}`).join(' ')"
                  :fill="selectedRegion === region.region_id ? 'rgba(20,184,166,0.22)' : 'rgba(148,163,184,0.08)'"
                  stroke="rgba(148,163,184,0.65)"
                  stroke-width="2"
                  class="cursor-pointer"
                  @click="selectedRegion = selectedRegion === region.region_id ? null : region.region_id"
                >
                  <title>{{ region.name }}</title>
                </polygon>
              </g>
              <g v-if="density && isAbility">
                <rect
                  v-for="cell in visibleDensity"
                  :key="`${cell.group}:${cell.x}:${cell.y}`"
                  :x="cell.x"
                  :y="cell.y"
                  :width="cell.w"
                  :height="cell.h"
                  :fill="cell.group === 'comparison' ? '#f59e0b' : '#14b8a6'"
                  :fill-opacity="0.12 + (cell.count / maxDensity) * 0.7"
                  stroke="rgba(255,255,255,0.25)"
                  stroke-width="1"
                >
                  <title>{{ cell.count }} cast snapshots</title>
                </rect>
              </g>
              <g v-else>
                <circle
                  v-for="row in visibleRows"
                  :key="row.event_id"
                  :cx="row.x ?? 0"
                  :cy="row.y ?? 0"
                  :r="markerSize"
                  :fill="eventColor(row)"
                  fill-opacity="0.8"
                  stroke="white"
                  stroke-width="1"
                  class="cursor-pointer"
                  :data-event-id="row.event_id"
                  @click="selectedEvent = row"
                >
                  <title>{{ eventLabel(row) }}</title>
                </circle>
              </g>
              <g>
                <text
                  v-for="callout in geometry.callouts"
                  :key="callout.label"
                  :x="callout.x"
                  :y="callout.y"
                  fill="rgba(255,255,255,0.8)"
                  font-size="18"
                  text-anchor="middle"
                >
                  {{ callout.label }}
                </text>
              </g>
            </svg>
            <aside class="flex flex-col gap-2 rounded-md border p-3 text-xs" data-testid="spatial-event-inspector">
              <h4 class="font-medium">Event inspection</h4>
              <p v-if="!selectedEvent" class="text-text-secondary">
                Select a marker to inspect its recorded event and source.
              </p>
              <template v-else>
                <AgentIdentity :agent-id="selectedEvent.agent_id" :name="selectedEvent.agent_name" size="md" />
                <p class="font-medium">{{ eventLabel(selectedEvent) }}</p>
                <dl class="grid grid-cols-[auto_1fr] gap-x-2 gap-y-1">
                  <dt class="text-text-secondary">Event</dt>
                  <dd class="font-mono">{{ selectedEvent.event_id }}</dd>
                  <dt class="text-text-secondary">Map</dt>
                  <dd>{{ selectedEvent.map_name }}</dd>
                  <dt class="text-text-secondary">Team</dt>
                  <dd>{{ selectedEvent.team_name }}</dd>
                  <dt class="text-text-secondary">Side</dt>
                  <dd>{{ selectedEvent.side }}</dd>
                  <dt class="text-text-secondary">Round</dt>
                  <dd>{{ selectedEvent.round_id }}</dd>
                  <dt class="text-text-secondary">Coordinates</dt>
                  <dd class="font-mono">{{ selectedEvent.x }}, {{ selectedEvent.y }}</dd>
                  <dt class="text-text-secondary">Semantics</dt>
                  <dd>{{ selectedEvent.location_semantics }}</dd>
                  <dt class="text-text-secondary">Source</dt>
                  <dd class="break-all font-mono">{{ selectedEvent.source_ref }}</dd>
                </dl>
                <Button variant="outline" size="sm" data-testid="spatial-inspect-evidence" @click="inspect">
                  Inspect Evidence DNA
                </Button>
              </template>
            </aside>
          </div>
        </template>
        <EmptyState
          v-else
          title="No map geometry"
          description="Select one supported map to plot synthetic spatial events. The event table remains available with all source records."
          data-testid="spatial-no-geometry"
        />
      </div>
    </template>
  </QueryStateView>
</template>
