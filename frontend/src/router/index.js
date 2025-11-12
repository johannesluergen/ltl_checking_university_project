// src/router/index.js
import { createRouter, createWebHistory } from 'vue-router'

// Diese beiden Dateien legst du an unter: src/pages/UploadView.vue & src/pages/MainView.vue
import UploadView from '@/views/UploadView.vue'
import MainView from '@/views/MainView.vue'
import MapColumnsView from '@/views/MapColumnsView.vue'
import VisualizeView from '@/views/VisualizeView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'upload', component: UploadView },
    { path: '/map', name: 'map', component: MapColumnsView },
    { path: '/app', name: 'app', component: MainView },
    { path: '/visualize', name: 'visualize', component: VisualizeView },
    { path: '/:pathMatch(.*)*', redirect: '/' }, // Fallback
  ],
  scrollBehavior() {
    return { top: 0 }
  },
})

export default router
