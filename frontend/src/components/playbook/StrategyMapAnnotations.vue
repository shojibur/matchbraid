<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import type { MapAnnotation, MapGeometryOption } from '@/api/client'
import { useApi } from '@/api/inject'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'

const props = defineProps<{ modelValue: MapAnnotation[]; game: 'lol' | 'valorant' }>()
const emit = defineEmits<{ 'update:modelValue': [annotations: MapAnnotation[]] }>()

const api = useApi()
const maps = ref<MapGeometryOption[]>([])
const selectedMapId = ref('')
const label = ref('')
const note = ref('')
const x = ref(0)
const y = ref(0)
let counter = 0

const selectedMap = computed(() => maps.value.find((map) => map.map_id === selectedMapId.value) ?? null)

async function load(): Promise<void> {
  if (props.game !== 'valorant') {
    maps.value = []
    return
  }
  maps.value = await api.listMapGeometry('valorant')
  if (!selectedMapId.value) selectedMapId.value = maps.value[0]?.map_id ?? ''
}

watch(() => props.game, load, { immediate: true })

function mapPoint(event: MouseEvent): void {
  if (!selectedMap.value) return
  const target = event.currentTarget as SVGSVGElement
  const bounds = target.getBoundingClientRect()
  x.value = Math.round(((event.clientX - bounds.left) / bounds.width) * selectedMap.value.width)
  y.value = Math.round(((event.clientY - bounds.top) / bounds.height) * selectedMap.value.height)
}

function addAnnotation(): void {
  const map = selectedMap.value
  if (!map || !label.value.trim()) return
  counter += 1
  const annotation: MapAnnotation = {
    annotation_id: `annotation-${Date.now().toString(36)}-${counter}`,
    map_id: map.map_id,
    map_name: map.map_name,
    x: x.value,
    y: y.value,
    label: label.value.trim(),
    note: note.value.trim(),
    geometry_version: map.geometry_version,
    source: 'coach_authored',
  }
  emit('update:modelValue', [...props.modelValue, annotation])
  label.value = ''
  note.value = ''
}

function removeAnnotation(id: string): void {
  emit('update:modelValue', props.modelValue.filter((annotation) => annotation.annotation_id !== id))
}
</script>

<template>
  <div class="flex flex-col gap-3" data-testid="strategy-annotations">
    <p v-if="game !== 'valorant'" class="text-sm text-text-secondary">
      Coach-authored map annotations use the independently authored synthetic VALORANT geometry.
    </p>
    <template v-else>
      <div class="flex flex-wrap items-end gap-2">
        <div class="flex flex-col gap-1">
          <Label for="annotation-map">Map</Label>
          <select
            id="annotation-map"
            v-model="selectedMapId"
            class="h-9 min-w-48 rounded-md border bg-transparent px-2 text-sm"
            data-testid="annotation-map"
          >
            <option v-for="map in maps" :key="map.map_id" :value="map.map_id">{{ map.map_name }}</option>
          </select>
        </div>
        <div class="flex flex-col gap-1">
          <Label for="annotation-label">Label</Label>
          <Input id="annotation-label" v-model="label" maxlength="120" class="w-48" data-testid="annotation-label" />
        </div>
        <div class="flex flex-col gap-1">
          <Label for="annotation-x">X</Label>
          <Input
            id="annotation-x"
            :model-value="x"
            type="number"
            min="0"
            class="w-24"
            data-testid="annotation-x"
            @update:model-value="x = Number($event)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <Label for="annotation-y">Y</Label>
          <Input
            id="annotation-y"
            :model-value="y"
            type="number"
            min="0"
            class="w-24"
            data-testid="annotation-y"
            @update:model-value="y = Number($event)"
          />
        </div>
        <Button variant="outline" size="sm" data-testid="annotation-add" @click="addAnnotation">Add annotation</Button>
      </div>
      <Textarea v-model="note" maxlength="2000" rows="2" placeholder="Coach annotation note" data-testid="annotation-note" />
      <svg
        v-if="selectedMap"
        :viewBox="`0 0 ${selectedMap.width} ${selectedMap.height}`"
        class="h-80 w-full rounded-md border bg-black/20"
        role="img"
        :aria-label="`${selectedMap.map_name} coach annotation map`"
        data-testid="annotation-map-canvas"
        @click="mapPoint"
      >
        <polygon
          v-for="region in selectedMap.regions"
          :key="String(region.region_id)"
          :points="(region.polygon as number[][]).map((point) => `${point[0]},${point[1]}`).join(' ')"
          fill="rgba(148,163,184,0.1)"
          stroke="rgba(148,163,184,0.65)"
          stroke-width="2"
        >
          <title>{{ region.name }}</title>
        </polygon>
        <g v-for="annotation in modelValue.filter((item) => item.map_id === selectedMap?.map_id)" :key="annotation.annotation_id">
          <circle :cx="annotation.x" :cy="annotation.y" r="8" fill="#14b8a6" stroke="white" stroke-width="2">
            <title>{{ annotation.label }}: {{ annotation.note }}</title>
          </circle>
          <text :x="annotation.x + 12" :y="annotation.y - 12" fill="white" font-size="18">{{ annotation.label }}</text>
        </g>
      </svg>
      <p class="text-xs text-text-secondary">
        Click the map to set X/Y. Annotations are coach-authored and are never mixed with observed events.
      </p>
      <ul class="flex flex-col gap-1 text-sm">
        <li
          v-for="annotation in modelValue"
          :key="annotation.annotation_id"
          class="flex flex-wrap items-center gap-2 rounded border p-2"
        >
          <span>{{ annotation.label }} · {{ annotation.map_name }} · ({{ annotation.x }}, {{ annotation.y }})</span>
          <Badge variant="outline">coach-authored</Badge>
          <Button variant="ghost" size="sm" @click="removeAnnotation(annotation.annotation_id)">Remove</Button>
        </li>
      </ul>
    </template>
  </div>
</template>
