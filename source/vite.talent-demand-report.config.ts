import { fileURLToPath, URL } from 'node:url'
import { resolve } from 'node:path'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
    base: '/',
    publicDir: false,
    server: {
        host: '0.0.0.0',
        historyApiFallback: true
    },
    plugins: [vue()],
    resolve: {
        alias: {
            '@': fileURLToPath(new URL('./src', import.meta.url))
        }
    },
    build: {
        outDir: '../dist/dist-talent-demand-report',
        emptyOutDir: true,
        rollupOptions: {
            input: {
                index: resolve(__dirname, 'talent-demand-report.html')
            }
        }
    }
})
