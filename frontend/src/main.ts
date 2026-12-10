import './style.css'

import { createPinia } from 'pinia'
import { createApp } from 'vue'

import { api } from '@/api/client'
import { apiKey } from '@/api/inject'
import App from '@/App.vue'
import { createAppRouter } from '@/router'

createApp(App).use(createPinia()).use(createAppRouter()).provide(apiKey, api).mount('#app')
