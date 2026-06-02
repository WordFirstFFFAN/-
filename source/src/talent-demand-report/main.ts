import { createApp } from 'vue'
import router from './router'
import App from './App.vue'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import './styles.scss'

if (window.location.pathname.endsWith('/talent-demand-report.html') && window.location.hash.startsWith('#/')) {
    window.history.replaceState(null, '', window.location.hash.slice(1));
}

createApp(App).use(router).use(ElementPlus).mount('#app')
