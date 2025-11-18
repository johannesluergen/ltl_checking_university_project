// src/router/index.js
import { createRouter, createWebHistory } from 'vue-router'

// Diese beiden Dateien legst du an unter: src/pages/UploadView.vue & src/pages/MainView.vue
import UploadView from '@/views/UploadView.vue'
import MainView from '@/views/MainView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'upload', component: UploadView },
    { path: '/app', name: 'app', component: MainView },
    { path: '/:pathMatch(.*)*', redirect: '/' }, // Fallback
  ],
  scrollBehavior() {
    return { top: 0 }
  },
})

export default router
