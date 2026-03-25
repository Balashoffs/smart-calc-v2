import { createApp } from 'vue'
import { createPinia } from 'pinia'
import 'vuetify/styles'
import '@mdi/font/css/materialdesignicons.css'
import { createVuetify } from 'vuetify'
import * as components from 'vuetify/components'
import * as directives from 'vuetify/directives'
import App from './App.vue'
import router from './router'

const isDark = window.matchMedia('(prefers-color-scheme: dark)').matches

const vuetify = createVuetify({
  components,
  directives,
  icons: { defaultSet: 'mdi' },
  theme: {
    defaultTheme: isDark ? 'dark' : 'light',
    themes: {
      light: {
        colors: {
          primary: '#aa3bff',
          background: '#ffffff',
          surface: '#f4f3ec',
        },
      },
      dark: {
        colors: {
          primary: '#c084fc',
          background: '#16171d',
          surface: '#1f2028',
        },
      },
    },
  },
})

createApp(App).use(createPinia()).use(router).use(vuetify).mount('#app')
