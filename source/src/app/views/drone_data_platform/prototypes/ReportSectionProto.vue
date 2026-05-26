<template>
  <main class="report-section-proto">
    <section class="purpose-section">
      <p class="section-index">1.1.3</p>
      <h1>3. 调研目的</h1>
      <p>
        为精准对接低空经济这一战略性新兴产业对无人机技术技能人才的迫切需求，本专业项目组围绕无人机应用技术专业设置与建设开展专题调研。据悉，截至2026年，我国无人机操控员人才缺口高达100万，装调检修工缺口达350万，累计缺口已突破450万。项目组拟通过深入行业企业实地走访与问卷调研，全面摸清无人机产业一线对飞行操控、装调检修、装配测试、数据处理等典型岗位的能力要求与用人标准，着力解决当前人才培养中普遍存在的“供给侧与需求侧错位”问题。同时，项目组将系统梳理区域低空经济产业发展规划及人才供需数据，为精准拟定本专业人才培养目标、科学构建课程体系与实习实训办学条件提供翔实的数据支撑与决策依据，从而有效服务陕西省及周边地区低空经济产业发展对高技能人才的紧迫需求。
      
      </p>
    </section>

    <section class="map-section" aria-label="1.1.2 区域背景 SVG 地图">
      <ShaanxiMapProto />
    </section>
  </main>
</template>

<script setup lang="ts">
import ShaanxiMapProto from './ShaanxiMapProto.vue'
</script>

<style scoped>
.report-section-proto {
  min-height: 100vh;
  padding: 54px 40px 64px 72px;
  color: #eaf6ff;
  background:
    radial-gradient(circle at 72% 18%, rgba(47, 154, 255, 0.16), transparent 30%),
    linear-gradient(135deg, #07152f 0%, #09224a 48%, #041126 100%);
  font-family: Inter, "PingFang SC", "Microsoft YaHei", sans-serif;
}

.purpose-section {
  max-width: 1080px;
  margin: 0 0 34px;
}

.section-index {
  margin: 0 0 10px;
  color: #75d7ff;
  font-size: 13px;
  font-weight: 800;
  letter-spacing: 0.12em;
}

.purpose-section h1 {
  margin: 0;
  color: #f7fbff;
  font-size: clamp(28px, 3vw, 42px);
  line-height: 1.18;
  letter-spacing: -0.03em;
}

.purpose-section p:not(.section-index) {
  max-width: 1040px;
  margin: 18px 0 0;
  color: rgba(234, 246, 255, 0.82);
  font-size: 18px;
  line-height: 2;
  text-align: justify;
}

.map-section {
  max-width: 1180px;
  margin: 0;
}

.map-section :deep(.shaanxi-map-proto) {
  min-height: auto;
  padding: 0;
  background: transparent;
}

.map-section :deep(.map-shell) {
  grid-template-columns: 1fr;
  gap: 24px;
  min-height: auto;
  margin: 0;
}

.map-section :deep(.summary) {
  max-width: 720px;
}

.map-section :deep(.map-stage) {
  width: 100%;
  min-height: 800px;
}

.map-section :deep(.map-svg) {
  display: block;
  width: min(100%, 760px);
  height: 800px;
  margin: 0 auto;
}

.map-section :deep(.city-strip) {
  margin: -20px 0 0;
}

@media (max-width: 980px) {
  .report-section-proto {
    padding: 28px 18px 42px;
  }

  .purpose-section p:not(.section-index) {
    font-size: 16px;
    line-height: 1.85;
  }

  .map-section :deep(.map-stage) {
    min-height: 700px;
  }

  .map-section :deep(.map-svg) {
    height: 680px;
  }
}
</style>



