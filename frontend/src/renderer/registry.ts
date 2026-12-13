import type { Component } from 'vue'

import type { components } from '@/api/schema'
import DataTable from '@/components/analytics/DataTable.vue'
import DistributionChart from '@/components/analytics/DistributionChart.vue'
import DraftSelectionBoard from '@/components/draft/DraftSelectionBoard.vue'
import DraftValidationSummary from '@/components/draft/DraftValidationSummary.vue'
import ComparisonChart from '@/components/valorant/ComparisonChart.vue'
import SpatialEventMap from '@/components/valorant/SpatialEventMap.vue'

export type ComponentInstance = components['schemas']['ComponentInstance']

/** Render state of one component slot, derived from backend validation and renderer presence. */
export type ContainerState = 'available' | 'unavailable' | 'blocked_by_policy' | 'renderer_missing'

/**
 * Frontend renderers keyed by registered backend `component_id`. Registration here only says
 * how to draw a component; whether it may run is decided by the backend validation result.
 * Every renderer receives the same props (`instance` and its query `state`) and may emit
 * `inspect-evidence`; game-specific meaning lives in the backend metric, not in the renderer.
 */
export type RendererRegistry = ReadonlyMap<string, Component>

export const defaultRenderers: RendererRegistry = new Map<string, Component>([
  ['chart.distribution', DistributionChart],
  ['chart.comparison', ComparisonChart],
  ['table.data', DataTable],
  ['spatial.event-map', SpatialEventMap],
  ['draft.selection-board', DraftSelectionBoard],
  ['draft.validation-summary', DraftValidationSummary],
])

export function resolveRenderer(componentId: string, renderers: RendererRegistry): Component | undefined {
  return renderers.get(componentId)
}
