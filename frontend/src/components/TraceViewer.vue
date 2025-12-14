<template>
  <div class="trace-root">
    <div v-if="trace" class="trace-body">
      <!-- Header -->
      <header class="trace-top">
        <div>
          <strong>Case:</strong> {{ trace.case_id }}
          |
          <strong>Status:</strong>
          <span>{{ trace.status }}</span>
        </div>
        <div class="trace-actions">
          <Button class="bp-button" label="View variants" @click="openVariantsDialog" />
          <Button
            class="bp-button"
            label="Point out breakpoint"
            @click="pointOutBreakpoint"
            :loading="breakpointLoading"
          />
        </div>
      </header>
      <div v-if="breakpointInfo" class="bp-banner">
        Breaking point: {{ breakpointInfo.activity_name }} (step
        {{ breakpointInfo.index_in_trace + 1 }})
      </div>
      <div v-else-if="breakpointError" class="bp-error-wrapper">
        <div class="bp-banner error">
          {{ breakpointError }}
        </div>
      </div>

      <!-- Category-Selection -->
      <div
        v-if="isCategoryDialogOpen"
        class="category-dialog-backdrop"
        @click.self="cancelDialogCategory"
      >
        <div class="category-dialog">
          <h3>Select category</h3>
          <label class="category-dialog-label">
            Category:
            <select v-model="selectedCategory">
              <option value="all">all</option>
              <option value="mixed">mixed</option>
              <option value="pure_SAT">pure_SAT</option>
              <option value="pure_NSAT">pure_NSAT</option>
            </select>
          </label>

          <div class="category-dialog-actions">
            <button type="button" @click="cancelDialogCategory">Cancel</button>
            <button type="button" @click="confirmCategory">Show variants</button>
          </div>
        </div>
      </div>

      <div class="trace-scroll">
        <!-- Timeline -->
        <div class="trace-header-row">
          <span class="trace-header-left">Activity</span>
          <span class="trace-header-right">Timestamp — Resource (SAT)</span>
        </div>
        <ul>
          <li
            v-for="(event, index) in trace.events"
            :key="index"
            class="trace-event-row"
            :class="{ 'bp-active': breakpointIndex === index }"
          >
            <div class="trace-col-left">
              <strong>{{ index + 1 }}.</strong>
              {{ event.activity }}
            </div>

            <div class="trace-col-right">
              <small>{{ formatTimestamp(event.timestamp) }}</small>
              <span v-if="event.resource"> — {{ event.resource }}</span>
              <small v-if="event.satisfied" style="margin-left: 8px">({{ event.satisfied }})</small>
            </div>
          </li>
        </ul>

        <div v-if="deviations">
          <h3>Deviation View</h3>
          <ul>
            <li v-for="(d, i) in deviations" :key="i">
              <span v-if="d.type === 'normal'">
                {{ d.activity }}
              </span>

              <span v-else-if="d.type === 'missing'"> Missing: {{ d.activity }} </span>

              <span v-else-if="d.type === 'extra'"> Extra: {{ d.activity }} </span>

              <span v-else> Expected: {{ d.expected }} → Found: {{ d.actual }} </span>
            </li>
          </ul>
        </div>
      </div>
    </div>

    <div v-else class="trace-loading">
      <em>Trace loading...</em>
    </div>
  </div>
</template>

<script setup>
import Button from 'primevue/button'
import { defineProps, defineEmits, ref, watch, onUnmounted } from 'vue'
import { apiRequest, API_BASE } from '@/utils/api'

const props = defineProps({
  caseId: {
    type: String,
    required: false,
  },
  cases: {
    type: Array,
    required: false,
    default: () => [],
  },
  mapping: {
    type: Object,
    required: false,
    default: null,
  },
})

const emit = defineEmits(['traceLoaded', 'open-variants'])

const trace = ref(null)
const deviations = ref(null)
const breakpointIndex = ref(null)
const breakpointInfo = ref(null)
const breakpointError = ref('')
const breakpointLoading = ref(false)
const isCategoryDialogOpen = ref(false)
const selectedCategory = ref('all')

let controller = null

watch(
  () => props.caseId,
  async (newCaseId) => {
    if (controller) {
      controller.abort()
      controller = null
    }
    if (!newCaseId) {
      trace.value = null
      return
    }

    controller = new AbortController()
    await loadTrace(newCaseId, controller.signal)
    controller = null
  },
  { immediate: true }
)

onUnmounted(() => {
  if (controller) controller.abort()
})

async function loadTrace(caseIdToLoad, signal) {
  try {
    breakpointIndex.value = null
    breakpointInfo.value = null
    breakpointError.value = ''

    const url = `${API_BASE}/evaluate/trace-view-of-case-${encodeURIComponent(caseIdToLoad)}`
    const resp = await fetch(url, { headers: { Accept: 'application/json' }, signal })
    if (!resp.ok) {
      const text = await resp.text().catch(() => '')
      throw new Error(`Request failed: ${resp.status} ${resp.statusText} - ${text}`)
    }
    const data = await resp.json().catch(() => null)

    // Backend returns a list of event rows (same format as /evaluate/expanded), not a wrapped object.
    const rows = Array.isArray(data) ? data : Array.isArray(data?.events) ? data.events : []

    const mappingActivityKey = props.mapping?.activity
    const mappingTimestampKey = props.mapping?.timestamp
    const mappingResourceKey = props.mapping?.resource

    const normalizedEvents = rows.map((row) => {
      const activity =
        (mappingActivityKey ? row?.[mappingActivityKey] : undefined) ??
        row?.activity ??
        row?.action ??
        row?.['concept:name'] ??
        row?.['concept_name'] ??
        row?.Activity ??
        row?.name ??
        ''

      const timestamp =
        (mappingTimestampKey ? row?.[mappingTimestampKey] : undefined) ??
        row?.timestamp ??
        row?.['time:timestamp'] ??
        row?.time ??
        row?.date ??
        row?.ts ??
        ''

      const resource =
        (mappingResourceKey ? row?.[mappingResourceKey] : undefined) ??
        row?.resource ??
        row?.actor ??
        row?.['org:resource'] ??
        row?.res ??
        ''

      const satisfied = row?.['Satisfied?'] ?? row?.satisfied ?? row?.status ?? ''
      return { activity, timestamp, resource, satisfied }
    })

    // Derive a simple status label: SAT if all SAT, NSAT if all NSAT, else mixed.
    const satValues = normalizedEvents.map((e) => String(e.satisfied || '').toUpperCase())
    const nonEmpty = satValues.filter(Boolean)
    const status =
      nonEmpty.length === 0
        ? ''
        : nonEmpty.every((v) => v === 'SAT')
          ? 'SAT'
          : nonEmpty.every((v) => v !== 'SAT')
            ? 'NSAT'
            : 'mixed'

    deviations.value = null
    trace.value = {
      case_id: caseIdToLoad,
      status,
      events: normalizedEvents,
    }

    const allActivities = normalizedEvents.map((e) => e.activity).filter(Boolean)
    const shownActivities = allActivities.slice(0, 10)
    const remainingCount = Math.max(allActivities.length - shownActivities.length, 0)

    emit('traceLoaded', {
      caseId: caseIdToLoad,
      activities: shownActivities,
      remaining: remainingCount,
    })
  } catch (err) {
    if (err.name === 'AbortError') return
    console.error('Failed to load trace', err)
    trace.value = null
  }
}

function formatTimestamp(ts) {
  try {
    return new Date(ts).toLocaleString()
  } catch {
    return ts
  }
}

// Breakpoint handling
function setBreakpoint(idx) {
  if (!trace.value || !trace.value.events) return
  if (idx < 0 || idx >= trace.value.events.length) return
  breakpointIndex.value = idx
}

async function pointOutBreakpoint() {
  const caseId = trace.value?.case_id || props.caseId
  if (!caseId) return

  breakpointLoading.value = true
  breakpointInfo.value = null
  breakpointError.value = ''
  breakpointIndex.value = null

  try {
    const data = await apiRequest(
      `${API_BASE}/evaluate/find-breaking-point-for-case-${encodeURIComponent(caseId)}`
    )
    if (typeof data?.index_in_trace !== 'number' || !data?.activity_name) {
      breakpointError.value = 'No breaking point returned.'
      return
    }
    breakpointInfo.value = data
    setBreakpoint(data.index_in_trace)
  } catch (e) {
    breakpointError.value = e?.message || 'Failed to retrieve breaking point.'
  } finally {
    breakpointLoading.value = false
  }
}

function openVariantsDialog() {
  const caseId = trace.value?.case_id || props.caseId
  if (!caseId) return
  selectedCategory.value = 'all'
  isCategoryDialogOpen.value = true
}

function confirmCategory() {
  const caseId = trace.value?.case_id || props.caseId
  if (!caseId) return
  emit('open-variants', { entry: caseId, category: selectedCategory.value })
  isCategoryDialogOpen.value = false
}

function cancelDialogCategory() {
  isCategoryDialogOpen.value = false
}
</script>

<style scoped>
.trace-root {
  height: 100%;
  min-height: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.trace-body {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  padding: 0 14px 14px;
  box-sizing: border-box;
}

.trace-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 0 0 6px;
  box-sizing: border-box;
  scrollbar-gutter: stable;
}

.trace-loading {
  padding: 16px;
}

.breakpoint-panel {
  position: absolute;
  right: 12px;
  top: 12px;
  background: white;
  border: 1px solid #0f172a;
  border-radius: 8px;
  padding: 10px;
  z-index: 40;
  width: 260px;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.12);
}

.bp-button {
  min-width: 10px;
  height: 40px;

  margin-top: 0%;

  font-size: 120%;
  font-weight: 600;

  border: none;
  border-radius: 12px;

  color: #0f172a;
  background: linear-gradient(135deg, #22d37a, #16b864);
  box-shadow: 0 6px 16px rgba(0, 0, 0, 0.12);
  letter-spacing: 0.4px;
}

.trace-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.trace-container {
  padding: 20px 24px;
  box-sizing: border-box;
}

.trace-actions {
  display: flex;
  gap: 10px;
  align-items: center;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  padding: 8px 10px;
  margin: 6px 0;
}

.trace-event-row {
  display: grid;
  grid-template-columns: 1fr max-content;
  gap: 16px;
  align-items: center;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  padding: 4px 6px;
  margin: 3px 0;
}

.trace-col-right {
  text-align: right;
  white-space: nowrap;
}

.bp-active {
  border-color: #ef4444;
  background: #fef2f2;
}

.bp-banner {
  margin: 8px 0 12px;
  padding: 8px 10px;
  border-radius: 6px;
  background: #eef2ff;
  color: #1f2937;
  border: 1px solid #c7d2fe;
}

.bp-error-wrapper {
  display: flex;
  justify-content: center; /* horizontal mittig */
  margin: 12px 0 16px;
}

.bp-banner.error {
  background: #fef2f2;
  color: #991b1b;
  border-color: #fecaca;
}

.trace-header-row {
  display: grid;
  grid-template-columns: 1fr max-content;
  gap: 16px;
  color: #6b7280;
  font-size: 12px;
  margin: 10px 0 6px;
  padding: 0;
}

.trace-header-left,
.trace-header-right {
  font-weight: 600;
}

.trace-header-right {
  text-align: right;
  white-space: nowrap;
}

ul {
  list-style: none;
  padding: 0;
  margin: 0;
}

.category-dialog-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.45);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1500;
}

.category-dialog {
  background: #ffffff;
  padding: 16px 20px;
  border-radius: 12px;
  box-shadow: 0 18px 40px rgba(15, 23, 42, 0.4);
  min-width: 320px;
  max-width: 400px;
}

.category-dialog h3 {
  margin: 0 0 12px;
  font-size: 1rem;
  font-weight: 600;
  color: black;
}

.category-dialog-label {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 16px;
  color: black;
}

.category-dialog-label select {
  flex: 1;
}

.category-dialog-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

.category-dialog-actions button {
  padding: 6px 12px;
  border-radius: 6px;
  border: 1px solid #e5e7eb;
  cursor: pointer;
}
</style>
