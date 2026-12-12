import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { describe, expect, it, vi } from 'vitest'
import { createMemoryHistory } from 'vue-router'

import type { SavedFinding } from '@/api/client'
import { apiKey } from '@/api/inject'
import { createAppRouter } from '@/router'
import CoachBriefView from '@/views/CoachBriefView.vue'

import {
  coachBriefFixture,
  preparationBackend,
  preparationSessionFixture,
  savedFindingFixture,
} from './support/fakeBackend'

const id = '4'.repeat(32)

function classifiedFindings(): SavedFinding[] {
  return [
    savedFindingFixture({
      finding_id: '1'.repeat(32),
      title: 'Synthetic observed event',
      classification: 'directly_observed_event',
      note: 'Observed note',
    }),
    savedFindingFixture({
      finding_id: '2'.repeat(32),
      title: 'Verified usage calculation',
      classification: 'verified_derived_calculation',
      note: 'Verified note',
    }),
    savedFindingFixture({
      finding_id: '3'.repeat(32),
      title: 'Rule validation finding',
      classification: 'deterministic_rule_validation',
      note: 'Rule note',
    }),
    savedFindingFixture({
      finding_id: '4'.repeat(32),
      title: 'Hypothetical branch',
      classification: 'hypothetical_scenario',
      note: 'Scenario note',
    }),
    savedFindingFixture({
      finding_id: '5'.repeat(32),
      title: 'Coach observation',
      classification: 'coach_authored_observation',
      note: 'Coach note',
    }),
    savedFindingFixture({
      finding_id: '6'.repeat(32),
      title: 'Alternative comparison',
      classification: 'hypothetical_scenario',
      kind: 'scenario_comparison',
      note: 'Comparison note',
    }),
  ]
}

async function mountBrief(fake: ReturnType<typeof preparationBackend>, readOnly = false) {
  const router = createAppRouter(createMemoryHistory())
  const path = readOnly ? `/prepare/${id}/brief/present` : `/prepare/${id}/brief`
  await router.push(path)
  const wrapper = mount(CoachBriefView, {
    props: { id, readOnly },
    global: { plugins: [createPinia(), router], provide: { [apiKey]: fake.api } },
    attachTo: document.body,
  })
  await flushPromises()
  return { wrapper, router }
}

describe('Coach Brief editor', () => {
  it('edits every section, reorders sections, saves explicitly, and reopens from the API', async () => {
    const fake = preparationBackend({
      sessions: [
        preparationSessionFixture({
          session_id: id,
          revision: 2,
          findings: classifiedFindings(),
          brief: coachBriefFixture(),
        }),
      ],
    })
    const { wrapper } = await mountBrief(fake)

    await wrapper.get('[data-testid="brief-title"]').setValue('Opponent game plan')
    await wrapper.get('[data-testid="brief-summary"]').setValue('Verified summary.')
    await wrapper.get('[data-testid="brief-tendencies"]').setValue('Early aggression.')
    await wrapper.get('[data-testid="brief-risks"]').setValue('Overextension risk.')
    await wrapper.get('[data-testid="brief-tactical-plans"]').setValue('Hold the second branch.')
    await wrapper.get('[data-testid="brief-training-priorities"]').setValue('Practice the first rotation.')

    await wrapper.get('[data-testid="observation-input"]').setValue('Track the early jungle path.')
    await wrapper.get('[data-testid="add-observation"]').trigger('click')
    await wrapper.get('[data-testid="discussion-input"]').setValue('Review side selection.')
    await wrapper.get('[data-testid="add-discussion"]').trigger('click')
    await wrapper.get('[data-testid="checklist-input"]').setValue('Confirm roster availability')
    await wrapper.get('[data-testid="add-checklist"]').trigger('click')
    await wrapper.get('[data-testid="question-input"]').setValue('Who starts game one?')
    await wrapper.get('[data-testid="add-question"]').trigger('click')

    await wrapper.get('[data-testid="order-up-findings"]').trigger('click')
    await wrapper.get('[data-testid="brief-save"]').trigger('click')
    await flushPromises()

    expect(wrapper.get('[data-testid="brief-saved"]').text()).toBe('Coach Brief saved as revision 3.')
    const put = fake.calls.find((call) => call.method === 'PUT' && call.url.endsWith('/brief'))!
    const body = (await put.clone().json()) as {
      expected_revision: number
      brief: ReturnType<typeof coachBriefFixture>
    }
    expect(body.expected_revision).toBe(2)
    expect(body.brief.title).toBe('Opponent game plan')
    expect(body.brief.summary).toBe('Verified summary.')
    expect(body.brief.opponent_tendencies).toBe('Early aggression.')
    expect(body.brief.risks).toBe('Overextension risk.')
    expect(body.brief.tactical_plans).toBe('Hold the second branch.')
    expect(body.brief.training_priorities).toBe('Practice the first rotation.')
    expect(body.brief.observations[0]).toMatchObject({ text: 'Track the early jungle path.' })
    expect(body.brief.discussion_points).toEqual(['Review side selection.'])
    expect(body.brief.checklist[0]).toMatchObject({ label: 'Confirm roster availability', done: false })
    expect(body.brief.outstanding_questions[0]).toMatchObject({ text: 'Who starts game one?', resolved: false })
    expect(body.brief.section_order[0]).toBe('findings')
    expect(body.brief.section_order).toHaveLength(7)
    wrapper.unmount()

    const reopened = await mountBrief(fake)
    expect((reopened.wrapper.get('[data-testid="brief-title"]').element as HTMLInputElement).value).toBe(
      'Opponent game plan',
    )
    const observation = reopened.wrapper.get('textarea[data-testid^="observation-text-"]')
    expect((observation.element as HTMLTextAreaElement).value).toBe('Track the early jungle path.')
    const checklist = reopened.wrapper.get('input[data-testid^="checklist-label-"]')
    expect((checklist.element as HTMLInputElement).value).toBe('Confirm roster availability')
    const question = reopened.wrapper.get('input[data-testid^="question-text-"]')
    expect((question.element as HTMLInputElement).value).toBe('Who starts game one?')
    reopened.wrapper.unmount()
  })

  it('groups findings by classification and renders read-only presentation with snapshots and print', async () => {
    const print = vi.spyOn(window, 'print').mockImplementation(() => {})
    const fake = preparationBackend({
      sessions: [
        preparationSessionFixture({
          session_id: id,
          findings: classifiedFindings(),
          brief: coachBriefFixture({
            title: 'Presentation brief',
            summary: 'Summary for staff.',
            observations: [
              {
                observation_id: 'observation-1',
                text: 'Coach-authored observation for staff.',
                created_at: '2026-01-01T00:00:00.000000Z',
              },
            ],
            checklist: [{ item_id: 'check-1', label: 'Review the draft branch', done: false }],
          }),
        }),
      ],
    })
    const { wrapper } = await mountBrief(fake, true)

    expect(wrapper.get('[data-testid="brief-presentation"]').text()).toContain('Presentation brief')
    expect(wrapper.find('[data-testid="brief-save"]').exists()).toBe(false)
    expect(wrapper.find('[data-testid="observation-input"]').exists()).toBe(false)
    expect(wrapper.find('[data-testid="checklist-input"]').exists()).toBe(false)
    expect(wrapper.text()).toContain('Synthetic observation')
    expect(wrapper.text()).toContain('Verified derived calculation')
    expect(wrapper.text()).toContain('Deterministic rule finding')
    expect(wrapper.text()).toContain('Hypothetical scenario')
    expect(wrapper.text()).toContain('Coach-authored note')
    expect(wrapper.text()).toContain('Coach-authored observation for staff.')
    expect(wrapper.text()).toContain('Review the draft branch')
    expect(wrapper.text()).toContain('Alternative comparison')
    expect(wrapper.findAll('[data-testid="finding-source-missing"]').length).toBeGreaterThan(0)
    expect(wrapper.get('[data-testid="brief-snapshot-11111111111111111111111111111111"]').text()).toContain(
      'observed_game_count',
    )

    await wrapper.get('[data-testid="print-brief"]').trigger('click')
    expect(print).toHaveBeenCalledOnce()
    wrapper.unmount()
  })
})
