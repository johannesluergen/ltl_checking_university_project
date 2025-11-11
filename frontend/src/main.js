import { createApp } from 'vue'
import App from './App.vue'
import router from './router'

import PrimeVue from 'primevue/config'
import Aura from '@primeuix/themes/aura'     
import 'primeicons/primeicons.css'           
import 'material-icons/iconfont/material-icons.css';

const app = createApp(App)

app.use(router)
app.use(PrimeVue, {
  theme: {
    preset: Aura,                 
    options: {
      prefix: 'p',
      darkModeSelector: 'system', 
      cssLayer: false
    }
  }
})

app.mount('#app')
