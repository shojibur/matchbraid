import { createRouter, createWebHistory, type RouterHistory } from 'vue-router'

import BuilderView from '@/views/BuilderView.vue'
import DrillsView from '@/views/DrillsView.vue'
import PlaybookView from '@/views/PlaybookView.vue'
import CommandCenterView from '@/views/CommandCenterView.vue'
import CoachBriefView from '@/views/CoachBriefView.vue'
import PreparationCenterView from '@/views/PreparationCenterView.vue'
import PreparationSessionView from '@/views/PreparationSessionView.vue'
import NotFoundView from '@/views/NotFoundView.vue'
import StudioView from '@/views/StudioView.vue'
import WorkspaceView from '@/views/WorkspaceView.vue'

// Only implemented, working routes are registered.
export function createAppRouter(history: RouterHistory = createWebHistory()) {
  return createRouter({
    history,
    routes: [
      { path: '/', name: 'home', component: CommandCenterView },
      { path: '/workspaces/:id', name: 'workspace', component: WorkspaceView, props: true },
      { path: '/studio', name: 'studio', component: StudioView },
      { path: '/builder', name: 'builder', component: BuilderView },
      { path: '/drills', name: 'drills', component: DrillsView },
      { path: '/playbook', name: 'playbook', component: PlaybookView },
      { path: '/builder/:id', name: 'builder-edit', component: BuilderView, props: true },
      { path: '/prepare', name: 'prepare', component: PreparationCenterView },
      { path: '/prepare/:id', name: 'preparation', component: PreparationSessionView, props: true },
      { path: '/prepare/:id/brief', name: 'preparation-brief', component: CoachBriefView, props: true },
      {
        path: '/prepare/:id/brief/present',
        name: 'preparation-brief-present',
        component: CoachBriefView,
        props: (route) => ({ id: route.params.id, readOnly: true }),
      },
      { path: '/:pathMatch(.*)*', name: 'not-found', component: NotFoundView },
    ],
  })
}
