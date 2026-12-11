import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import { defineComponent, h } from 'vue'

import type { ComponentEntry } from '@/api/client'
import WorkspaceCanvas from '@/renderer/WorkspaceCanvas.vue'

import { syntheticSpec, unavailableValidation } from './support/fakeBackend'

const catalog = [{ component_id: 'chart.distribution', name: 'Distribution chart' }] as ComponentEntry[]
const Probe = defineComponent({ props: { instance: { type: Object, required: true } }, setup: () => () => h('p', 'probe-rendered') })

describe('WorkspaceCanvas', () => {
  it('renders every component slot from the spec with its validated unavailable state', () => {
    const wrapper = mount(WorkspaceCanvas, {
      props: { spec: syntheticSpec, validation: unavailableValidation(), catalog },
    })
    const slots = wrapper.findAll('[data-instance-id]')
    expect(slots.map((slot) => slot.attributes('data-instance-id'))).toEqual(['counts', 'table'])
    expect(slots.every((slot) => slot.attributes('data-state') === 'unavailable')).toBe(true)
    expect(wrapper.text()).toContain('Distribution chart')
    expect(wrapper.text()).toContain('cannot run in the current data mode')
    expect(wrapper.text()).toContain('chart.distribution')
  })

  it('places components using the declared grid layout', () => {
    const wrapper = mount(WorkspaceCanvas, { props: { spec: syntheticSpec, validation: unavailableValidation(), catalog } })
    const canvas = wrapper.get('[data-testid="workspace-canvas"]')
    expect(canvas.attributes('style')).toMatch(/repeat\(12, minmax\(0(px)?, 1fr\)\)/)
    const cells = canvas.findAll(':scope > div')
    const placement = (index: number) => {
      const style = (cells[index]!.element as HTMLElement).style
      return [style.gridColumnStart, style.gridColumnEnd, style.gridRowStart, style.gridRowEnd]
    }
    expect(placement(0)).toEqual(['1', 'span 8', '1', 'span 10'])
    expect(placement(1)).toEqual(['9', 'span 4', '1', 'span 10'])
  })

  it('never draws an invalid specification', () => {
    const validation = { ...unavailableValidation(), status: 'invalid' as const, components: [] }
    const wrapper = mount(WorkspaceCanvas, { props: { spec: syntheticSpec, validation, catalog } })
    expect(wrapper.find('[data-testid="workspace-canvas"]').exists()).toBe(false)
    expect(wrapper.get('[role="alert"]').text()).toContain('invalid')
  })

  it('uses a registered renderer only when the backend reports the component available', () => {
    const validation = {
      ...unavailableValidation(),
      status: 'partial' as const,
      issues: [],
      components: [
        { instance_id: 'counts', status: 'available' as const, executable: true },
        { instance_id: 'table', status: 'available' as const, executable: true },
      ],
    }
    const spec = {
      ...syntheticSpec,
      data_requirements: { ...syntheticSpec.data_requirements, coverage_policy: 'allow_partial' as const },
    }
    const wrapper = mount(WorkspaceCanvas, {
      props: { spec, validation, catalog, renderers: new Map([['chart.distribution', Probe]]) },
    })
    const [counts, table] = wrapper.findAll('[data-instance-id]')
    expect(counts!.attributes('data-state')).toBe('available')
    expect(counts!.text()).toContain('probe-rendered')
    expect(table!.attributes('data-state')).toBe('renderer_missing')
    expect(table!.text()).not.toContain('probe-rendered')
  })

  it('blocks every available component when require_all policy fails', () => {
    const validation = {
      ...unavailableValidation(),
      status: 'unavailable' as const,
      components: [
        { instance_id: 'counts', status: 'available' as const, executable: false },
        { instance_id: 'table', status: 'unavailable' as const, executable: false },
      ],
    }
    const wrapper = mount(WorkspaceCanvas, {
      props: { spec: syntheticSpec, validation, catalog, renderers: new Map([['chart.distribution', Probe]]) },
    })
    const [counts] = wrapper.findAll('[data-instance-id]')
    expect(counts!.attributes('data-state')).toBe('blocked_by_policy')
    expect(counts!.text()).toContain('workspace policy')
    expect(wrapper.text()).not.toContain('probe-rendered')
  })

  it('executes only the available component under allow_partial policy', () => {
    const spec = {
      ...syntheticSpec,
      data_requirements: { ...syntheticSpec.data_requirements, coverage_policy: 'allow_partial' as const },
    }
    const validation = {
      ...unavailableValidation(),
      status: 'partial' as const,
      components: [
        { instance_id: 'counts', status: 'available' as const, executable: true },
        { instance_id: 'table', status: 'unavailable' as const, executable: false },
      ],
    }
    const wrapper = mount(WorkspaceCanvas, {
      props: { spec, validation, catalog, renderers: new Map([['chart.distribution', Probe]]) },
    })
    const [counts, table] = wrapper.findAll('[data-instance-id]')
    expect(counts!.attributes('data-state')).toBe('available')
    expect(counts!.text()).toContain('probe-rendered')
    expect(table!.attributes('data-state')).toBe('unavailable')
    expect(table!.text()).not.toContain('probe-rendered')
  })
})
