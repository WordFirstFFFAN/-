import { createApp } from 'vue'
import router from './router'
import App from './App.vue'
import './styles.scss'

if (window.location.pathname.endsWith('/talent-demand-report.html') && window.location.hash.startsWith('#/')) {
    window.history.replaceState(null, '', window.location.hash.slice(1));
}

createApp(App).use(router).mount('#app')
