/**
 * Vue Router — client-side routing.
 *
 * Routes match the original index.html page IDs so we keep a familiar
 * mental model (one URL per "page" in the sidebar).
 */
import { createRouter, createWebHashHistory } from 'vue-router'

import AgentChatView from './views/AgentChatView.vue'
import CollabView from './views/CollabView.vue'
import ProjectView from './views/ProjectView.vue'
import OrchestrateView from './views/OrchestrateView.vue'
import NotFoundView from './views/NotFoundView.vue'

const routes = [
  { path: '/', redirect: '/agent/glm' },
  { path: '/agent/:id', component: AgentChatView, props: true, meta: { type: 'agent' } },
  { path: '/collab', component: CollabView, meta: { type: 'collab' } },
  { path: '/project', component: ProjectView, meta: { type: 'project' } },
  { path: '/orchestrate', component: OrchestrateView, meta: { type: 'orchestrate' } },
  { path: '/:pathMatch(.*)*', component: NotFoundView, meta: { type: '404' } },
]

export const router = createRouter({
  history: createWebHashHistory(),
  routes,
  scrollBehavior() {
    return { top: 0 }
  },
})
