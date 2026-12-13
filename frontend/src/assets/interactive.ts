const root = '/assets/matchbraid/interactive'

export const brandAssets = {
  logo: `${root}/brand/matchbraid-logo.png`,
  compact: `${root}/brand/matchbraid-compact.png`,
  icon: `${root}/brand/app-icon.png`,
  iconMono: `${root}/brand/app-icon-mono.png`,
} as const

export const moduleBanners = {
  commandCenter: `${root}/banners/command-center.webp`,
  fearlessDraft: `${root}/banners/fearless-draft.webp`,
  braidStudio: `${root}/banners/braid-studio.webp`,
  matchPreparation: `${root}/banners/match-preparation.webp`,
  decisionDrills: `${root}/banners/decision-drills.webp`,
  strategyPlaybook: `${root}/banners/strategy-playbook.webp`,
  coachBrief: `${root}/banners/coach-brief.webp`,
  valorantUtility: `${root}/banners/valorant-utility.webp`,
} as const

export const emptyStateArt = {
  workspaces: `${root}/empty-states/no-workspaces.webp`,
  findings: `${root}/empty-states/no-findings.webp`,
  drillResponses: `${root}/empty-states/no-drill-responses.webp`,
  strategies: `${root}/empty-states/no-strategies.webp`,
} as const

export const workflowBadges = {
  demo: `${root}/badges/workflow-1.png`,
  reviewed: `${root}/badges/workflow-2.png`,
  linked: `${root}/badges/workflow-3.png`,
} as const

const teamEmblems: Record<string, string> = {
  'syn-aurora': `${root}/teams/aurora.webp`,
  'syn-basalt': `${root}/teams/basalt.webp`,
  'Aurora (synthetic)': `${root}/teams/aurora.webp`,
  'Basalt (synthetic)': `${root}/teams/basalt.webp`,
  Aurora: `${root}/teams/aurora.webp`,
  Basalt: `${root}/teams/basalt.webp`,
}

const championPortraits: Record<string, string> = Object.fromEntries(
  Array.from({ length: 12 }, (_, index) => {
    const number = String(index + 1).padStart(2, '0')
    return [
      [`syn-ch-${number}`, `${root}/champions/champion-${number}.webp`],
      [`synthetic-fearless-${number}`, `${root}/champions/champion-${number}.webp`],
    ]
  }).flat(),
)

const agentPortraits: Record<string, string> = {
  'val-agent-kestrel': `${root}/agents/agent-01.webp`,
  'val-agent-lumen': `${root}/agents/agent-02.webp`,
  'val-agent-mako': `${root}/agents/agent-03.webp`,
  'val-agent-nix': `${root}/agents/agent-04.webp`,
  'val-agent-onyx': `${root}/agents/agent-05.webp`,
}

const roleIcons: Record<string, string> = {
  top: `${root}/roles/top.png`,
  jungle: `${root}/roles/jungle.png`,
  middle: `${root}/roles/middle.png`,
  bottom: `${root}/roles/bottom.png`,
  support: `${root}/roles/support.png`,
}

const draftFrames = {
  pick: `${root}/frames/draft-slot-1.png`,
  ban: `${root}/frames/draft-slot-2.png`,
  selected: `${root}/frames/draft-slot-3.png`,
  locked: `${root}/frames/draft-slot-4.png`,
} as const

export function teamEmblem(teamId: string): string | null {
  return teamEmblems[teamId] ?? null
}

export function championPortrait(championId: string): string | null {
  return championPortraits[championId] ?? null
}

export function agentPortrait(agentId: string): string | null {
  return agentPortraits[agentId] ?? null
}

export function roleIcon(role: string): string | null {
  return roleIcons[role] ?? null
}

export function draftFrame(state: keyof typeof draftFrames): string {
  return draftFrames[state]
}

export function initials(name: string): string {
  return (
    name
      .replace(/\s*\(synthetic\)\s*/g, '')
      .split(/\s+/)
      .map((part) => part[0])
      .join('')
      .slice(0, 2)
      .toUpperCase() || '?'
  )
}
