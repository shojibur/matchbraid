import type { Component } from 'vue'

import type { components } from '@/api/schema'

export type ComponentInstance = components['schemas']['ComponentInstance']

/** Render state of one component slot, derived from backend validation and renderer presence. */
export type ContainerState = 'available' | 'unavailable' | 'blocked_by_policy' | 'renderer_missing'

/**
 * Frontend renderers keyed by registered backend `component_id`. Registration here only says
 * how to draw a component; whether it may run is decided by the backend validation result.
 * M1 ships no analytical renderer: every registered component is unavailable until its metric
 * and capabilities are implemented (the first one arrives with M2).
 */
export type RendererRegistry = ReadonlyMap<string, Component>

export const defaultRenderers: RendererRegistry = new Map()

export function resolveRenderer(componentId: string, renderers: RendererRegistry): Component | undefined {
  return renderers.get(componentId)
}
