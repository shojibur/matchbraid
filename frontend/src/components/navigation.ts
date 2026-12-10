import type { Component } from 'vue'

export interface NavigationItem {
  label: string
  icon: Component
  /** Route path for implemented destinations; planned destinations have no route. */
  to?: string
}
