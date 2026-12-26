<script setup lang="ts">
import { ClipboardList, House, LibraryBig, Sparkles, SquarePen, Target } from '@lucide/vue'
import { computed, ref } from 'vue'

import { useConnectionStore } from '@/stores/connection'
import { useUiStore } from '@/stores/ui'

import { brandAssets, workflowBadges } from '@/assets/interactive'
import type { NavigationItem } from './navigation'
import SidebarNavigation from './SidebarNavigation.vue'
import StatusIndicator from './StatusIndicator.vue'

const connection = useConnectionStore()
const ui = useUiStore()
const sidebarCollapsed = ref(false)

const items: NavigationItem[] = [
  { label: 'Home', icon: House, to: '/' },
  { label: 'Braid Studio', icon: Sparkles, to: '/studio' },
  { label: 'Visual builder', icon: SquarePen, to: '/builder' },
  { label: 'Decision Drills', icon: Target, to: '/drills' },
  { label: 'Strategy Playbook', icon: LibraryBig, to: '/playbook' },
  { label: 'Prepare', icon: ClipboardList, to: '/prepare' },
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
        label: 'Validated metadata · owner-attested source',
        testId: 'metadata-mode-banner',
      }
    : {
        label: 'Demonstration data · no real GRID records',
        testId: 'synthetic-mode-banner',
      },
)
</script>

<template>
  <div :data-game="ui.selectedGame" class="flex min-h-screen flex-col bg-app text-text lg:flex-row">
    <a
      href="#main-content"
      class="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-elevated focus:px-3 focus:py-2"
    >
      Skip to content
    </a>
    <aside
      class="flex w-full shrink-0 flex-col gap-6 border-b bg-sidebar p-4 transition-[width] duration-200 lg:border-b-0 lg:border-r"
      :class="sidebarCollapsed ? 'lg:w-20' : 'lg:w-60'"
    >
      <div class="flex flex-col gap-1" :class="sidebarCollapsed ? 'lg:items-center' : ''">
        <img
          :src="sidebarCollapsed ? brandAssets.icon : brandAssets.compact"
          :alt="sidebarCollapsed ? 'MatchBraid app icon' : 'MatchBraid'"
          class="h-8 w-auto max-w-full object-contain self-start"
          :class="sidebarCollapsed ? 'lg:self-center' : ''"
        />
        <p v-if="!sidebarCollapsed" class="text-xs text-text-secondary">Build your advantage.</p>
      </div>
      <SidebarNavigation :items="items" :collapsed="sidebarCollapsed" />
      <button
        type="button"
        class="mt-auto hidden rounded-md border px-2 py-1 text-xs text-text-secondary hover:bg-elevated hover:text-text lg:inline-flex"
        :class="sidebarCollapsed ? 'justify-center' : 'justify-between'"
        :aria-label="sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'"
        :aria-expanded="!sidebarCollapsed"
        data-testid="sidebar-toggle"
        @click="sidebarCollapsed = !sidebarCollapsed"
      >
        <span :class="sidebarCollapsed ? 'hidden' : ''">Collapse</span>
        <span aria-hidden="true">{{ sidebarCollapsed ? '»' : '«' }}</span>
      </button>
    </aside>
    <div class="flex min-w-0 flex-1 flex-col">
      <div
        class="flex flex-wrap items-center gap-2 border-b bg-sidebar/60 px-6 py-2"
        role="region"
        aria-label="Runtime status"
        data-testid="runtime-status"
      >
        <img
          v-if="connection.system?.data_mode === 'synthetic'"
          :src="workflowBadges.demo"
          alt=""
          aria-hidden="true"
          class="size-6 object-contain"
        />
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
        <div
          class="ml-auto inline-flex items-center rounded-md border bg-elevated/70 p-0.5 text-xs"
          role="group"
          aria-label="Active game"
          data-testid="global-game-switcher"
        >
          <button
            type="button"
            class="rounded px-2.5 py-1 font-medium transition-colors"
            :class="ui.selectedGame === 'lol' ? 'bg-primary text-primary-foreground' : 'text-text-secondary hover:text-text'"
            :aria-pressed="ui.selectedGame === 'lol'"
            data-testid="global-game-lol"
            @click="ui.selectGame('lol')"
          >
            League of Legends
          </button>
          <button
            type="button"
            class="rounded px-2.5 py-1 font-medium transition-colors"
            :class="ui.selectedGame === 'valorant' ? 'bg-primary text-primary-foreground' : 'text-text-secondary hover:text-text'"
            :aria-pressed="ui.selectedGame === 'valorant'"
            data-testid="global-game-valorant"
            @click="ui.selectGame('valorant')"
          >
            VALORANT
          </button>
        </div>
      </div>
      <main id="main-content" class="flex-1 overflow-auto px-6 py-6" tabindex="-1">
        <slot />
      </main>
    </div>
  </div>
</template>
