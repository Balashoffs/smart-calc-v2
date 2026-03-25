import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

declare module 'vue-router' {
  interface RouteMeta {
    public?: boolean
  }
}

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', component: () => import('@/views/LoginView.vue'), meta: { public: true } },
    { path: '/sessions', component: () => import('@/views/SessionsView.vue') },
    { path: '/sessions/:id', component: () => import('@/views/SessionDetailView.vue') },
    { path: '/settings', component: () => import('@/views/SettingsView.vue') },
    { path: '/', redirect: '/sessions' },
  ],
})

router.beforeEach((to) => {
  const auth = useAuthStore()
  if (!to.meta.public && !auth.isAuthenticated) return '/login'
})

export default router
