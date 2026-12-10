import type { ValidationStatus } from '@/api/client'

export type Tone = 'success' | 'warning' | 'error' | 'info' | 'neutral'

export interface StatusPresentation {
  tone: Tone
  label: string
}

export const validationPresentation: Record<ValidationStatus, StatusPresentation> = {
  ready: { tone: 'success', label: 'Ready' },
  partial: { tone: 'warning', label: 'Partially available' },
  unavailable: { tone: 'info', label: 'Valid · capabilities unavailable' },
  invalid: { tone: 'error', label: 'Invalid configuration' },
}

export const availabilityPresentation: Record<string, StatusPresentation> = {
  available: { tone: 'success', label: 'Available' },
  unavailable: { tone: 'neutral', label: 'Unavailable' },
  unverified: { tone: 'warning', label: 'Unverified' },
  unsupported: { tone: 'error', label: 'Unsupported' },
}

export const gameNames: Record<string, string> = {
  lol: 'League of Legends',
  valorant: 'VALORANT',
}
