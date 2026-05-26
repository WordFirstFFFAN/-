<template>
  <main class="home-proto">
    <section class="hero">
      <p class="eyebrow">Talent Demand Report · Navigation Prototype</p>
      <h1>无人机产业人才需求报告工作台</h1>
      <p class="subtitle">选择入口查看报告正文、地图原型或脚本后台，快速进入当前研发与内容生产流程。</p>
    </section>

    <section class="entry-grid" aria-label="功能入口">
      <a
        v-for="entry in entries"
        :key="entry.title"
        class="entry-card"
        :href="entry.href"
        :style="{ '--accent': entry.color, '--accent-soft': entry.softColor }"
      >
        <span class="icon" aria-hidden="true">{{ entry.icon }}</span>
        <div class="card-content">
          <p class="card-kicker">{{ entry.kicker }}</p>
          <h2>{{ entry.title }}</h2>
          <p>{{ entry.description }}</p>
        </div>
        <span class="enter-button">进入 <i>→</i></span>
      </a>
    </section>
  </main>
</template>

<script setup lang="ts">
const entries = [
  {
    title: '报告正文',
    kicker: '正式页面',
    description: '查看无人机产业人才需求报告完整正文与章节内容。',
    href: '/admin/drone_data_platform_talent_demand_report',
    icon: '📄',
    color: '#3b82f6',
    softColor: 'rgba(59, 130, 246, 0.18)',
  },
  {
    title: '原型预览',
    kicker: '地图模块',
    description: '预览陕西省 SVG 地图、产业分层与地市 tooltip 交互。',
    href: '/proto',
    icon: '🗺️',
    color: '#8b5cf6',
    softColor: 'rgba(139, 92, 246, 0.18)',
  },
  {
    title: '脚本后台',
    kicker: '内容生产',
    description: '进入政策内容生成、脚本执行状态与后台任务面板。',
    href: '/admin/script-dashboard',
    icon: '⚙️',
    color: '#22c55e',
    softColor: 'rgba(34, 197, 94, 0.18)',
  },
]
</script>

<style scoped>
.home-proto {
  min-height: 100vh;
  padding: 72px 48px;
  color: #eef6ff;
  background:
    radial-gradient(circle at 20% 18%, rgba(59, 130, 246, 0.26), transparent 30%),
    radial-gradient(circle at 78% 28%, rgba(139, 92, 246, 0.22), transparent 28%),
    radial-gradient(circle at 52% 92%, rgba(34, 197, 94, 0.14), transparent 34%),
    linear-gradient(135deg, #050b18 0%, #08162d 46%, #030712 100%);
  font-family: Inter, "PingFang SC", "Microsoft YaHei", sans-serif;
}

.hero {
  max-width: 1120px;
  margin: 0 auto 48px;
}

.eyebrow {
  margin: 0 0 18px;
  color: #8ddcff;
  font-size: 13px;
  font-weight: 800;
  letter-spacing: 0.18em;
  text-transform: uppercase;
}

h1 {
  max-width: 820px;
  margin: 0;
  font-size: clamp(42px, 6vw, 76px);
  line-height: 1.02;
  letter-spacing: -0.06em;
}

.subtitle {
  max-width: 640px;
  margin: 24px 0 0;
  color: rgba(238, 246, 255, 0.7);
  font-size: 18px;
  line-height: 1.8;
}

.entry-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 22px;
  max-width: 1120px;
  margin: 0 auto;
}

.entry-card {
  position: relative;
  display: flex;
  min-height: 310px;
  padding: 28px;
  overflow: hidden;
  border: 1px solid rgba(206, 232, 255, 0.14);
  border-radius: 30px;
  color: inherit;
  background:
    linear-gradient(160deg, var(--accent-soft), rgba(255, 255, 255, 0.045) 46%, rgba(255, 255, 255, 0.025)),
    rgba(255, 255, 255, 0.04);
  box-shadow: 0 24px 70px rgba(0, 0, 0, 0.34);
  text-decoration: none;
  transition: transform 220ms ease, border-color 220ms ease, box-shadow 220ms ease;
  animation: card-enter 520ms cubic-bezier(0.2, 0.9, 0.2, 1) both;
}

.entry-card:nth-child(2) {
  animation-delay: 80ms;
}

.entry-card:nth-child(3) {
  animation-delay: 160ms;
}

.entry-card::before {
  position: absolute;
  inset: -80px -60px auto auto;
  width: 180px;
  height: 180px;
  content: '';
  border-radius: 999px;
  background: var(--accent);
  filter: blur(42px);
  opacity: 0.34;
}

.entry-card:hover {
  border-color: color-mix(in srgb, var(--accent), white 20%);
  box-shadow: 0 28px 90px rgba(0, 0, 0, 0.44), 0 0 0 1px var(--accent-soft);
  transform: translateY(-8px);
}

.icon {
  position: absolute;
  top: 26px;
  right: 26px;
  display: grid;
  width: 58px;
  height: 58px;
  place-items: center;
  border: 1px solid rgba(255, 255, 255, 0.16);
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.08);
  font-size: 28px;
}

.card-content {
  position: relative;
  z-index: 1;
  align-self: flex-end;
  padding-right: 24px;
}

.card-kicker {
  margin: 0 0 12px;
  color: var(--accent);
  font-size: 13px;
  font-weight: 800;
  letter-spacing: 0.14em;
}

.entry-card h2 {
  margin: 0;
  font-size: 34px;
  letter-spacing: -0.04em;
}

.entry-card p:not(.card-kicker) {
  margin: 14px 0 0;
  color: rgba(238, 246, 255, 0.66);
  font-size: 15px;
  line-height: 1.7;
}

.enter-button {
  position: absolute;
  right: 26px;
  bottom: 26px;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  border-radius: 999px;
  color: #fff;
  background: var(--accent);
  font-size: 14px;
  font-weight: 800;
}

.enter-button i {
  font-style: normal;
  transition: transform 180ms ease;
}

.entry-card:hover .enter-button i {
  transform: translateX(4px);
}

@keyframes card-enter {
  from {
    opacity: 0;
    transform: translateY(16px) scale(0.98);
  }

  to {
    opacity: 1;
    transform: translateY(0) scale(1);
  }
}

@media (max-width: 900px) {
  .home-proto {
    padding: 42px 18px;
  }

  .entry-grid {
    grid-template-columns: 1fr;
  }

  .entry-card {
    min-height: 240px;
  }
}
</style>
