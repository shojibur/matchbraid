<script setup lang="ts">
import { BookOpen, ClipboardList, FlaskConical, House, LayoutGrid, LibraryBig, Settings, Sparkles, SquarePen } from '@lucide/vue'
import { computed } from 'vue'

import { useConnectionStore } from '@/stores/connection'

import type { NavigationItem } from './navigation'
import SidebarNavigation from './SidebarNavigation.vue'
import StatusIndicator from './StatusIndicator.vue'

const connection = useConnectionStore()

// Only implemented routes are navigable; the rest of the roadmap is shown as planned.
const items: NavigationItem[] = [
  { label: 'Home', icon: House, to: '/' },
  { label: 'Braid Studio', icon: Sparkles, to: '/studio' },
  { label: 'Visual builder', icon: SquarePen, to: '/builder' },
  { label: 'Decision Drills', icon: ClipboardList, to: '/drills' },
  { label: 'Strategy Playbook', icon: LibraryBig, to: '/playbook' },
  { label: 'Prepare', icon: ClipboardList, to: '/prepare' },
  { label: 'Workspaces', icon: LayoutGrid },
  { label: 'Templates', icon: LibraryBig },
  { label: 'Evidence', icon: FlaskConical },
  { label: 'Playbook', icon: BookOpen },
  { label: 'Settings', icon: Settings },
]

const connectionStatus = {
  checking: { tone: 'neutral', label: 'Connecting to API' },
  online: { tone: 'success', label: 'API connected' },
  offline: { tone: 'error', label: 'API unreachable' },
} as const
const aiDisabled = computed(() => connection.system?.runtime_ai.status === 'disabled')
const modeBanner = computed(() =>
  connection.system?.data_mode === 'grid_metadata'
    ? {
        label: 'Metadata mode · owner-attested validated metadata only',
        testId: 'metadata-mode-banner',
      }
    : {
        label: 'Synthetic mode · development data only, no real GRID records',
        testId: 'synthetic-mode-banner',
      },
)
</script>

<template>
  <div class="flex min-h-screen bg-app text-text">
    <a
      href="#main-content"
      class="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-elevated focus:px-3 focus:py-2"
    >
      Skip to content
    </a>
    <aside class="flex w-60 shrink-0 flex-col gap-6 border-r bg-sidebar p-4">
      <div>
        <p class="text-lg font-semibold tracking-tight">
          Match<span class="text-brand-accent">Braid</span>
        </p>
        <p class="text-xs text-text-secondary">Build your advantage.</p>
      </div>
      <SidebarNavigation :items="items" />
    </aside>
    <div class="flex min-w-0 flex-1 flex-col">
      <div
        class="flex flex-wrap items-center gap-2 border-b bg-sidebar/60 px-6 py-2"
        role="region"
        aria-label="Runtime status"
        data-testid="runtime-status"
      >
        <StatusIndicator
          :tone="connection.system?.data_mode === 'grid_metadata' ? 'neutral' : 'warning'"
          :label="modeBanner.label"
          :data-testid="modeBanner.testId"
        />
        <StatusIndicator
          :tone="connectionStatus[connection.state].tone"
          :label="connectionStatus[connection.state].label"
        />
        <StatusIndicator v-if="aiDisabled" tone="neutral" label="Runtime AI disabled" />
      </div>
      <main id="main-content" class="flex-1 overflow-auto px-6 py-6" tabindex="-1">
        <slot />
      </main>
    </div>
  </div>
</template>
