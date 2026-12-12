import type { EvidenceClassification } from '@/api/client'
import type { Tone } from '@/components/status'

export interface ClassificationPresentation {
  /** Full label for a single evidence or finding record. */
  label: string
  /** Heading used when findings are grouped in a Coach Brief. */
  groupLabel: string
  tone: Tone
}

/**
 * One source of truth for evidence-class wording and tone. Synthetic observations, verified
 * calculations, deterministic rules, hypothetical scenarios, and coach-authored notes stay
 * deliberately distinct wherever they appear.
 */
export const classificationPresentation: Record<EvidenceClassification, ClassificationPresentation> = {
  directly_observed_event: {
    label: 'Directly observed event',
    groupLabel: 'Synthetic observation',
    tone: 'info',
  },
  verified_derived_calculation: {
    label: 'Verified derived calculation',
    groupLabel: 'Verified derived calculation',
    tone: 'success',
  },
  historical_association: {
    label: 'Historical association',
    groupLabel: 'Historical association',
    tone: 'info',
  },
  deterministic_rule_validation: {
    label: 'Deterministic rule finding',
    groupLabel: 'Deterministic rule finding',
    tone: 'info',
  },
  coach_authored_observation: {
    label: 'Coach-authored note',
    groupLabel: 'Coach-authored note',
    tone: 'neutral',
  },
  ai_generated_interpretation: {
    label: 'AI-generated interpretation',
    groupLabel: 'AI-generated interpretation',
    tone: 'warning',
  },
  hypothetical_scenario: {
    label: 'Hypothetical scenario',
    groupLabel: 'Hypothetical scenario',
    tone: 'warning',
  },
  insufficient_evidence: {
    label: 'Insufficient evidence',
    groupLabel: 'Insufficient evidence',
    tone: 'warning',
  },
}

/** Stable display order for grouped findings. */
export const classificationOrder: EvidenceClassification[] = [
  'directly_observed_event',
  'verified_derived_calculation',
  'deterministic_rule_validation',
  'hypothetical_scenario',
  'coach_authored_observation',
  'historical_association',
  'ai_generated_interpretation',
  'insufficient_evidence',
]

const fallback: ClassificationPresentation = {
  label: 'Unclassified evidence',
  groupLabel: 'Unclassified evidence',
  tone: 'neutral',
}

export function classificationFor(value: string): ClassificationPresentation {
  return classificationPresentation[value as EvidenceClassification] ?? { ...fallback, label: value, groupLabel: value }
}

export function classificationLabel(value: string): string {
  return classificationFor(value).label
}

export function classificationGroupLabel(value: string): string {
  return classificationFor(value).groupLabel
}

export function classificationTone(value: string): Tone {
  return classificationFor(value).tone
}