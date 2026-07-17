import { fileURLToPath, URL } from 'node:url'
import { resolve } from 'node:path'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import react from '@vitejs/plugin-react'

export default defineConfig({
    base: process.env.TALENT_REPORT_ASSET_BASE || '/',
    publicDir: false,
    server: {
        host: '0.0.0.0',
        historyApiFallback: true,
        proxy: {
            '/api': {
                target: 'http://127.0.0.1:8765',
                changeOrigin: true
            }
        }
    },
    plugins: [
        {
            name: 'talent-demand-report-history-fallback',
            configureServer(server) {
                server.middlewares.use((req, _res, next) => {
                    if (
                        req.url === '/admin' ||
                        req.url?.startsWith('/admin/drone_data_platform_talent_demand_report') ||
                        req.url?.startsWith('/admin/drone_data_platform_major_compare') ||
                        req.url?.startsWith('/admin/drone_data_platform') ||
                        req.url?.startsWith('/script-output')
                    ) {
                        req.url = '/talent-demand-report.html';
                    }
                    next();
                });
            }
        },
        vue(),
        react()
    ],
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
