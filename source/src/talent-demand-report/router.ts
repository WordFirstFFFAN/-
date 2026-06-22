import { createRouter, createWebHistory } from 'vue-router'

const reportPath = '/admin/drone_data_platform_talent_demand_report'
const reportSelectPath = '/admin/drone_data_platform_talent_demand_select'
const scriptDashboardPath = '/admin/script-dashboard'
const scriptOutputPath = '/script-output'
const majorComparePath = '/admin/drone_data_platform_major_compare'

const router = createRouter({
    history: createWebHistory(import.meta.env.BASE_URL),
    routes: [
        {
            path: '/',
            name: 'home',
            component: () => import('@/app/views/drone_data_platform/home/HomePortal.vue'),
            meta: {
                title: '无人机专业大数据平台',
                view: 'drone_data_platform/home/HomePortal',
                layout: 'fullscreen'
            }
        },
        {
            path: '/admin/drone_data_platform',
            name: 'drone_data_platform_home',
            component: () => import('@/app/views/drone_data_platform/home/HomePortal.vue'),
            meta: {
                title: '无人机专业大数据平台',
                view: 'drone_data_platform/home/HomePortal',
                layout: 'fullscreen'
            }
        },
        {
            path: '/admin',
            name: 'admin_home',
            component: () => import('@/app/views/drone_data_platform/home/HomePortal.vue'),
            meta: {
                title: '无人机专业大数据平台',
                view: 'drone_data_platform/home/HomePortal',
                layout: 'fullscreen'
            }
        },
        {
            path: reportSelectPath,
            name: 'TalentDemandSelect',
            component: () => import('@/app/views/drone_data_platform/talent_demand_select.vue'),
            meta: {
                title: '人才需求调研报告参数选择',
                view: 'drone_data_platform/talent_demand_select'
            }
        },
        {
            path: reportPath,
            name: 'TalentDemandReport',
            component: () => import('@/app/views/drone_data_platform/talent_demand_report.vue'),
            meta: {
                title: '无人机应用技术专业人才需求调研报告',
                view: 'drone_data_platform/talent_demand_report'
            }
        },
        {
            path: majorComparePath,
            name: 'SchoolCompare',
            component: () => import('@/app/views/drone_data_platform/major_compare/SchoolCompareReact.vue'),
            meta: {
                title: '专业对比页面',
                view: 'drone_data_platform/major_compare/SchoolCompareReact',
                layout: 'fullscreen'
            }
        },
        {
            path: '/proto',
            name: 'proto',
            redirect: reportPath
        },
        {
            path: scriptDashboardPath,
            name: 'script_dashboard',
            component: () => import('@/app/views/admin/ScriptDashboard.vue'),
            meta: {
                title: '脚本服务后台',
                view: 'admin/ScriptDashboard'
            }
        },
        {
            path: scriptOutputPath,
            name: 'script_output',
            component: () => import('@/app/views/admin/ScriptOutput.vue'),
            meta: {
                title: '脚本产出内容',
                view: 'admin/ScriptOutput'
            }
        },
        {
            path: '/:pathMatch(.*)*',
            redirect: '/'
        }
    ]
})

export default router
