<template>
    <div ref="hostRef" class="school-compare-react-host"></div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import React from 'react'
import { createRoot, type Root } from 'react-dom/client'
import SchoolCompareApp from './school_compare_react/App'
import './school_compare_react/index.css'

const hostRef = ref<HTMLDivElement | null>(null)
let reactRoot: Root | null = null

onMounted(() => {
    if (!hostRef.value) return
    reactRoot = createRoot(hostRef.value)
    reactRoot.render(React.createElement(SchoolCompareApp))
})

onBeforeUnmount(() => {
    reactRoot?.unmount()
    reactRoot = null
})
</script>

<style scoped>
.school-compare-react-host {
    min-height: 100vh;
}
</style>
