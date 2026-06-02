<template>
    <div class="school-compare-page">
        <div class="school-compare-body">
            <aside class="compare-history" aria-label="对比历史">
                <div class="compare-history-title">
                    <button class="compare-history-back" type="button" aria-label="返回" @click="goBack">
                        <svg viewBox="0 0 24 24" width="22" height="22" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
                            <path d="M10 7L5 12L10 17" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" />
                            <path d="M5 12H14.5C17.5376 12 20 14.4624 20 17.5V19" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" />
                        </svg>
                    </button>
                    <span>对比历史</span>
                </div>
                <div
                    class="compare-history-body"
                    v-loading="compareHistoryLoading"
                    element-loading-text="加载中…"
                >
                    <div v-if="!compareHistoryLoading && !compareHistory.length" class="compare-history-empty">暂无对比历史</div>
                    <div v-else-if="compareHistory.length" class="compare-history-list">
                        <button
                            v-for="h in compareHistory"
                            :key="h.id"
                            type="button"
                            class="compare-history-item"
                            :class="{ active: activeHistoryId === h.id }"
                            @click="applyCompareHistory(h)"
                        >
                            <div class="compare-history-names">{{ h.compare_school || h.compare || '-' }}</div>
                            <div class="compare-history-time">{{ formatCompareTime(Number(h.update_time) || Number(h.create_time)) }}</div>
                        </button>
                    </div>
                </div>
            </aside>

            <div class="compare-panel">
            <div ref="compareGridRootRef" class="school-compare-panel-inner">
            <div class="school-compare-grid-wrap">
                <div class="school-compare-grid-head-fixed">
                    <div ref="compareTopScrollbarRef" class="school-compare-grid-scrollbar-top" aria-hidden="true">
                        <div ref="compareTopScrollbarInnerRef" class="school-compare-grid-scrollbar-top__inner"></div>
                    </div>
                    <div ref="compareHeadScrollRef" class="school-compare-grid-head-scroll" aria-hidden="true">
                        <div
                            class="school-compare-grid-sync"
                        >
                            <div
                                class="school-compare-grid-row school-compare-grid-row--head school-compare-grid-row--head-outer"
                                :style="schoolCompareGridRowStyle"
                            >
                            <div
                                class="school-compare-grid-cell school-compare-grid-cell--head-corner school-compare-grid-cell--sticky school-col-head-spacer school-col-head school-col-head--corner-white"
                                style="grid-column: span 2"
                            >
                                <div class="school-compare-major-select-wrap">
                                    <span v-if="majorOptionsLoading" class="school-compare-major-loading">加载中…</span>
                                    <el-select
                                        v-else-if="majorOptions.length"
                                        :model-value="majorSelectNum"
                                        class="school-compare-major-select"
                                        placeholder="选择专业"
                                        filterable
                                        :teleported="true"
                                        aria-label="选择专业"
                                        @change="handleMajorChange"
                                    >
                                        <el-option
                                            v-for="m in majorOptions"
                                            :key="`compare-major-${m.id}`"
                                            :label="majorOptionLabel(m)"
                                            :value="m.id"
                                        />
                                    </el-select>
                                    <span v-else class="school-compare-major-empty">暂无专业</span>
                                </div>
                            </div>
                            <div
                                v-for="slotIdx in SLOT_INDEXES"
                                :key="`compare-head-slot-${slotIdx}`"
                                class="school-compare-grid-cell school-compare-grid-cell--school school-col-head"
                                :class="{ 'school-col-head--slot2-compact': slotIdx === 2 && showSlot2CompactTrigger }"
                            >
                                <template v-if="schoolCompareRowsBySlot[slotIdx]">
                                    <div class="school-col-head__select-wrap">
                                        <el-select
                                            :model-value="slotSchoolIds[slotIdx] ?? undefined"
                                            :ref="(el: unknown) => setHeadSelectRef(slotIdx, el)"
                                            class="school-col-head__select school-col-head__select--empty"
                                            :class="{ 'school-col-head__select--active': !!selectMaskHiddenMap[slotIdx] }"
                                            placeholder=""
                                            filterable
                                            :teleported="true"
                                            @change="handleEmptySlotSchoolChange(slotIdx, $event)"
                                            @visible-change="(visible: boolean) => onHeadSelectVisibleChange(slotIdx, visible)"
                                        >
                                            <el-option
                                                v-for="s in schoolsSelectableForSlot(slotIdx)"
                                                :key="`filled-slot-opt-${slotIdx}-${s.id}`"
                                                :label="s.title || `院校${s.id}`"
                                                :value="Number(s.id)"
                                            />
                                        </el-select>
                                        <div
                                            v-if="!selectMaskHiddenMap[slotIdx]"
                                            class="school-col-head__select-mask"
                                            @click="activateHeadSelect(slotIdx)"
                                            @mouseenter="onSchoolSelectMaskMouseEnter"
                                            @mousemove="onSchoolSelectMaskMouseMove"
                                            @mouseleave="onSchoolSelectMaskMouseLeave"
                                        >
                                            <span class="school-col-head__select-mask-text">{{ headSelectMaskText(slotIdx) }}</span>
                                        </div>
                                    </div>
                                    <div class="school-col-head__switcher">
                                        <button
                                            type="button"
                                            class="school-col-head__swap"
                                            :class="{ 'school-col-head__swap--disabled': slotIdx === 0 }"
                                            :disabled="slotIdx === 0"
                                            aria-label="左移"
                                            @click="swapSlots(slotIdx, slotIdx - 1)"
                                        >
                                            ‹
                                        </button>
                                        <button
                                            type="button"
                                            class="school-col-head__change"
                                            :aria-expanded="openPickerSlot === slotIdx"
                                            @click="togglePicker(slotIdx)"
                                        >
                                            <span>换校</span>
                                            <span class="school-col-head__chev" aria-hidden="true">{{ openPickerSlot === slotIdx ? '˄' : '˅' }}</span>
                                        </button>
                                        <template v-if="slotIdx === 2">
                                            <button
                                                type="button"
                                                class="school-col-head__swap school-col-head__swap--remove"
                                                aria-label="移除第三所"
                                                @click="removeSlot2"
                                            >
                                                ×
                                            </button>
                                        </template>
                                        <button
                                            v-else
                                            type="button"
                                            class="school-col-head__swap"
                                            aria-label="右移"
                                            @click="swapSlots(slotIdx, slotIdx + 1)"
                                        >
                                            ›
                                        </button>
                                    </div>
                                    <div v-if="openPickerSlot === slotIdx" class="school-picker-pop" @mousedown.stop>
                                        <div class="school-picker-host" aria-label="按省市选择院校">
                                            <template v-if="pickerProvince === null">
                                                <div class="school-picker__section-label">选择省份</div>
                                                <div v-if="statsLoading" class="school-picker__empty">加载省份统计中…</div>
                                                <div v-else class="school-picker__province-layout">
                                                    <div class="school-picker__letter-col">
                                                        <button
                                                            v-for="letter in ALL_LETTERS"
                                                            :key="`pv-letter-${slotIdx}-${letter}`"
                                                            type="button"
                                                            class="school-picker__letter-btn"
                                                            :class="{
                                                                'school-picker__letter-btn--unavailable': !letterAvailable[letter],
                                                                'school-picker__letter-btn--active': letterFilter === letter
                                                            }"
                                                            :disabled="!letterAvailable[letter]"
                                                            @click="toggleLetterFilter(letter)"
                                                        >
                                                            {{ letter }}
                                                        </button>
                                                    </div>
                                                    <ul class="school-picker__list" role="listbox">
                                                        <li v-for="st in filteredProvinceStats" :key="`pv-st-${slotIdx}-${st.province}`">
                                                            <button type="button" class="school-picker__option" @click="enterProvinceFromStat(st)">
                                                                <span class="school-picker__option-name">{{ st.province }}</span>
                                                                <span class="school-picker__option-meta">{{ st.count }} 所</span>
                                                            </button>
                                                        </li>
                                                        <li v-if="!filteredProvinceStats.length" class="school-picker__empty">
                                                            {{ provinceStats.length ? '该字母暂无省份' : '暂无省份数据' }}
                                                        </li>
                                                    </ul>
                                                </div>
                                            </template>
                                            <template v-else-if="pickerCity === null">
                                                <div class="school-picker__breadcrumb">
                                                    <button type="button" class="school-picker__breadcrumb-item" @click="goPickerProvincesInUi">省份</button>
                                                    <span class="school-picker__breadcrumb-sep">›</span>
                                                    <span class="school-picker__breadcrumb-current">{{ pickerProvince }}</span>
                                                </div>
                                                <div v-if="provinceSchoolsLoading" class="school-picker__empty">加载院校列表中…</div>
                                                <ul v-else class="school-picker__list" role="listbox">
                                                    <li v-for="c in pickerCityRows" :key="`city-${slotIdx}-${c.city}`">
                                                        <button type="button" class="school-picker__option" @click="enterCity(c.city)">
                                                            <span class="school-picker__option-name">{{ c.city }}</span>
                                                            <span class="school-picker__option-meta">{{ c.count }} 所</span>
                                                        </button>
                                                    </li>
                                                </ul>
                                            </template>
                                            <template v-else>
                                                <div class="school-picker__breadcrumb">
                                                    <button type="button" class="school-picker__breadcrumb-item" @click="goPickerProvincesInUi">省份</button>
                                                    <span class="school-picker__breadcrumb-sep">›</span>
                                                    <template v-if="pickerIsMunicipality">
                                                        <span class="school-picker__breadcrumb-current">{{ pickerProvince }}</span>
                                                    </template>
                                                    <template v-else>
                                                        <button type="button" class="school-picker__breadcrumb-item" @click="goPickerProvinceOnly">
                                                            {{ pickerProvince }}
                                                        </button>
                                                        <span class="school-picker__breadcrumb-sep">›</span>
                                                        <span class="school-picker__breadcrumb-current">{{ pickerCity }}</span>
                                                    </template>
                                                </div>
                                                <ul class="school-picker__list" role="listbox">
                                                    <li v-for="s in schoolsInPickerCity" :key="`sch-${slotIdx}-${s.id}`">
                                                        <button
                                                            type="button"
                                                            class="school-picker__option"
                                                            :class="{ 'school-picker__option--taken': isSchoolTakenByOtherSlot(Number(s.id), slotIdx) }"
                                                            :disabled="isSchoolTakenByOtherSlot(Number(s.id), slotIdx)"
                                                            @click="pickSchoolFromPicker(s, slotIdx)"
                                                        >
                                                            <span class="school-picker__option-name">{{ s.title || `院校${s.id}` }}</span>
                                                            <span v-if="s.code" class="school-picker__option-meta">{{ s.code }}</span>
                                                        </button>
                                                    </li>
                                                    <li v-if="!schoolsInPickerCity.length" class="school-picker__empty">该城市暂无院校</li>
                                                </ul>
                                            </template>
                                        </div>
                                    </div>
                                </template>
                                <template v-else-if="slotIdx === 2 && showSlot2CompactTrigger">
                                    <button
                                        type="button"
                                        class="school-slot2-empty-trigger"
                                        aria-label="添加第三所院校"
                                        @click="expandSlot2AddPanel"
                                    >
                                        <span class="school-slot2-empty-trigger__text">暂无院校</span>
                                        <span class="school-slot2-empty-trigger__plus" aria-hidden="true">+</span>
                                    </button>
                                </template>
                                <template v-else>
                                    <div class="school-col-head__select-wrap">
                                        <el-select
                                            :model-value="undefined"
                                            :ref="(el: unknown) => setHeadSelectRef(slotIdx, el)"
                                            class="school-col-head__select school-col-head__select--empty"
                                            :class="{ 'school-col-head__select--active': !!selectMaskHiddenMap[slotIdx] }"
                                            placeholder=""
                                            filterable
                                            :teleported="true"
                                            @change="handleEmptySlotSchoolChange(slotIdx, $event)"
                                            @visible-change="(visible: boolean) => onHeadSelectVisibleChange(slotIdx, visible)"
                                        >
                                            <el-option
                                                v-for="s in schoolsSelectableForSlot(slotIdx)"
                                                :key="`empty-slot-opt-${slotIdx}-${s.id}`"
                                                :label="s.title || `院校${s.id}`"
                                                :value="Number(s.id)"
                                            />
                                        </el-select>
                                        <div
                                            v-if="!selectMaskHiddenMap[slotIdx]"
                                            class="school-col-head__select-mask"
                                            @click="activateHeadSelect(slotIdx)"
                                            @mouseenter="onSchoolSelectMaskMouseEnter"
                                            @mousemove="onSchoolSelectMaskMouseMove"
                                            @mouseleave="onSchoolSelectMaskMouseLeave"
                                        >
                                            <span class="school-col-head__select-mask-text">{{ headSelectMaskText(slotIdx) }}</span>
                                        </div>
                                    </div>
                                    <div class="school-col-head__switcher">
                                        <button
                                            type="button"
                                            class="school-col-head__swap school-col-head__swap--disabled"
                                            disabled
                                            aria-hidden="true"
                                        >
                                            ‹
                                        </button>
                                        <button
                                            type="button"
                                            class="school-col-head__change"
                                            :aria-expanded="openPickerSlot === slotIdx"
                                            @click="togglePicker(slotIdx)"
                                        >
                                            <span>选择院校</span>
                                            <span class="school-col-head__chev" aria-hidden="true">{{ openPickerSlot === slotIdx ? '˄' : '˅' }}</span>
                                        </button>
                                        <button
                                            v-if="slotIdx === 2"
                                            type="button"
                                            class="school-col-head__swap school-col-head__swap--remove"
                                            aria-label="移除第三所"
                                            @click="removeSlot2"
                                        >
                                            ×
                                        </button>
                                        <button
                                            v-else
                                            type="button"
                                            class="school-col-head__swap"
                                            aria-label="右移"
                                            @click="swapSlots(slotIdx, slotIdx + 1)"
                                        >
                                            ›
                                        </button>
                                    </div>
                                    <div v-if="openPickerSlot === slotIdx" class="school-picker-pop" @mousedown.stop>
                                        <div class="school-picker-host" aria-label="按省市选择院校">
                                            <template v-if="pickerProvince === null">
                                                <div class="school-picker__section-label">选择省份</div>
                                                <div v-if="statsLoading" class="school-picker__empty">加载省份统计中…</div>
                                                <div v-else class="school-picker__province-layout">
                                                    <div class="school-picker__letter-col">
                                                        <button
                                                            v-for="letter in ALL_LETTERS"
                                                            :key="`pv2-letter-${slotIdx}-${letter}`"
                                                            type="button"
                                                            class="school-picker__letter-btn"
                                                            :class="{
                                                                'school-picker__letter-btn--unavailable': !letterAvailable[letter],
                                                                'school-picker__letter-btn--active': letterFilter === letter
                                                            }"
                                                            :disabled="!letterAvailable[letter]"
                                                            @click="toggleLetterFilter(letter)"
                                                        >
                                                            {{ letter }}
                                                        </button>
                                                    </div>
                                                    <ul class="school-picker__list" role="listbox">
                                                        <li v-for="st in filteredProvinceStats" :key="`pv2-st-${slotIdx}-${st.province}`">
                                                            <button type="button" class="school-picker__option" @click="enterProvinceFromStat(st)">
                                                                <span class="school-picker__option-name">{{ st.province }}</span>
                                                                <span class="school-picker__option-meta">{{ st.count }} 所</span>
                                                            </button>
                                                        </li>
                                                        <li v-if="!filteredProvinceStats.length" class="school-picker__empty">
                                                            {{ provinceStats.length ? '该字母暂无省份' : '暂无省份数据' }}
                                                        </li>
                                                    </ul>
                                                </div>
                                            </template>
                                            <template v-else-if="pickerCity === null">
                                                <div class="school-picker__breadcrumb">
                                                    <button type="button" class="school-picker__breadcrumb-item" @click="goPickerProvincesInUi">省份</button>
                                                    <span class="school-picker__breadcrumb-sep">›</span>
                                                    <span class="school-picker__breadcrumb-current">{{ pickerProvince }}</span>
                                                </div>
                                                <div v-if="provinceSchoolsLoading" class="school-picker__empty">加载院校列表中…</div>
                                                <ul v-else class="school-picker__list" role="listbox">
                                                    <li v-for="c in pickerCityRows" :key="`city2-${slotIdx}-${c.city}`">
                                                        <button type="button" class="school-picker__option" @click="enterCity(c.city)">
                                                            <span class="school-picker__option-name">{{ c.city }}</span>
                                                            <span class="school-picker__option-meta">{{ c.count }} 所</span>
                                                        </button>
                                                    </li>
                                                </ul>
                                            </template>
                                            <template v-else>
                                                <div class="school-picker__breadcrumb">
                                                    <button type="button" class="school-picker__breadcrumb-item" @click="goPickerProvincesInUi">省份</button>
                                                    <span class="school-picker__breadcrumb-sep">›</span>
                                                    <template v-if="pickerIsMunicipality">
                                                        <span class="school-picker__breadcrumb-current">{{ pickerProvince }}</span>
                                                    </template>
                                                    <template v-else>
                                                        <button type="button" class="school-picker__breadcrumb-item" @click="goPickerProvinceOnly">
                                                            {{ pickerProvince }}
                                                        </button>
                                                        <span class="school-picker__breadcrumb-sep">›</span>
                                                        <span class="school-picker__breadcrumb-current">{{ pickerCity }}</span>
                                                    </template>
                                                </div>
                                                <ul class="school-picker__list" role="listbox">
                                                    <li v-for="s in schoolsInPickerCity" :key="`sch2-${slotIdx}-${s.id}`">
                                                        <button
                                                            type="button"
                                                            class="school-picker__option"
                                                            :class="{ 'school-picker__option--taken': isSchoolTakenByOtherSlot(Number(s.id), slotIdx) }"
                                                            :disabled="isSchoolTakenByOtherSlot(Number(s.id), slotIdx)"
                                                            @click="pickSchoolFromPicker(s, slotIdx)"
                                                        >
                                                            <span class="school-picker__option-name">{{ s.title || `院校${s.id}` }}</span>
                                                            <span v-if="s.code" class="school-picker__option-meta">{{ s.code }}</span>
                                                        </button>
                                                    </li>
                                                    <li v-if="!schoolsInPickerCity.length" class="school-picker__empty">该城市暂无院校</li>
                                                </ul>
                                            </template>
                                        </div>
                                    </div>
                                </template>
                            </div>
                            </div>
                        </div>
                    </div>
                </div>

                <div class="school-compare-grid-scroll-wrap">
                    <div
                        v-show="schoolCompareLoading"
                        class="school-compare-data-loading-overlay"
                        aria-busy="true"
                        aria-live="polite"
                    >
                        <el-icon class="is-loading school-compare-data-loading-overlay__icon" :size="42">
                            <Loading />
                        </el-icon>
                        <p class="school-compare-data-loading-overlay__text">加载对比数据…</p>
                    </div>
                    <div ref="compareGridScrollRef" class="school-compare-grid-scroll">
                    <div class="school-compare-grid-sync school-compare-grid-sync--data">
                        <div
                            v-show="filledSlotCount > 0"
                            class="school-compare-grid-table school-compare-grid-table--data"
                            :style="{ display: 'grid', ...schoolCompareGridRowStyle, gridAutoRows: 'minmax(min-content, auto)' }"
                        >
                        <template v-for="(section, secIdx) in schoolCompareGroupedSections" :key="`compare-sec-${secIdx}`">
                            <template v-for="(field, fi) in section.fields" :key="`compare-field-${secIdx}-${field.key}`">
                                <div
                                    v-if="fi === 0"
                                    class="school-compare-grid-cell school-compare-grid-cell--category-left school-compare-grid-cell--sticky"
                                    :style="{ gridRow: `span ${section.fields.length}` }"
                                >
                                    {{ section.title }}
                                </div>
                                <div class="school-compare-grid-cell school-compare-grid-cell--field school-compare-grid-cell--sticky school-compare-grid-cell--field-sub">
                                    {{ field.label }}
                                </div>
                                <div
                                    v-for="slotIdx in SLOT_INDEXES"
                                    :key="`compare-slot-${slotIdx}-${field.key}`"
                                    class="school-compare-grid-cell school-compare-grid-cell--value"
                                    :class="{ 'school-compare-grid-cell--value-slot2-compact': slotIdx === 2 && showSlot2CompactTrigger }"
                                >
                                    <template v-if="!schoolCompareRowsBySlot[slotIdx]">-</template>
                                    <template v-else-if="field.key === 'major_info'">
                                        <div v-if="!majorInfoRows(getSchoolCompareValue(schoolCompareRowsBySlot[slotIdx]!, field.key)).length">-</div>
                                        <div
                                            v-for="(m, mIdx) in majorInfoRows(getSchoolCompareValue(schoolCompareRowsBySlot[slotIdx]!, field.key)).slice(0, 5)"
                                            :key="`major-info-${slotIdx}-${mIdx}`"
                                            class="school-major-info-item"
                                        >
                                            <div>{{ m.major_name || '-' }} {{ m.major_code || '-' }} {{ m.major_category || '-' }}</div>
                                        </div>
                                        <button
                                            v-if="majorInfoRows(getSchoolCompareValue(schoolCompareRowsBySlot[slotIdx]!, field.key)).length > 5"
                                            type="button"
                                            class="school-major-more-btn"
                                            @click="openMajorInfoDialog(slotIdx, getSchoolCompareValue(schoolCompareRowsBySlot[slotIdx]!, field.key))"
                                        >
                                            更多 专业信息
                                        </button>
                                    </template>
                                    <template v-else>
                                        <span
                                            v-for="(seg, segIdx) in schoolCompareDisplaySegments(getSchoolCompareValue(schoolCompareRowsBySlot[slotIdx]!, field.key))"
                                            :key="`seg-${slotIdx}-${field.key}-${segIdx}`"
                                        >
                                            <span v-if="seg.type === 'text'">{{ seg.text }}</span>
                                            <button
                                                v-else
                                                type="button"
                                                class="school-source-bubble"
                                                :title="seg.source ? `来源：${seg.source}` : '查看来源'"
                                                @click="openSchoolSourceUrl(seg.url)"
                                            >
                                                ?
                                            </button>
                                        </span>
                                    </template>
                                </div>
                            </template>
                        </template>
                        </div>
                    </div>
                    </div>
                </div>
            </div>
            </div>
            </div>
        </div>
    </div>
    <div
        v-if="schoolSelectHint.visible"
        class="school-select-follow-hint"
        :style="{ left: `${schoolSelectHint.x}px`, top: `${schoolSelectHint.y}px` }"
    >
        点击搜索换校
    </div>
    <el-dialog
        v-model="majorInfoDialogVisible"
        width="760px"
        :title="majorInfoDialogTitle"
        append-to-body
    >
        <div v-if="!majorInfoDialogRows.length" class="school-major-dialog-empty">暂无专业信息</div>
        <div v-else class="school-major-dialog-list">
            <div
                v-for="(m, idx) in majorInfoDialogRows"
                :key="`major-dialog-${idx}`"
                class="school-major-dialog-item"
            >
                <span class="school-major-dialog-index">{{ idx + 1 }}.</span>
                <span>{{ m.major_name || '-' }} {{ m.major_code || '-' }} {{ m.major_category || '-' }}</span>
            </div>
        </div>
    </el-dialog>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Loading } from '@element-plus/icons-vue'
import { clawMajorSelect, type ClawMajorSelectRow } from '@/app/api/claw/major'
import {
    clawSchoolCompare,
    clawSchoolCompareHistoryList,
    clawSchoolCompareHistorySave,
    clawSchoolDistribution,
    type ClawSchoolCompareHistoryRow,
    type ClawSchoolManageRow,
    type ClawSchoolProvinceStat,
    type ClawSchoolRow
} from '@/app/api/claw/school'

const route = useRoute()
const router = useRouter()

/** 院校对比最多选择数量 */
const MAX_SCHOOL_COMPARE = 3

const majorId = ref<string>(String(route.query.majorId || '1'))
const majorOptions = ref<ClawMajorSelectRow[]>([])
const majorOptionsLoading = ref(true)
const province = ref<string>('')

const majorSelectNum = computed(() => {
    const n = Number(majorId.value || 0)
    return Number.isFinite(n) && n > 0 ? n : undefined
})

function majorOptionLabel (m: ClawMajorSelectRow): string {
    const code = String(m.code ?? '').trim()
    return code ? `${m.title} ${code}` : m.title
}

async function loadMajorOptions (): Promise<void> {
    majorOptionsLoading.value = true
    try {
        const res: any = await clawMajorSelect({ limit: 1000 })
        const list = (Array.isArray(res?.data) ? res.data : []) as ClawMajorSelectRow[]
        majorOptions.value = list
        const qid = String(route.query.majorId || '').trim()
        if (qid && list.some(m => String(m.id) === qid)) {
            majorId.value = qid
        } else if (list.length) {
            majorId.value = String(list[0].id)
            if (!qid) {
                router.replace({ path: route.path, query: { ...route.query, majorId: majorId.value } })
            }
        }
    } catch {
        majorOptions.value = []
    } finally {
        majorOptionsLoading.value = false
    }
}

/** 切换专业时合并请求，避免 reload 重入 */
let majorDependentReloadSerial = 0

function clearSelectedSchoolSlots (): void {
    cancelSlot2TrackAnim()
    slotSchoolIds.value = [null, null, null]
    schoolCompareRowsBySlot.value = [null, null, null]
    slot2ExpandedEmptyByUser.value = false
    slot2ShowCompactPlaceholder.value = true
    slot2ThirdTrackPx.value = null
    selectMaskHiddenMap.value = {}
    schoolSelectHint.value.visible = false
}

async function reloadMajorDependentData (): Promise<void> {
    const serial = ++majorDependentReloadSerial
    schoolCompareLoading.value = true
    try {
        clearSelectedSchoolSlots()
        letterFilter.value = null
        openPickerSlot.value = null

        const pUse = String(pickerProvince.value || province.value || '').trim()
        if (pUse) {
            const canon = canonicalProvinceFromStats(pUse)
            const apiPv = canon || pUse
            await loadProvinceStats()
            if (serial !== majorDependentReloadSerial) return
            await loadProvinceSchools(apiPv)
            if (serial !== majorDependentReloadSerial) return
            pickerProvince.value = apiPv
            applyMunicipalitySkipIfNeeded()
        } else {
            provinceSchoolList.value = []
            await loadProvinceStats()
            if (serial !== majorDependentReloadSerial) return
        }

        activeHistoryId.value = null
        await loadCompareHistory()
    } finally {
        if (serial === majorDependentReloadSerial) {
            schoolCompareLoading.value = false
        }
    }
}

async function applyMajorIdChange (next: string, opts?: { syncRoute?: boolean }): Promise<void> {
    const id = String(next || '').trim()
    if (!id || id === majorId.value) return
    schoolCompareLoading.value = true
    majorId.value = id
    if (opts?.syncRoute !== false && String(route.query.majorId || '') !== id) {
        await router.replace({ path: route.path, query: { ...route.query, majorId: id } })
    }
    await reloadMajorDependentData()
}

async function handleMajorChange (id: number): Promise<void> {
    const next = String(id || '').trim()
    if (!next || next === majorId.value) return
    schoolCompareLoading.value = true
    await applyMajorIdChange(next)
}

function goBack () {
    router.push({
        path: '/site/drone_data_platform',
        query: { ...route.query, view: 'major', majorId: majorId.value, ...(province.value ? { province: province.value } : {}) }
    })
}

/** 与 Desktop/SchoolCompare SchoolPickerPanel 一致的省份首字母索引 */
const PROVINCE_INITIAL: Record<string, string> = {
    安徽: 'A',
    澳门: 'A',
    北京: 'B',
    重庆: 'C',
    福建: 'F',
    甘肃: 'G',
    广东: 'G',
    广西: 'G',
    贵州: 'G',
    海南: 'H',
    河北: 'H',
    河南: 'H',
    黑龙江: 'H',
    湖北: 'H',
    湖南: 'H',
    吉林: 'J',
    江苏: 'J',
    江西: 'J',
    辽宁: 'L',
    内蒙古: 'N',
    宁夏: 'N',
    青海: 'Q',
    山东: 'S',
    山西: 'S',
    陕西: 'S',
    上海: 'S',
    四川: 'S',
    天津: 'T',
    台湾: 'T',
    西藏: 'X',
    新疆: 'X',
    香港: 'X',
    云南: 'Y',
    浙江: 'Z'
}

const ALL_LETTERS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split('')

const SLOT_INDEXES: number[] = [0, 1, 2]

const provinceStats = ref<ClawSchoolProvinceStat[]>([])
const statsLoading = ref(false)
const pickerProvince = ref<string | null>(null)
const pickerCity = ref<string | null>(null)
const letterFilter = ref<string | null>(null)
const provinceSchoolList = ref<ClawSchoolRow[]>([])
const provinceSchoolsLoading = ref(false)

const schoolList = ref<ClawSchoolRow[]>([])
/** 三列槽位：与表头学校 1 / 2 / 第三所一致 */
const slotSchoolIds = ref<(number | null)[]>([null, null, null])
const schoolCompareRowsBySlot = ref<(ClawSchoolManageRow | null)[]>([null, null, null])
const openPickerSlot = ref<number | null>(null)
/** 第三列空槽：显示 150px 虚线占位；展开后为完整选择区。列宽用 rAF 在 1s 内插值，避免 px↔fr 无法过渡 */
const slot2ShowCompactPlaceholder = ref(true)
const slot2ThirdTrackPx = ref<number | null>(null)
/** 用户已点开第三列空槽（展开动画结束后为 true），避免 watch(null→null) 误收回紧凑态 */
const slot2ExpandedEmptyByUser = ref(false)
let slot2TrackAnimFrame = 0
const compareGridRootRef = ref<HTMLElement | null>(null)
const compareGridScrollRef = ref<HTMLDivElement | null>(null)
const compareTopScrollbarRef = ref<HTMLDivElement | null>(null)
const compareTopScrollbarInnerRef = ref<HTMLDivElement | null>(null)
const compareHeadScrollRef = ref<HTMLDivElement | null>(null)
const schoolCompareLoading = ref(false)
const schoolSelectHint = ref({ visible: false, x: 0, y: 0 })
const selectMaskHiddenMap = ref<Record<number, boolean>>({})
const headSelectRefs = ref<Record<number, any>>({})
const majorInfoDialogVisible = ref(false)
const majorInfoDialogRows = ref<Array<{ major_name: string; major_code: string; major_category: string }>>([])
const majorInfoDialogTitle = ref('专业信息')

const compareHistory = ref<ClawSchoolCompareHistoryRow[]>([])
const compareHistoryLoading = ref(true)
const activeHistoryId = ref<number | null>(null)

const filledSlotCount = computed(() => slotSchoolIds.value.filter(id => id != null && id > 0).length)

function cleanProvinceName (p: string): string {
    return String(p || '')
        .trim()
        .replace(/省|市|自治区|特别行政区/g, '')
}

const sortedProvinceStats = computed(() => {
    const arr = [...(provinceStats.value || [])].filter(x => String(x?.province || '').trim())
    arr.sort((a, b) => String(a.province).localeCompare(String(b.province), 'zh'))
    return arr
})

const filteredProvinceStats = computed(() => {
    const letter = letterFilter.value
    if (!letter) return sortedProvinceStats.value
    return sortedProvinceStats.value.filter(st => (PROVINCE_INITIAL[String(st.province)] ?? '#') === letter)
})

const letterAvailable = computed(() => {
    const set = new Set(sortedProvinceStats.value.map(st => PROVINCE_INITIAL[String(st.province)] ?? '#'))
    const out: Record<string, boolean> = {}
    for (const L of ALL_LETTERS) out[L] = set.has(L)
    return out
})

/** 当前选中省下按城市聚合（来自 school/distribution?province=） */
const citySchoolMap = computed(() => {
    const map = new Map<string, ClawSchoolRow[]>()
    const pv = pickerProvince.value
    if (!pv) return map
    for (const s of provinceSchoolList.value || []) {
        const rawCity = String(s.city || '').trim()
        const city = rawCity || pv
        if (!map.has(city)) map.set(city, [])
        map.get(city)!.push(s)
    }
    return map
})

const pickerCityRows = computed(() => {
    const map = citySchoolMap.value
    const rows = [...map.entries()].map(([city, list]) => ({ city, count: list.length }))
    rows.sort((a, b) => a.city.localeCompare(b.city, 'zh'))
    return rows
})

const pickerIsMunicipality = computed(() => {
    if (!pickerProvince.value || !pickerCity.value) return false
    const p = pickerProvince.value
    const c = pickerCity.value
    return c === p || cleanProvinceName(c) === cleanProvinceName(p)
})

const schoolsInPickerCity = computed(() => {
    const c = pickerCity.value
    if (!c) return []
    return citySchoolMap.value.get(c) || []
})

function toggleLetterFilter (letter: string): void {
    if (!letterAvailable.value[letter]) return
    letterFilter.value = letterFilter.value === letter ? null : letter
}

function canonicalProvinceFromStats (input: string): string {
    const raw = String(input || '').trim()
    if (!raw) return ''
    for (const st of provinceStats.value || []) {
        const p = String(st.province || '').trim()
        if (!p) continue
        if (p === raw) return p
        if (cleanProvinceName(p) === cleanProvinceName(raw)) return p
    }
    return raw
}

function syncProvinceRoute (next: string): void {
    province.value = next
}

async function loadProvinceStats (): Promise<void> {
    statsLoading.value = true
    try {
        const res: any = await clawSchoolDistribution({
            major_id: Number(majorId.value || 0),
            page: 1,
            limit: 10000
        })
        const data = (res?.data || {}) as { list?: ClawSchoolRow[]; province_stats?: ClawSchoolProvinceStat[] }
        provinceStats.value = Array.isArray(data.province_stats) ? data.province_stats : []
        // 全国分布一次请求同时供头部院校下拉使用，避免再调 distribution
        schoolList.value = Array.isArray(data.list) ? data.list : []
    } catch {
        provinceStats.value = []
        schoolList.value = []
    } finally {
        statsLoading.value = false
    }
}

async function loadProvinceSchools (apiProvince: string): Promise<void> {
    const p = String(apiProvince || '').trim()
    if (!p) {
        provinceSchoolList.value = []
        schoolList.value = []
        return
    }
    provinceSchoolsLoading.value = true
    try {
        const res: any = await clawSchoolDistribution({
            major_id: Number(majorId.value || 0),
            page: 1,
            limit: 10000,
            province: p
        })
        const data = (res?.data || {}) as { list?: ClawSchoolRow[] }
        const list = Array.isArray(data.list) ? data.list : []
        provinceSchoolList.value = list
        schoolList.value = list
    } catch {
        provinceSchoolList.value = []
        schoolList.value = []
    } finally {
        provinceSchoolsLoading.value = false
    }
}

/** 头部空槽位下拉：优先复用已加载列表，避免重复请求 distribution */
async function loadSchoolSelectList (apiProvince: string): Promise<void> {
    const p = String(apiProvince || '').trim()
    if (p) {
        if (provinceSchoolList.value.length && (pickerProvince.value === p || province.value === p)) {
            schoolList.value = provinceSchoolList.value
            return
        }
    } else if (schoolList.value.length && provinceStats.value.length) {
        return
    }
    try {
        const res: any = await clawSchoolDistribution({
            major_id: Number(majorId.value || 0),
            page: 1,
            limit: 10000,
            ...(p ? { province: p } : {})
        })
        const data = (res?.data || {}) as { list?: ClawSchoolRow[] }
        schoolList.value = Array.isArray(data.list) ? data.list : []
    } catch {
        schoolList.value = []
    }
}

function applyMunicipalitySkipIfNeeded (): void {
    const rows = pickerCityRows.value
    if (rows.length !== 1) {
        pickerCity.value = null
        return
    }
    const only = rows[0].city
    const pv = pickerProvince.value || ''
    if (only === pv || cleanProvinceName(only) === cleanProvinceName(pv)) {
        pickerCity.value = only
    } else {
        pickerCity.value = null
    }
}

async function enterProvinceFromStat (st: ClawSchoolProvinceStat): Promise<void> {
    const p = String(st.province || '').trim()
    if (!p) return
    letterFilter.value = null
    await loadProvinceSchools(p)
    pickerProvince.value = p
    applyMunicipalitySkipIfNeeded()
    syncProvinceRoute(p)
}

/** 下拉内回到省份列表：不修改路由（与点选某省 enterProvinceFromStat 区分） */
function resetPickerToProvinces (): void {
    pickerProvince.value = null
    pickerCity.value = null
    letterFilter.value = null
    provinceSchoolList.value = []
}

function goPickerProvincesInUi (): void {
    resetPickerToProvinces()
}

function goPickerProvinceOnly (): void {
    pickerCity.value = null
}

function enterCity (city: string): void {
    pickerCity.value = city
}

function isSchoolTakenByOtherSlot (id: number, slotIndex: number): boolean {
    if (!Number.isFinite(id) || id <= 0) return false
    return slotSchoolIds.value.some((sid, i) => i !== slotIndex && sid === id)
}

/** 空槽位下拉：当前省份院校列表中，未被其它槽位占用的项 */
function schoolsSelectableForSlot (slotIndex: number): ClawSchoolRow[] {
    const current = Number(slotSchoolIds.value[slotIndex] || 0)
    return (schoolList.value || []).filter((s) => {
        const sid = Number(s.id)
        return Number.isFinite(sid) && sid > 0 && (sid === current || !isSchoolTakenByOtherSlot(sid, slotIndex))
    })
}

async function onEmptySlotSchoolSelect (slotIndex: number, schoolId: number | string | undefined): Promise<void> {
    const id = Number(schoolId)
    if (!Number.isFinite(id) || id <= 0) return
    const school = schoolsSelectableForSlot(slotIndex).find((s) => Number(s.id) === id)
    if (!school) return
    await pickSchoolFromPicker(school, slotIndex)
}

function handleEmptySlotSchoolChange (slotIndex: number, v: unknown): void {
    if (v === null || v === undefined) {
        onEmptySlotSchoolSelect(slotIndex, undefined).catch(() => {})
        return
    }
    onEmptySlotSchoolSelect(slotIndex, v as string | number).catch(() => {})
}

function setHeadSelectRef (slotIndex: number, el: unknown): void {
    if (!el) return
    headSelectRefs.value[slotIndex] = el
}

function headSelectMaskText (slotIndex: number): string {
    const row = schoolCompareRowsBySlot.value[slotIndex]
    const title = String(row?.title || '').trim()
    return title || '暂无院校'
}

function activateHeadSelect (slotIndex: number): void {
    selectMaskHiddenMap.value[slotIndex] = true
    schoolSelectHint.value.visible = false
    const hasSelectedSchool = Number(slotSchoolIds.value[slotIndex] || 0) > 0
    nextTick(() => {
        const comp = headSelectRefs.value[slotIndex] as any
        const host = comp?.$el as HTMLElement | undefined
        const wrapper = host?.querySelector('.el-select__wrapper') as HTMLElement | null
        if (wrapper) {
            wrapper.dispatchEvent(new MouseEvent('mousedown', { bubbles: true }))
            wrapper.click()
        }
        if (typeof comp?.focus === 'function') {
            comp.focus()
        }
        focusHeadSelectInput(slotIndex)
        if (hasSelectedSchool) {
            clearHeadSelectInput(slotIndex)
        }
    })
}

function onHeadSelectVisibleChange (slotIndex: number, visible: boolean): void {
    if (visible) {
        focusHeadSelectInput(slotIndex)
        return
    }
    if (!visible) {
        selectMaskHiddenMap.value[slotIndex] = false
        schoolSelectHint.value.visible = false
    }
}

function focusHeadSelectInput (slotIndex: number): void {
    // Element Plus 过滤输入框渲染可能延迟，做短周期重试确保聚焦
    let tries = 0
    const timer = window.setInterval(() => {
        tries += 1
        const comp = headSelectRefs.value[slotIndex] as any
        const host = comp?.$el as HTMLElement | undefined
        const input =
            (host?.querySelector('input.el-select__input') as HTMLInputElement | null) ||
            (document.querySelector('input.el-select__input:not([readonly])') as HTMLInputElement | null)
        if (input) {
            input.focus()
            const len = input.value?.length ?? 0
            try {
                input.setSelectionRange(len, len)
            } catch {
                // ignore
            }
            window.clearInterval(timer)
            return
        }
        if (tries >= 8) {
            window.clearInterval(timer)
        }
    }, 30)
}

function clearHeadSelectInput (slotIndex: number): void {
    // 仅清空筛选关键字，不清空已选中的院校 value
    setTimeout(() => {
        const comp = headSelectRefs.value[slotIndex] as any
        const host = comp?.$el as HTMLElement | undefined
        const input =
            (host?.querySelector('input.el-select__input') as HTMLInputElement | null) ||
            (document.querySelector('input.el-select__input:not([readonly])') as HTMLInputElement | null)
        if (!input) return
        input.value = ''
        input.dispatchEvent(new Event('input', { bubbles: true }))
    }, 0)
}

function onSchoolSelectMaskMouseEnter (): void {
    schoolSelectHint.value.visible = true
}

function onSchoolSelectMaskMouseMove (e: MouseEvent): void {
    schoolSelectHint.value.x = e.clientX + 14
    schoolSelectHint.value.y = e.clientY + 16
}

function onSchoolSelectMaskMouseLeave (): void {
    schoolSelectHint.value.visible = false
}

function togglePicker (slot: number): void {
    if (openPickerSlot.value === slot) {
        openPickerSlot.value = null
    } else {
        openPickerSlot.value = slot
        resetPickerToProvinces()
    }
}

function cancelSlot2TrackAnim (): void {
    if (slot2TrackAnimFrame) cancelAnimationFrame(slot2TrackAnimFrame)
    slot2TrackAnimFrame = 0
}

function easeInOutQuad (t: number): number {
    return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2
}

function measureCompareGridWidth (): number {
    const el = compareGridRootRef.value
    const w = el?.clientWidth
    if (!w) return 960
    return w
}

let syncingTopScrollbar = false
function syncTopScrollbarSize (): void {
    const main = compareGridScrollRef.value
    const top = compareTopScrollbarRef.value
    const inner = compareTopScrollbarInnerRef.value
    if (!main || !top || !inner) return
    const w = Math.max(0, main.scrollWidth || 0)
    inner.style.width = `${w}px`
    // 让顶部条与内容保持一致位置
    if (!syncingTopScrollbar) {
        syncingTopScrollbar = true
        top.scrollLeft = main.scrollLeft
        if (compareHeadScrollRef.value) compareHeadScrollRef.value.scrollLeft = main.scrollLeft
        syncingTopScrollbar = false
    }
}

function onTopScrollbarScroll (): void {
    if (syncingTopScrollbar) return
    const main = compareGridScrollRef.value
    const top = compareTopScrollbarRef.value
    const head = compareHeadScrollRef.value
    if (!main || !top) return
    syncingTopScrollbar = true
    main.scrollLeft = top.scrollLeft
    if (head) head.scrollLeft = top.scrollLeft
    syncingTopScrollbar = false
}

function onMainScrollSyncTop (): void {
    if (syncingTopScrollbar) return
    const main = compareGridScrollRef.value
    const top = compareTopScrollbarRef.value
    const head = compareHeadScrollRef.value
    if (!main || !top) return
    syncingTopScrollbar = true
    top.scrollLeft = main.scrollLeft
    if (head) head.scrollLeft = main.scrollLeft
    syncingTopScrollbar = false
}

/** 与三列均分 minmax(240px,1fr) 时第三列目标宽度接近 */
function schoolSlotThirdTargetPx (): number {
    const fixed = 116 + 168
    const W = measureCompareGridWidth()
    return Math.max(240, Math.floor((W - fixed) / 3))
}

function animateSlot2ThirdTrack (from: number, to: number, durationMs: number, onDone: () => void): void {
    cancelSlot2TrackAnim()
    const t0 = performance.now()
    const tick = (now: number): void => {
        const raw = Math.min(1, (now - t0) / durationMs)
        const p = easeInOutQuad(raw)
        slot2ThirdTrackPx.value = Math.round(from + (to - from) * p)
        if (raw < 1) {
            slot2TrackAnimFrame = requestAnimationFrame(tick)
        } else {
            slot2TrackAnimFrame = 0
            onDone()
        }
    }
    slot2TrackAnimFrame = requestAnimationFrame(tick)
}

function expandSlot2AddPanel (): void {
    cancelSlot2TrackAnim()
    slot2ExpandedEmptyByUser.value = false
    // 展开时：先展示“暂无院校 +”内容，待 1s 展宽完成后再切到“选择院校”内容
    slot2ShowCompactPlaceholder.value = true
    const from = 150
    const to = schoolSlotThirdTargetPx()
    slot2ThirdTrackPx.value = from
    animateSlot2ThirdTrack(from, to, 1000, () => {
        slot2ThirdTrackPx.value = null
        slot2ExpandedEmptyByUser.value = true
        slot2ShowCompactPlaceholder.value = false
    })
}

function measureSlot2HeadCellWidthPx (): number | null {
    const root = compareGridRootRef.value
    if (!root) return null
    const row = root.querySelector('.school-compare-grid-row--head-outer')
    if (!row) return null
    const cells = row.querySelectorAll('.school-compare-grid-cell--school')
    const el = cells.length >= 3 ? (cells[2] as HTMLElement) : null
    if (!el) return null
    const w = Math.round(el.getBoundingClientRect().width)
    return Number.isFinite(w) && w > 0 ? Math.max(150, w) : null
}

/** 第三槽未选院校且当前不是「暂无院校 +」紧凑态时，收起第三列；已收起或正在列宽动画则不处理 */
async function ensureSlot2CompactIfThirdSlotEmpty (): Promise<void> {
    const id3 = Number(slotSchoolIds.value[2] || 0)
    if (id3 > 0) return
    if (slot2ThirdTrackPx.value !== null) return
    if (!schoolCompareRowsBySlot.value[2] && slot2ShowCompactPlaceholder.value) return
    await nextTick()
    if (slot2ThirdTrackPx.value !== null) return
    runSlot2CollapseAnimation()
}

function runSlot2CollapseAnimation (): void {
    cancelSlot2TrackAnim()
    slot2ExpandedEmptyByUser.value = false
    // 收起时：先立刻切到“暂无院校 +”内容，再在 1s 内缩回 150px
    slot2ShowCompactPlaceholder.value = true
    const measured = measureSlot2HeadCellWidthPx()
    const from = measured ?? schoolSlotThirdTargetPx()
    const to = 150
    slot2ThirdTrackPx.value = from
    animateSlot2ThirdTrack(from, to, 1000, () => {
        slot2ThirdTrackPx.value = null
    })
}

async function pickSchoolFromPicker (s: ClawSchoolRow, slotIndex: number): Promise<void> {
    const id = Number(s.id)
    if (!Number.isFinite(id) || id <= 0) return
    if (isSchoolTakenByOtherSlot(id, slotIndex)) return
    const next = [...slotSchoolIds.value] as (number | null)[]
    next[slotIndex] = id
    slotSchoolIds.value = next
    openPickerSlot.value = null
    resetPickerToProvinces()
    await runSchoolCompareFromSlots({ saveHistory: true, refreshHistoryAfterCompare: true })
    await ensureSlot2CompactIfThirdSlotEmpty()
}

async function swapSlots (from: number, to: number): Promise<void> {
    if (from < 0 || from > 2 || to < 0 || to > 2) return
    const ids = [...slotSchoolIds.value] as (number | null)[]
    ;[ids[from], ids[to]] = [ids[to], ids[from]]
    slotSchoolIds.value = ids
    const nonNull = ids.filter((x): x is number => x != null && x > 0)
    if (!nonNull.length) return
    try {
        await runSchoolCompareFromSlots({ saveHistory: true, refreshHistoryAfterCompare: true })
        await ensureSlot2CompactIfThirdSlotEmpty()
    } catch {
        // ignore
    }
}

async function removeSlot2 (): Promise<void> {
    openPickerSlot.value = null
    const id3 = Number(slotSchoolIds.value[2] || 0)
    /** 除第三列外，第 0、1 列已选院校数量（清空第三列前计算） */
    const selectedExcludeThird = slotSchoolIds.value
        .slice(0, 2)
        .filter((x): x is number => x != null && Number(x) > 0).length
    const thirdHasSchool = Number.isFinite(id3) && id3 > 0
    // 第三列未选择院校：不请求接口，仅收起到紧凑态
    if (!thirdHasSchool) {
        cancelSlot2TrackAnim()
        slot2ExpandedEmptyByUser.value = false
        slot2ShowCompactPlaceholder.value = true
        slot2ThirdTrackPx.value = null
        await nextTick()
        if (slot2ThirdTrackPx.value !== null) return
        runSlot2CollapseAnimation()
        return
    }

    // 第三列已选择院校：清空并重新对比；仅当「第三列非空」且「除第三列外已选 ≥1」时刷新历史列表
    slotSchoolIds.value = [...slotSchoolIds.value.slice(0, 2), null]
    await runSchoolCompareFromSlots({ saveHistory: true })
    // 点 × 都要收到紧凑占位（无院校数据时 watch 不会 prevRow→null，需在此补一次）
    await nextTick()
    runSlot2CollapseAnimation()
    if (thirdHasSchool && selectedExcludeThird >= 1) {
        await loadCompareHistory()
    }
}

function onDocumentMousedown (e: MouseEvent): void {
    if (openPickerSlot.value === null) return
    const root = compareGridRootRef.value
    const t = e.target
    if (root && t instanceof Node && root.contains(t)) return
    openPickerSlot.value = null
}

type SchoolCompareFieldDef = { key: keyof ClawSchoolManageRow; label: string }
type SchoolCompareSectionDef = { title: string; fields: SchoolCompareFieldDef[] }

/** 一级分类 + 二级字段（与院校编辑页字段一致，顺序按业务模块） */
const schoolCompareGroupedSections: SchoolCompareSectionDef[] = [
    {
        title: '专业基本信息',
        fields: [
            { key: 'code', label: '学校代码' },
            { key: 'province', label: '省' },
            { key: 'city', label: '市' },
            { key: 'county', label: '区/县' },
            { key: 'college', label: '所属二级学院' },
            { key: 'establish_date', label: '开办时间' },
            { key: 'is_double_high', label: '是否为国家（省）级双高专业' },
            { key: 'is_military_oriented', label: '是否为定向军士培养专业' },
        ]
    },
    {
        title: '招生概况',
        fields: [
            { key: 'enrollment_scale', label: '招生规模' },
            { key: 'enrollment_trend', label: '招生趋势' },
            { key: 'admission_score', label: '录取分数' },
            { key: 'provincial_control_line', label: '省控线' },
            { key: 'student_quality', label: '生源质量' }
        ]
    },
    {
        title: '师资队伍建设',
        fields: [
            { key: 'full_time_teachers', label: '专任教师总数' },
            { key: 'senior_title_count', label: '高级职称人数' },
            { key: 'double_qualified_ratio', label: '双师型教师占比' },
            { key: 'leading_talent', label: '领军人才情况' },
            { key: 'enterprise_part_time_count', label: '企业兼职教师数量' },
            { key: 'teaching_competition_awards', label: '教师教学能力大赛获奖情况' },
            { key: 'has_teaching_innovation_team', label: '是否拥有国家（省）级教师教学创新团队' }
        ]
    },
    {
        title: '专业建设成果',
        fields: [
            { key: 'training_objective', label: '专业培养目标' },
            { key: 'courses', label: '开设课程' },
            { key: 'premium_courses', label: '精品课程建设情况' },
            { key: 'planning_textbooks', label: '规划教材建设情况' },
            { key: 'resource_database', label: '专业教学资源库建设情况' },
            { key: 'training_conditions', label: '实训条件' },
            { key: 'teaching_achievement_awards', label: '教学成果奖' },
            { key: 'has_industry_college', label: '是否建设产业学院' },
            { key: 'has_two_integration', label: '是否组建"两体"' },
            { key: 'has_apprenticeship', label: '是否开展订单式和现代学徒制培养' },
            { key: 'internationalization', label: '国际化建设情况' }
        ]
    },
    {
        title: '人才培养成果',
        fields: [
            { key: 'total_graduates', label: '毕业生总数' },
            { key: 'vocational_training', label: '职业技能培训开展情况' },
            { key: 'skill_competition_awards', label: '技能大赛获奖情况' },
            { key: 'employment_direction', label: '就业方向' },
            { key: 'employment_status', label: '就业情况' },
            { key: 'further_education', label: '升学情况' }
        ]
    },
    {
        title: '科研与社会服务',
        fields: [
            { key: 'research_projects', label: '承接科研项目与经费' },
            { key: 'social_service', label: '社会服务项目' },
            { key: 'standard_setting', label: '参与标准制定' },
            { key: 'paper_count', label: '论文发表' },
            { key: 'patent_count', label: '专利软著' }
        ]
    }
];

function formatSchoolCompareValue (value: unknown): string {
    if (value == null) return '-'
    if (typeof value === 'object') {
        const raw = JSON.stringify(value)
        return raw && raw !== '{}' ? raw : '-'
    }
    const text = stripInlineCitations(String(value).trim())
    if (!text) return '-'
    return insertEnumLineBreaks(text)
}

function stripInlineCitations (text: string): string {
    if (!text) return ''
    return text
        // [citation:1] / 【citation:3】 等
        .replace(/[【[]\s*citation\s*:\s*\d+\s*[】\]]/gi, '')
        // 残缺的来源标注（缺少结尾 】 或 ]）直接丢弃：从标记开始删到行尾/文本末尾
        // .replace(/[【[]\s*来源\s*[:：][^\r\n]*$/g, '')
        // 清理多余空白
        .replace(/[ \t]{2,}/g, ' ')
        .replace(/\s+\n/g, '\n')
        .replace(/\n\s+/g, '\n')
        .trim()
}

function insertEnumLineBreaks (text: string): string {
    // 将 "(1).(2).(3)." 这类编号统一拆到新行显示
    const normalized = text.replace(/\r\n?/g, '\n')
    return normalized.replace(/\(\d+\)\./g, (token, offset, src) => {
        if (offset <= 0) return token
        const prev = src[offset - 1]
        return prev === '\n' ? token : `\n${token}`
    })
}

type SchoolCompareTextSeg = { type: 'text'; text: string }
type SchoolCompareLinkSeg = { type: 'link'; source: string; url: string }

/**
 * 来源链接规范化：原样保留 https://… 与裸域名（不自动补全协议）
 */
function normalizeSchoolCompareCitationUrl (raw: string): string | null {
    let url = String(raw || '').trim()
    if (!url) return null
    url = url.replace(/^(?:地址|address)\s*[:：]\s*/i, '').trim()
    if (/^https?:\/\//i.test(url)) {
        return url
    }
    // 【来源:机电工程系专业介绍@m.555edu.com】→ 保留 m.555edu.com
    if (/^[a-z0-9][-a-z0-9]*(?:\.[a-z0-9][-a-z0-9]*)*\.[a-z]{2,}(?::\d+)?(?:\/[^\s【】\]]*)?$/i.test(url)) {
        return url
    }
    return null
}

/**
 * 解析来源块内部，兼容例如：
 * - 【来源:北京科技职业大学专业录取分数@http://...】
 * - 【source:来源:天津教育报@地址:https://...】
 * - 【来源:机电工程系专业介绍@m.555edu.com】
 * - 【来源:xxx@地址:yyy】 / [来源:xxx@address:yyy]
 */
function parseSchoolCompareCitationInner (inner: string): { source: string; url: string } | null {
    let s = String(inner || '').trim()
    if (!s) return null
    s = s.replace(/^source\s*[:：]\s*/i, '')
    s = s.replace(/^来源\s*[:：]\s*/i, '')
    const atIdx = s.lastIndexOf('@')
    if (atIdx < 0) return null
    let source = s.slice(0, atIdx).trim()
    const urlRaw = s.slice(atIdx + 1).trim()
    source = source.replace(/^来源\s*[:：]\s*/i, '').trim()
    const url = normalizeSchoolCompareCitationUrl(urlRaw)
    if (!url) return null
    return { source: source || '来源', url }
}

function schoolCompareCitationBlockRe (): RegExp {
    return /[【[]((?:(?:来源|source)\s*[:：])[^】\]]+)[】\]]/gi
}

function schoolCompareDisplaySegments (value: unknown): Array<SchoolCompareTextSeg | SchoolCompareLinkSeg> {
    const text = formatSchoolCompareValue(value)
    if (!text || text === '-') return [{ type: 'text', text: '-' }]
    const out: Array<SchoolCompareTextSeg | SchoolCompareLinkSeg> = []
    let last = 0
    let m: RegExpExecArray | null = null
    const blockRe = schoolCompareCitationBlockRe()
    while ((m = blockRe.exec(text)) !== null) {
        const full = m[0] || ''
        const parsed = parseSchoolCompareCitationInner(m[1] || '')
        const start = m.index
        const end = start + full.length
        if (start > last) {
            const plainBefore = text.slice(last, start)
            if (plainBefore) out.push({ type: 'text', text: plainBefore })
        }
        if (parsed) {
            out.push({ type: 'link', source: parsed.source, url: parsed.url })
        } else {
            out.push({ type: 'text', text: full })
        }
        last = end
    }
    if (last < text.length) {
        const plainAfter = text.slice(last)
        if (plainAfter) out.push({ type: 'text', text: plainAfter })
    }
    if (!out.length) return [{ type: 'text', text }]
    if (out[0]?.type === 'text') out[0].text = out[0].text.replace(/^[：:]\s*/, '')
    return out
}

function openSchoolSourceUrl (url: string): void {
    const target = String(url || '').trim()
    if (!target) return
    window.open(target, '_blank')
}

function getSchoolCompareValue (row: ClawSchoolManageRow, key: keyof ClawSchoolManageRow): unknown {
    return row[key]
}

function majorInfoRows (value: unknown): Array<{ major_name: string; major_code: string; major_category: string }> {
    if (!Array.isArray(value)) return []
    return value.map((x: any) => ({
        major_name: String(x?.major_name || '').trim(),
        major_code: String(x?.major_code || '').trim(),
        major_category: String(x?.major_category || '').trim()
    }))
}

function openMajorInfoDialog (slotIdx: number, value: unknown): void {
    majorInfoDialogRows.value = majorInfoRows(value)
    const title = String(schoolCompareRowsBySlot.value[slotIdx]?.title || '')
    majorInfoDialogTitle.value = title ? `${title} - 专业信息` : '专业信息'
    majorInfoDialogVisible.value = true
}

/** 左侧一级分类列宽（与 .school-compare-grid-cell--field-sub 的 left 一致） */
const COMPARE_GRID_CATEGORY_COL = '116px'
const COMPARE_GRID_FIELD_COL = '168px'

const showSlot2CompactTrigger = computed(
    () => !schoolCompareRowsBySlot.value[2] && slot2ShowCompactPlaceholder.value
)

const schoolCompareGridRowStyle = computed(() => {
    const pfx = `${COMPARE_GRID_CATEGORY_COL} ${COMPARE_GRID_FIELD_COL}`
    if (schoolCompareRowsBySlot.value[2]) {
        return { gridTemplateColumns: `${pfx} minmax(240px, 1fr) minmax(240px, 1fr) minmax(240px, 1fr)` }
    }
    if (slot2ThirdTrackPx.value !== null) {
        return { gridTemplateColumns: `${pfx} 1fr 1fr ${slot2ThirdTrackPx.value}px` }
    }
    if (!slot2ShowCompactPlaceholder.value) {
        return { gridTemplateColumns: `${pfx} minmax(240px, 1fr) minmax(240px, 1fr) minmax(240px, 1fr)` }
    }
    return { gridTemplateColumns: `${pfx} 1fr 1fr 150px` }
})

watch(
    () => schoolCompareGridRowStyle.value.gridTemplateColumns,
    async () => {
        await nextTick()
        syncTopScrollbarSize()
    },
    { flush: 'post' }
)

watch(
    () => schoolCompareRowsBySlot.value[2],
    (row, prevRow) => {
        if (openPickerSlot.value === 2) openPickerSlot.value = null
        if (row) {
            cancelSlot2TrackAnim()
            slot2ExpandedEmptyByUser.value = false
            slot2ShowCompactPlaceholder.value = false
            slot2ThirdTrackPx.value = null
            return
        }
        if (prevRow) {
            // flush: 'post' 下 DOM 已是第三列空槽，同步测宽收起；避免与 removeSlot2 里 nextTick 双开动画
            runSlot2CollapseAnimation()
        } else if (!slot2ExpandedEmptyByUser.value && slot2ThirdTrackPx.value === null) {
            cancelSlot2TrackAnim()
            slot2ShowCompactPlaceholder.value = true
            slot2ThirdTrackPx.value = null
        }
    },
    { flush: 'post' }
)

function formatCompareTime (ts: number): string {
    const n = Number(ts) || 0
    if (n <= 0) return '-'
    const d = new Date(n * 1000)
    const pad = (x: number) => String(x).padStart(2, '0')
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

function parseCompareIds (compare: string): number[] {
    return String(compare || '')
        .split(',')
        .map(s => parseInt(String(s).trim(), 10))
        .filter(x => Number.isFinite(x) && x > 0)
}

function compareHistoryMajorId (): number {
    return Number(majorId.value || 0)
}

/** @param opts.silent 为 true 时不展示左侧历史 Loading（如对比保存后静默刷新） */
async function loadCompareHistory (opts?: { silent?: boolean }) {
    const mid = compareHistoryMajorId()
    if (!opts?.silent) {
        compareHistoryLoading.value = true
    }
    try {
        if (!mid) {
            compareHistory.value = []
            return
        }
        const res: any = await clawSchoolCompareHistoryList({ major_id: mid })
        compareHistory.value = Array.isArray(res?.data) ? res.data : []
    } catch {
        compareHistory.value = []
    } finally {
        if (!opts?.silent) {
            compareHistoryLoading.value = false
        }
    }
}

async function applyCompareHistory (row: ClawSchoolCompareHistoryRow) {
    const ids = parseCompareIds(row.compare).slice(0, MAX_SCHOOL_COMPARE)
    if (!ids.length) return
    activeHistoryId.value = Number(row.id) || null
    const slots: (number | null)[] = [null, null, null]
    ids.forEach((id, i) => {
        slots[i] = id
    })
    slotSchoolIds.value = slots
    openPickerSlot.value = null
    await runSchoolCompareFromSlots({ saveHistory: false, historyId: activeHistoryId.value })
    if (ids.length < 3) {
        cancelSlot2TrackAnim()
        slot2ExpandedEmptyByUser.value = false
        slot2ShowCompactPlaceholder.value = true
        slot2ThirdTrackPx.value = null
    }
}

async function runSchoolCompareFromSlots (opts?: {
    saveHistory?: boolean
    historyId?: number | null
    refreshHistoryAfterCompare?: boolean
    /** 为 false 时由外层（如切换专业）统一控制 loading */
    manageLoading?: boolean
}): Promise<void> {
    const ids = slotSchoolIds.value.filter((x): x is number => x != null && x > 0)
    if (!ids.length) {
        schoolCompareRowsBySlot.value = [null, null, null]
        activeHistoryId.value = null
        return
    }
    const manageLoading = opts?.manageLoading !== false
    if (manageLoading) schoolCompareLoading.value = true
    try {
        const hid = Number(opts?.historyId ?? activeHistoryId.value ?? 0) || 0
        const res: any = await clawSchoolCompare(ids, hid > 0 ? hid : undefined, compareHistoryMajorId())
        const data = Array.isArray(res?.data) ? res.data : []
        const bySlot: (ClawSchoolManageRow | null)[] = [null, null, null]
        let di = 0
        for (let s = 0; s < 3; s++) {
            if (slotSchoolIds.value[s] != null) {
                bySlot[s] = data[di++] || null
            }
        }
        schoolCompareRowsBySlot.value = bySlot
        /** 仅多校对比（至少 2 所）才写入对比历史，单校不新增记录 */
        if (ids.length > 1) {
            // 如果已有历史 id（从历史进入或已生成），则走“更新该条历史”而不是新增
            if (hid > 0) {
                activeHistoryId.value = hid
                if (opts?.refreshHistoryAfterCompare) {
                    await loadCompareHistory({ silent: true })
                }
            } else if (opts?.saveHistory !== false) {
                activeHistoryId.value = null
                try {
                    const res2: any = await clawSchoolCompareHistorySave(ids, compareHistoryMajorId())
                    const sid = Number(res2?.data?.id || 0)
                    if (sid > 0) activeHistoryId.value = sid
                    await loadCompareHistory({ silent: true })
                } catch {
                    await loadCompareHistory({ silent: true })
                }
            } else if (opts?.refreshHistoryAfterCompare) {
                // saveHistory=false 但又希望刷新列表（一般不会用在“点历史”路径）
                await loadCompareHistory({ silent: true })
            }
        }
    } finally {
        if (manageLoading) schoolCompareLoading.value = false
    }
}

watch(
    () => route.query.majorId,
    async (v) => {
        const next = String(v || '').trim()
        if (!next || next === majorId.value) return
        await applyMajorIdChange(next, { syncRoute: false })
    }
)

onMounted(async () => {
    document.addEventListener('mousedown', onDocumentMousedown)
    if (compareTopScrollbarRef.value && compareGridScrollRef.value) {
        compareTopScrollbarRef.value.addEventListener('scroll', onTopScrollbarScroll, { passive: true })
        compareGridScrollRef.value.addEventListener('scroll', onMainScrollSyncTop, { passive: true })
    }
    await nextTick()
    syncTopScrollbarSize()
    await loadMajorOptions()
    const initPv = String(province.value || '').trim()
    if (initPv) {
        const canon = canonicalProvinceFromStats(initPv)
        const pUse = canon || initPv
        await loadProvinceStats()
        await loadProvinceSchools(pUse)
        pickerProvince.value = pUse
        applyMunicipalitySkipIfNeeded()
    } else {
        await loadProvinceStats()
    }
    await loadCompareHistory()
})

onUnmounted(() => {
    cancelSlot2TrackAnim()
    document.removeEventListener('mousedown', onDocumentMousedown)
    if (compareTopScrollbarRef.value && compareGridScrollRef.value) {
        compareTopScrollbarRef.value.removeEventListener('scroll', onTopScrollbarScroll as any)
        compareGridScrollRef.value.removeEventListener('scroll', onMainScrollSyncTop as any)
    }
    schoolSelectHint.value.visible = false
})
</script>

<style scoped>
.school-compare-page {
    height: 100vh;
    min-height: 100vh;
    background: #f8fafc;
    padding: 16px;
    display: flex;
    flex-direction: column;
    min-height: 0;
}
.topbar { display: flex; align-items: center; gap: 12px; margin-bottom: 12px; }
.back { border: 1px solid rgba(15, 23, 42, 0.15); background: #fff; border-radius: 10px; padding: 6px 12px; cursor: pointer; }
.title { font-size: 16px; font-weight: 800; color: #0f172a; }
.topbar-spacer { flex: 1; }

.school-compare-body {
    display: flex;
    align-items: stretch;
    gap: 16px;
    flex-wrap: wrap;
    flex: 1;
    min-height: 0;
}
.compare-history {
    flex: 0 0 280px;
    max-width: 100%;
    border: 1px solid rgba(15, 23, 42, 0.08);
    border-radius: 12px;
    background: #fff;
    padding: 12px;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    height: 100%;
    min-height: 0;
}
.compare-history-title {
    height: 95px;
    position: relative;
    display: flex;
    align-items: center;
    justify-content: center;
    text-align: center;
    font-size: 18px;
    font-weight: 800;
    color: #0f172a;
    margin-bottom: 0;
}
.compare-history-back {
    position: absolute;
    left: 12px;
    top: 50%;
    transform: translateY(-50%);
    background: #f8fafc;
    height: 26px;
    width: 50px;
    padding: 0;
    border: 1px solid #8591b9;
    border-radius: 4px;
    color: #8591b9;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    justify-content: center;
}
.compare-history-back:hover { background: #6365f127; border-color: rgba(15, 23, 42, 0.32); }
.compare-history-back:active { background: #f1f5f9; }
.compare-history-body {
    flex: 1;
    min-height: 120px;
    overflow: hidden;
    position: relative;
    display: flex;
    flex-direction: column;
}
.compare-history-empty {
    font-size: 12px;
    color: #64748b;
    padding: 8px 4px;
}
.compare-history-list {
    overflow-y: auto;
    flex: 1;
    display: flex;
    flex-direction: column;
    gap: 8px;
    min-height: 0;
}
.compare-history-item {
    text-align: left;
    width: 100%;
    border: 1px solid rgba(15, 23, 42, 0.1);
    border-radius: 10px;
    padding: 10px 10px;
    background: #f8fafc;
    cursor: pointer;
    transition: border-color 0.15s ease, background 0.15s ease;
}
.compare-history-item:hover {
    border-color: rgba(99, 102, 241, 0.35);
    background: rgba(238, 242, 255, 0.6);
}
.compare-history-item.active {
    border-color: rgba(99, 102, 241, 0.55);
    background: rgba(224, 231, 255, 0.85);
}
.compare-history-names {
    font-size: 12px;
    font-weight: 600;
    color: #1e293b;
    line-height: 1.45;
    word-break: break-word;
}
.compare-history-time {
    margin-top: 6px;
    font-size: 11px;
    color: #64748b;
}

.compare-panel {
    flex: 1 1 480px;
    min-width: 0;
    border: 1px solid rgba(15, 23, 42, 0.08);
    border-radius: 12px;
    background: #fff;
    padding: 12px;
    height: 100%;
    min-height: 0;
    display: flex;
}
.school-compare-panel-inner { min-width: 0; height: 100%; min-height: 0; flex: 1; display: flex; flex-direction: column; }
/* 空槽「选择区 + 8px + 换校行」垂直尺寸，紧凑占位与之对齐 */
.school-col-head {
    position: relative;
    min-height: 76px;
    --school-head-slot-empty-select-h: 36px;
    --school-head-slot-empty-gap: 8px;
    --school-head-slot-empty-switcher-h: 28px;
}
.school-col-head--slot2-compact {
    padding-left: 6px;
    padding-right: 6px;
    vertical-align: top;
}
.school-slot2-empty-trigger {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 4px;
    width: 100%;
    box-sizing: border-box;
    height: calc(
        var(--school-head-slot-empty-select-h) + var(--school-head-slot-empty-gap) + var(--school-head-slot-empty-switcher-h)
    );
    min-height: calc(
        var(--school-head-slot-empty-select-h) + var(--school-head-slot-empty-gap) + var(--school-head-slot-empty-switcher-h)
    );
    max-height: calc(
        var(--school-head-slot-empty-select-h) + var(--school-head-slot-empty-gap) + var(--school-head-slot-empty-switcher-h)
    );
    padding: 0 6px;
    border: 1px dashed #90b8d8;
    border-radius: 8px;
    background: #f0f7ff;
    cursor: pointer;
    font: inherit;
    transition: border-color 0.2s ease, background 0.2s ease;
}
.school-slot2-empty-trigger:hover {
    border-color: #2d7dd2;
    background: #e8f2fc;
}
.school-slot2-empty-trigger__text {
    font-size: 13px;
    font-weight: 600;
    color: #4a7aaa;
    line-height: 1.3;
    text-align: center;
}
.school-slot2-empty-trigger__plus {
    font-size: 22px;
    font-weight: 300;
    line-height: 1;
    color: #4a7aaa;
}
.school-col-head__title { text-align: center;margin: 0 0 8px; font-size: 15px; font-weight: 700; color: #12365c; line-height: 1.35; word-break: break-word; }
/* 空槽位：无边框下拉，占位与选中项文案居中 */
.school-col-head__select--empty {
    width: 100%;
    margin: 0 0 var(--school-head-slot-empty-gap, 8px);
    position: relative;
    border: 1px solid transparent;
    border-radius: 6px;
    transition: border-color 0.15s ease, background-color 0.15s ease;
}
.school-col-head__select--empty:hover {
    border-color: #90b8d8;
    background: #f8fbff;
}
.school-col-head__select--active {
    border-color: #90b8d8 !important;
    background: #f8fbff;
}
.school-col-head__select-wrap {
    position: relative;
}
.school-col-head__select--active {
    position: relative;
    z-index: 3;
}
.school-col-head__select-mask {
    position: absolute;
    inset: 0 0 8px 0;
    z-index: 2;
    cursor: pointer;
    background: transparent;
    border-radius: 6px;
    display: flex;
    align-items: center;
    justify-content: center;
}
.school-col-head__select-mask-text {
    color: #12365c;
    font-size: 15px;
    font-weight: 700;
    line-height: 1.35;
    text-align: center;
    max-width: 100%;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    padding: 0 10px;
}
.school-col-head__select-mask-text::after {
    content: '🔍';
    margin-left: 4px;
    font-size: 14px;
    line-height: 1;
    color: #64748b;
}
.school-col-head__select--empty :deep(.el-select__wrapper) {
    position: relative;
    box-sizing: border-box;
    min-height: var(--school-head-slot-empty-select-h, 36px);
    box-shadow: none !important;
    border: none !important;
    background: transparent !important;
    justify-content: center;
    padding-left: 28px;
    padding-right: 28px;
    cursor: pointer !important;
}
.school-col-head__select--empty :deep(.el-select__selection) {
    flex: 1 1 auto;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    text-align: center;
    white-space: nowrap;
}
.school-col-head__select--empty :deep(.el-select__placeholder) {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    text-align: center;
    white-space: nowrap;
    color: #64748b;
    font-weight: 600;
}
.school-col-head__select--empty :deep(.el-select__selected-item) {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    text-align: center;
    color: #fff;
    font-weight: 700;
    white-space: nowrap;
}
.school-col-head__select--empty:not(.school-col-head__select--active) :deep(.el-select__placeholder),
.school-col-head__select--empty:not(.school-col-head__select--active) :deep(.el-select__selected-item) {
    opacity: 0 !important;
    width: 0 !important;
    max-width: 0 !important;
    overflow: hidden !important;
}
.school-col-head__select--active :deep(.el-select__selection) {
    justify-content: flex-start;
}
.school-col-head__select--active :deep(input.el-select__input) {
    opacity: 1 !important;
    width: 100% !important;
    min-width: 120px !important;
    color: #12365c !important;
    caret-color: #2563eb !important;
    text-align: left !important;
    font-size: 14px !important;
}
.school-col-head__select--empty:not(.school-col-head__select--active) :deep(.el-select__input-calculator) {
    opacity: 0 !important;
    width: 0 !important;
    max-width: 0 !important;
    overflow: hidden !important;
    pointer-events: none !important;
}
.school-col-head__select--active :deep(.el-select__wrapper) {
    cursor: text !important;
}
.school-col-head__select--empty :deep(.el-select__suffix) {
    display: none !important;
}
.school-col-head__select--empty :deep(.el-select__caret) {
    display: none !important;
}
.school-select-follow-hint {
    position: fixed;
    z-index: 3000;
    pointer-events: none;
    padding: 4px 8px;
    border-radius: 6px;
    background: rgba(15, 23, 42, 0.92);
    color: #fff;
    font-size: 12px;
    line-height: 1.2;
    white-space: nowrap;
}
.school-col-head__switcher {
    display: flex;
    align-items: center;
    gap: 4px;
    flex-wrap: nowrap;
    min-height: var(--school-head-slot-empty-switcher-h, 28px);
}
.school-col-head__swap {
    width: 28px; height: 28px; padding: 0; border: 1px solid #dce8f5; border-radius: 4px;
    background: #fff; color: #1a5490; font-size: 16px; line-height: 1; cursor: pointer;
    display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0;
}
.school-col-head__swap--disabled { opacity: 0.35; cursor: default; }
.school-col-head__swap--remove { border-color: #e2e8f0; color: #64748b; font-size: 18px; font-weight: 600; }
.school-col-head__swap--remove:hover { background: #fef2f2; border-color: #fecaca; color: #b91c1c; }
.school-col-head__change {
    flex: 1 1 auto; min-width: 0; height: 28px; padding: 0 8px; border: 1px solid #c8d8ee; border-radius: 4px;
    background: #fff; color: #1a5490; font-size: 13px; font-weight: 600; cursor: pointer;
    display: inline-flex; align-items: center; justify-content: center; gap: 4px; font: inherit;
}
.school-col-head__change:hover { background: #f0f7ff; border-color: #90b8d8; }
.school-col-head__chev { font-size: 11px; opacity: 0.75; user-select: none; }
.school-picker-pop {
    position: absolute; left: 0; right: 0; top: calc(100% - 2px); z-index: 40;
    box-shadow: 0 8px 24px rgba(15, 23, 42, 0.12);
}
.school-col-head-spacer { min-height: 76px; }
.school-compare-empty--hint { margin-bottom: 10px; padding: 10px 12px; }
@media (max-width: 900px) {
    .school-compare-body { flex-direction: column; }
    .compare-history { flex: 1 1 auto; width: 100%; height: 100%; }
    .compare-panel { flex: 1 1 auto; height: 100%; }
}

.school-compare-dialog-summary { margin-top: 0; margin-bottom: 10px; font-size: 12px; color: #64748b; }

/* 参考 Desktop/SchoolCompare：下拉内院校选择 */
.school-picker-host {
    border: 1px solid rgba(200, 216, 238, 0.95);
    border-radius: 10px;
    overflow: hidden;
    background: #fff;
}
.school-picker__section-label {
    padding: 6px 12px;
    font-size: 12px;
    font-weight: 600;
    color: #4a7aaa;
    background: #eef4fb;
    border-bottom: 1px solid #dce8f5;
}
.school-picker__province-layout {
    display: flex;
    min-height: 280px;
    max-height: 340px;
}
.school-picker__letter-col {
    display: flex;
    flex-direction: column;
    width: 28px;
    flex-shrink: 0;
    border-right: 1px solid #dce8f5;
    background: #f5f9fd;
    overflow-y: auto;
}
.school-picker__letter-btn {
    flex: 1;
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 12px;
    border: none;
    border-bottom: 1px solid #eef4fb;
    background: transparent;
    color: #4a7aaa;
    font-size: 11px;
    font-weight: 600;
    cursor: pointer;
    line-height: 1;
    padding: 0;
}
.school-picker__letter-btn:hover:not(:disabled) {
    background: #deeeff;
    color: #1a5490;
}
.school-picker__letter-btn--active {
    background: #2d7dd2;
    color: #fff;
}
.school-picker__letter-btn--unavailable {
    color: #c8d8e8;
    cursor: default;
}
.school-picker__letter-btn--unavailable:hover {
    background: transparent;
    color: #c8d8e8;
}
.school-picker__province-layout .school-picker__list {
    flex: 1;
    max-height: none;
    overflow-y: auto;
}
.school-picker__breadcrumb {
    display: flex;
    align-items: center;
    padding: 6px 12px;
    font-size: 12px;
    background: #eef4fb;
    border-bottom: 1px solid #dce8f5;
    gap: 4px;
    flex-wrap: wrap;
}
.school-picker__breadcrumb-item {
    border: none;
    background: none;
    padding: 0 2px;
    cursor: pointer;
    color: #1a5490;
    font-size: 12px;
    font-weight: 600;
    font: inherit;
}
.school-picker__breadcrumb-item:hover {
    text-decoration: underline;
}
.school-picker__breadcrumb-sep {
    color: #aac4dc;
    font-size: 11px;
}
.school-picker__breadcrumb-current {
    color: #4a7aaa;
    font-size: 12px;
    font-weight: 600;
}
.school-picker__empty {
    padding: 12px 14px;
    color: #7a99b8;
    font-size: 13px;
}
.school-picker__list {
    list-style: none;
    margin: 0;
    padding: 0;
    max-height: 300px;
    overflow-y: auto;
}
.school-picker__option {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    width: 100%;
    padding: 9px 14px;
    border: none;
    border-bottom: 1px solid #eef4fb;
    background: #fff;
    text-align: left;
    cursor: pointer;
    gap: 8px;
}
.school-picker__option:hover {
    background: #f0f7ff;
}
.school-picker__option--taken,
.school-picker__option:disabled {
    opacity: 0.45;
    cursor: not-allowed;
}
.school-picker__option-name {
    font-size: 14px;
    color: #12365c;
    font-weight: 500;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}
.school-picker__option-meta {
    font-size: 12px;
    color: #7a99b8;
    white-space: nowrap;
    flex-shrink: 0;
}
.school-compare-grid-wrap {
    border: 1px solid rgba(15, 23, 42, 0.08);
    border-radius: 12px;
    background: #fff;
    overflow: hidden;
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
    --compare-top-scrollbar-h: 14px;
}
.school-compare-grid-head-fixed {
    flex: 0 0 auto;
    background: #fff;
    border-bottom: 1px solid rgba(15, 23, 42, 0.06);
}
.school-compare-grid-scrollbar-top {
    height: var(--compare-top-scrollbar-h);
    overflow-x: auto;
    overflow-y: hidden;
    scrollbar-gutter: stable;
    background: #fff;
}
.school-compare-grid-scrollbar-top__inner { height: 1px; }
/* 表头内换校弹层为 position:absolute 且不撑高父级；任一轴 overflow:hidden 都会裁切下拉，故整体 visible（横向由 .school-compare-grid-wrap 收敛） */
.school-compare-grid-head-scroll {
    overflow: visible;
}
/* 表头与数据区同一横向滚动容器，避免纵向滚动条挤窄数据区导致与表头列错位 */
.school-compare-grid-scroll-wrap {
    position: relative;
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
}
.school-compare-grid-scroll {
    height: 100%;
    max-height: 100%;
    flex: 1;
    min-height: 0;
    overflow: auto;
    scrollbar-gutter: stable;
    overscroll-behavior: contain;
}
/* 遮罩叠在滚动可视区上，不随内容滚动；指示器距可视区顶部 100px */
.school-compare-data-loading-overlay {
    position: absolute;
    inset: 0;
    z-index: 2000;
    display: flex;
    flex-direction: column;
    align-items: center;
    padding-top: 100px;
    box-sizing: border-box;
    background-color: var(--el-mask-color);
    pointer-events: auto;
}
.school-compare-data-loading-overlay__icon {
    color: var(--el-color-primary);
}
.school-compare-data-loading-overlay__text {
    margin: 12px 0 0;
    font-size: 14px;
    color: var(--el-color-primary);
}
.school-compare-grid-sync {
    display: flex;
    flex-direction: column;
    min-width: min-content;
    position: relative;
}
.school-compare-grid-sync--data {
    min-height: 240px;
}
.school-compare-grid-row--head-outer,
.school-compare-grid-table--data {
    width: 100%;
    box-sizing: border-box;
}
.school-compare-grid-cell--value-slot2-compact {
    padding-left: 6px;
    padding-right: 6px;
    text-align: center;
}
.school-compare-grid-table { min-width: fit-content; }
.school-compare-grid-table--data { min-width: fit-content; }
.school-compare-grid-row { display: grid; }
.school-compare-grid-row--head { position: relative; top: auto; z-index: 4; }
.school-compare-grid-row--head-outer {
    border-bottom: 2px solid rgba(15, 23, 42, 0.1);
    background: linear-gradient(to bottom, #fff 0%, #f8fafc 100%);
}
.school-compare-grid-cell--head-corner {
    background: rgba(248, 250, 252, 0.98);
    border-right: 1px solid rgba(15, 23, 42, 0.08);
}
.school-col-head--corner-white {
    background: #fff !important;
}
.school-compare-major-select-wrap {
    display: flex;
    flex-direction: column;
    align-items: stretch;
    justify-content: center;
    width: 100%;
    min-height: 52px;
}
.school-compare-major-select { width: 100%; }
.school-compare-major-select :deep(.el-select__wrapper) {
    min-height: 32px;
    font-size: 13px;
    box-shadow: none;
    border: 1px solid rgba(15, 23, 42, 0.12);
}
.school-compare-major-loading,
.school-compare-major-empty {
    font-size: 12px;
    color: #64748b;
    text-align: center;
}
.school-compare-grid-cell--category-left {
    position: sticky;
    left: 0;
    z-index: 4;
    display: flex;
    align-items: center;
    justify-content: center;
    align-self: stretch;
    padding: 10px 8px;
    font-size: 12px;
    font-weight: 800;
    color: #0f172a;
    line-height: 1.35;
    text-align: center;
    word-break: break-word;
    background: linear-gradient(180deg, rgba(226, 232, 240, 0.55) 0%, rgba(248, 250, 252, 0.98) 100%);
    border-right: 1px solid rgba(15, 23, 42, 0.1);
}
.school-compare-grid-cell--field-sub {
    position: sticky;
    left: 116px;
    z-index: 3;
    box-shadow: 6px 0 10px -6px rgba(15, 23, 42, 0.12);
}
.school-compare-grid-cell { padding: 10px 12px; border-right: 1px solid rgba(15, 23, 42, 0.08); border-bottom: 1px solid rgba(15, 23, 42, 0.08); font-size: 13px; line-height: 1.5; color: #0f172a; white-space: pre-wrap; word-break: break-word; background: #fff; }
.school-compare-grid-cell--field { font-weight: 700; color: #334155; background: rgba(248, 250, 252, 0.98); }
.school-compare-grid-cell--school { font-weight: 700; color: #12365c; background: rgba(238, 242, 255, 0.98); vertical-align: top; }
.school-compare-grid-cell--sticky { position: sticky; left: 0; z-index: 5; }
.school-compare-grid-row--head .school-compare-grid-cell--sticky { z-index: 6; }
.school-source-bubble { width: 18px; height: 18px; min-width: 18px; border-radius: 999px; border: 1px solid rgba(59,130,246,.45); background: rgba(59,130,246,.12); color: #2563eb; font-size: 12px; font-weight: 700; line-height: 1; display: inline-flex; align-items: center; justify-content: center; cursor: pointer; margin-top: 1px; }
.school-source-bubble:hover { background: rgba(59,130,246,.2); }
.school-major-info-item { padding: 8px 0; border-bottom: 1px dashed rgba(15, 23, 42, 0.12); }
.school-major-info-item:last-child { border-bottom: none; padding-bottom: 0; }
.school-major-more-btn {
    margin-top: 6px;
    border: none;
    background: transparent;
    color: #2563eb;
    font-size: 12px;
    cursor: pointer;
    padding: 0;
}
.school-major-more-btn:hover { text-decoration: underline; }
.school-major-dialog-empty {
    color: #64748b;
    font-size: 13px;
    line-height: 1.6;
}
.school-major-dialog-list {
    max-height: 420px;
    overflow-y: auto;
}
.school-major-dialog-item {
    padding: 8px 0;
    border-bottom: 1px dashed rgba(15, 23, 42, 0.12);
    font-size: 13px;
    line-height: 1.6;
    color: #1e293b;
}
.school-major-dialog-item:last-child { border-bottom: none; }
.school-major-dialog-index {
    display: inline-block;
    width: 22px;
    color: #64748b;
}
.school-compare-empty { margin-top: 12px; padding: 24px 12px; border: 1px dashed rgba(15,23,42,.18); border-radius: 12px; text-align: center; color: #64748b; font-size: 13px; }
</style>
