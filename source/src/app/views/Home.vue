<template>
    <main class="home-page">
        <section class="workspace-head" aria-labelledby="home-title">
            <p class="eyebrow">Talent Demand Report</p>
            <h1 id="home-title">报告工作台</h1>
            <p class="summary">选择一个入口继续查看原型、管理脚本，或检查脚本已经生成的内容。</p>
        </section>

        <section class="entry-grid" aria-label="页面入口">
            <RouterLink
                v-for="entry in entries"
                :key="entry.title"
                class="entry-card"
                :to="entry.to"
            >
                <span class="entry-icon" aria-hidden="true">{{ entry.icon }}</span>
                <span class="entry-text">
                    <strong>{{ entry.title }}</strong>
                    <small>{{ entry.description }}</small>
                </span>
                <span class="entry-arrow" aria-hidden="true">→</span>
            </RouterLink>
        </section>
    </main>
</template>

<script setup lang="ts">
import { RouterLink } from 'vue-router'

const entries = [
    {
        title: '假原型前端',
        description: '查看当前页面原型与交互效果。',
        to: '/proto',
        icon: 'P'
    },
    {
        title: '脚本管理页面',
        description: '查看服务状态、触发脚本与检查日志。',
        to: '/admin/script-dashboard',
        icon: 'S'
    },
    {
        title: '脚本产出内容',
        description: '查看脚本生成的政策段落、表格与输出文件。',
        to: '/script-output',
        icon: 'O'
    }
]
</script>

<style scoped>
.home-page {
    min-height: 100vh;
    padding: 72px 28px;
    background: #f6f8fb;
    color: #172033;
    font-family: "Microsoft YaHei", "PingFang SC", Arial, sans-serif;
}

.workspace-head,
.entry-grid {
    width: min(980px, 100%);
    margin: 0 auto;
}

.workspace-head {
    margin-bottom: 30px;
}

.eyebrow {
    margin: 0 0 10px;
    color: #3366cc;
    font-size: 13px;
    font-weight: 800;
    line-height: 1.4;
}

h1 {
    margin: 0;
    color: #111827;
    font-size: 40px;
    font-weight: 900;
    line-height: 1.2;
    letter-spacing: 0;
}

.summary {
    max-width: 560px;
    margin: 14px 0 0;
    color: #64748b;
    font-size: 16px;
    line-height: 1.7;
}

.entry-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 16px;
}

.entry-card {
    display: grid;
    grid-template-columns: 42px minmax(0, 1fr) 24px;
    align-items: center;
    gap: 14px;
    min-height: 132px;
    padding: 22px;
    border: 1px solid #dce4ef;
    border-radius: 8px;
    background: #ffffff;
    color: inherit;
    text-decoration: none;
    box-shadow: 0 10px 28px rgba(15, 23, 42, 0.05);
    transition: border-color 160ms ease, box-shadow 160ms ease, transform 160ms ease;
}

.entry-card:hover,
.entry-card:focus-visible {
    border-color: #8fb3ff;
    box-shadow: 0 16px 38px rgba(37, 99, 235, 0.12);
    outline: none;
    transform: translateY(-2px);
}

.entry-icon {
    display: grid;
    width: 42px;
    height: 42px;
    place-items: center;
    border-radius: 8px;
    background: #eaf1ff;
    color: #2458c9;
    font-size: 18px;
    font-weight: 900;
}

.entry-text {
    display: grid;
    gap: 8px;
    min-width: 0;
}

.entry-text strong {
    color: #111827;
    font-size: 19px;
    line-height: 1.35;
}

.entry-text small {
    color: #64748b;
    font-size: 14px;
    line-height: 1.55;
}

.entry-arrow {
    color: #3366cc;
    font-size: 22px;
    font-weight: 900;
    line-height: 1;
}

@media (max-width: 820px) {
    .home-page {
        padding: 42px 18px;
    }

    h1 {
        font-size: 32px;
    }

    .entry-grid {
        grid-template-columns: 1fr;
    }
}
</style>
