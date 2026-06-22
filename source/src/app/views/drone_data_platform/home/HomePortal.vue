<template>
    <main class="portal-home">
        <section class="hero" aria-labelledby="portal-title">
            <p class="eyebrow">无人机专业大数据平台</p>
            <h1 id="portal-title">平台首页</h1>
            <p class="summary">进入脚本后台管理、查看人才需求调研报告，或打开专业对比页面。</p>
        </section>

        <section class="entry-grid" aria-label="功能入口">
            <RouterLink
                v-for="entry in entries"
                :key="entry.title"
                class="entry-card"
                :to="entry.to"
                :style="{ '--accent': entry.accent, '--accent-soft': entry.soft }"
            >
                <span class="entry-icon" aria-hidden="true">{{ entry.icon }}</span>
                <div class="entry-content">
                    <p class="entry-kicker">{{ entry.kicker }}</p>
                    <h2>{{ entry.title }}</h2>
                    <p class="entry-desc">{{ entry.description }}</p>
                </div>
                <span class="entry-arrow" aria-hidden="true">→</span>
            </RouterLink>
        </section>
    </main>
</template>

<script setup lang="ts">
import { RouterLink } from 'vue-router'

const entries = [
    {
        title: '脚本后台管理',
        kicker: '后台入口',
        description: '查看服务状态、触发脚本任务，并检查最近日志。',
        to: '/admin/script-dashboard',
        icon: '⚙',
        accent: '#2563eb',
        soft: 'rgba(37, 99, 235, 0.12)'
    },
    {
        title: '无人机应用技术专业人才需求',
        kicker: '报告入口',
        description: '选择专业、地区和参数后生成人才需求调研报告。',
        to: '/admin/drone_data_platform_talent_demand_select',
        icon: '📘',
        accent: '#059669',
        soft: 'rgba(5, 150, 105, 0.12)'
    },
    {
        title: '专业对比页面',
        kicker: '对比入口',
        description: '按专业选择院校，对比专业建设、招生、师资、课程与成果数据。',
        to: '/admin/drone_data_platform_major_compare',
        icon: '↔',
        accent: '#7c3aed',
        soft: 'rgba(124, 58, 237, 0.12)'
    }
]
</script>

<style scoped>
.portal-home {
    min-height: 100vh;
    padding: 72px 32px;
    color: #0f172a;
    background:
        radial-gradient(circle at 16% 18%, rgba(37, 99, 235, 0.12), transparent 28%),
        radial-gradient(circle at 84% 22%, rgba(5, 150, 105, 0.12), transparent 26%),
        linear-gradient(180deg, #f8fbff 0%, #eef4fb 100%);
    font-family: "PingFang SC", "Microsoft YaHei", Arial, sans-serif;
}

.hero,
.entry-grid {
    width: min(1120px, 100%);
    margin: 0 auto;
}

.hero {
    margin-bottom: 28px;
}

.eyebrow {
    margin: 0 0 12px;
    color: #2563eb;
    font-size: 13px;
    font-weight: 900;
    letter-spacing: 0.18em;
    text-transform: uppercase;
}

h1 {
    margin: 0;
    color: #0f172a;
    font-size: clamp(34px, 4vw, 54px);
    font-weight: 900;
    line-height: 1.1;
    letter-spacing: 0;
}

.summary {
    max-width: 640px;
    margin: 14px 0 0;
    color: #475569;
    font-size: 16px;
    font-weight: 700;
    line-height: 1.7;
}

.entry-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 18px;
}

.entry-card {
    position: relative;
    display: grid;
    grid-template-columns: 56px minmax(0, 1fr) 24px;
    gap: 16px;
    align-items: center;
    min-height: 220px;
    padding: 28px;
    overflow: hidden;
    border: 1px solid #d7e3f3;
    border-radius: 12px;
    background:
        linear-gradient(160deg, var(--accent-soft), rgba(255, 255, 255, 0.98) 42%),
        #ffffff;
    color: inherit;
    text-decoration: none;
    box-shadow: 0 18px 40px rgba(15, 23, 42, 0.08);
    transition: transform 180ms ease, border-color 180ms ease, box-shadow 180ms ease;
}

.entry-card:hover,
.entry-card:focus-visible {
    border-color: color-mix(in srgb, var(--accent), white 22%);
    box-shadow: 0 22px 50px rgba(15, 23, 42, 0.12);
    outline: none;
    transform: translateY(-3px);
}

.entry-card::before {
    position: absolute;
    inset: auto 18px 18px auto;
    width: 88px;
    height: 88px;
    content: "";
    border-radius: 999px;
    background: var(--accent);
    filter: blur(44px);
    opacity: 0.18;
}

.entry-icon {
    display: grid;
    width: 56px;
    height: 56px;
    place-items: center;
    border-radius: 14px;
    background: var(--accent);
    color: #ffffff;
    font-size: 24px;
    font-weight: 900;
}

.entry-content {
    position: relative;
    z-index: 1;
    min-width: 0;
}

.entry-kicker {
    margin: 0 0 10px;
    color: var(--accent);
    font-size: 12px;
    font-weight: 900;
    letter-spacing: 0.16em;
    text-transform: uppercase;
}

.entry-content h2 {
    margin: 0;
    color: #0f172a;
    font-size: 28px;
    font-weight: 900;
    line-height: 1.2;
}

.entry-desc {
    margin: 12px 0 0;
    color: #475569;
    font-size: 15px;
    font-weight: 700;
    line-height: 1.7;
}

.entry-arrow {
    position: relative;
    z-index: 1;
    color: var(--accent);
    font-size: 24px;
    font-weight: 900;
    line-height: 1;
}

@media (max-width: 860px) {
    .portal-home {
        padding: 42px 18px;
    }

    .entry-grid {
        grid-template-columns: 1fr;
    }

    .entry-card {
        min-height: 190px;
        padding: 22px;
    }

    .entry-content h2 {
        font-size: 24px;
    }
}
</style>
