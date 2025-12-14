<template>
  <div class="trace-root">
    <div class="trace-toolbar" v-if="trace || props.caseId">
      <div class="trace-meta">
        <strong>Case:</strong> {{ trace?.case_id ?? props.caseId }}
        <span class="sep">|</span>
        <strong>Status:</strong> {{ trace?.status ?? '-' }}
      </div>

      <div class="trace-actions">
        <Button class="bp-button" label="View Variants" @click="clickOnCase" />
        <Button class="bp-button" label="Point out breakpoint" @click="pointOutBreakpoint" />
      </div>
    </div>

    <div class="scrollcontent">
      <div v-if="!props.caseId && props.cases?.length && !trace">
        <h3>All Cases</h3>
        <ul>
          <li v-for="(c, i) in props.cases" :key="i" style="margin-bottom: 6px">
            <button @click.prevent="loadTrace(resolveCaseIdFromEntry(c))">
              View {{ resolveCaseIdFromEntry(c) }}
            </button>
            <span style="margin-left: 8px"
              >- {{ c['Satisfied?'] || c.satisfied || c.status || '' }}</span
            >
          </li>
        </ul>
      </div>

      <div v-else-if="trace">
        <ul class="trace-list">
          <li v-for="(event, index) in trace.events" :key="index" class="trace-event-row">
            <div>
              <strong>{{ index + 1 }}.</strong> {{ event.activity }}
            </div>

            <div class="trace-right">
              <small>{{ formatTimestamp(event.timestamp) }}</small>
              <span v-if="event.resource"> — {{ event.resource }}</span>
              <Button
                class="bp-inline"
                label="BP"
                severity="info"
                @click.stop="setBreakpoint(index)"
              />
            </div>
          </li>
        </ul>

        <div v-if="deviations" class="deviation">
          <h3>Deviation View</h3>
          <ul>
            <li v-for="(d, i) in deviations" :key="i">
              <span v-if="d.type === 'normal'">{{ d.activity }}</span>
              <span v-else-if="d.type === 'missing'">Missing: {{ d.activity }}</span>
              <span v-else-if="d.type === 'extra'">Extra: {{ d.activity }}</span>
              <span v-else>Expected: {{ d.expected }} → Found: {{ d.actual }}</span>
            </li>
          </ul>
        </div>
      </div>

      <div v-else class="empty">
        <em>Loading trace…</em>
      </div>
    </div>

    <!-- Category Selection bleibt als overlay -->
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
  </div>
</template>

<script setup>
import Button from 'primevue/button'
import { defineProps, ref, watch, onUnmounted } from 'vue'

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api'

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
})

const trace = ref(null)
const deviations = ref(null)
const breakpointIndex = ref(null)
const isCategoryDialogOpen = ref(false)
const selectedCategory = ref('all')

let controller = null

const emit = defineEmits(['open-variants', 'close'])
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
    const url = `${API_BASE}/evaluate/trace-view-of-case-${encodeURIComponent(caseIdToLoad)}`
    const resp = await fetch(url, { headers: { Accept: 'application/json' }, signal })
    if (!resp.ok) {
      const text = await resp.text().catch(() => '')
      throw new Error(`Request failed: ${resp.status} ${resp.statusText} - ${text}`)
    }
    const data = await resp.json().catch(() => ({}))

    const normalized = { ...data }
    normalized.case_id =
      data.case_id ?? data.caseId ?? data['case:concept:name'] ?? data.case ?? data.id
    normalized.status = data.status ?? data['Satisfied?'] ?? data.satisfied

    normalized.events = (data.events || []).map((ev) => {
      const e = { ...ev }
      e.activity =
        e.activity ?? e['concept:name'] ?? e['concept_name'] ?? e['Activity'] ?? e.name ?? ''
      e.timestamp = e.timestamp ?? e['time:timestamp'] ?? e.time ?? e.date ?? e.ts
      e.resource = e.resource ?? e['org:resource'] ?? e['resource'] ?? e.res
      return e
    })

    // deviations may be provided by backend or absent
    deviations.value = data.deviations ?? null

    trace.value = normalized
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

function resolveCaseIdFromEntry(entry) {
  return (
    entry?.case_id ??
    entry?.caseId ??
    entry?.['case:concept:name'] ??
    entry?.case ??
    entry?.id ??
    'Unknown'
  )
}

// Breakpoint handling
function setBreakpoint(idx) {
  if (!trace.value || !trace.value.events) return
  if (idx < 0 || idx >= trace.value.events.length) return
  breakpointIndex.value = idx
}

function pointOutBreakpoint() {
  // Prefer a deviation-based breakpoint if available
  if (deviations.value && Array.isArray(deviations.value) && deviations.value.length) {
    // Try to find a deviation that maps to an event index
    const dev = deviations.value[0]
    if (dev && typeof dev.index === 'number') {
      setBreakpoint(dev.index)
      return
    }
    // fallback: if deviation lists activity names, try to match first
    if (dev && dev.activity) {
      const idx = trace.value.events.findIndex((e) => e.activity === dev.activity)
      if (idx >= 0) {
        setBreakpoint(idx)
        return
      }
    }
  }

  // Fallback: choose the last event as the breakpoint
  if (trace.value && trace.value.events && trace.value.events.length) {
    setBreakpoint(trace.value.events.length - 1)
  }
}

function clickOnCase() {
  isCategoryDialogOpen.value = true
  selectedCategory.value = 'all'
}

function confirmCategory() {
  const caseId = trace.value?.case_id ?? props.caseId
  if (!caseId) return

  emit('open-variants', { entry: caseId, category: selectedCategory.value })
  isCategoryDialogOpen.value = false
}

function cancelDialogCategory() {
  isCategoryDialogOpen.value = false
}
</script>

<style scoped>
.scrollcontent {
  flex: 1;
  overflow-y: auto;
  padding: 8px 10px 12px;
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
  height: 50px;

  margin-top: 3%;

  font-size: 120%;
  font-weight: 600;

  border: none;
  border-radius: 18px;

  color: #0f172a;
  background: linear-gradient(135deg, #22d37a, #16b864);
  box-shadow: 0 6px 16px rgba(0, 0, 0, 0.12);
  letter-spacing: 0.4px;
}
.trace-event-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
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
