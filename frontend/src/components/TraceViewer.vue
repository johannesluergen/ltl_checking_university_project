<template>
  <div v-if="!props.caseId && props.cases && props.cases.length && !trace">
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

  <div v-if="trace">
    <!-- Header -->
    <header class="trace-header">
      <div class="trace-header-left">
        <strong>Case:</strong>
        <span class="case-id">{{ trace.case_id }}</span>
        <span class="sep">|</span>
        <strong>Status:</strong>
        <span class="status-value">{{ trace.status }}</span>
      </div>
      <div class="trace-header-right">
        <Button
          class="bp-button"
          label="Point out breakpoint"
          :disabled="breakpointLoading"
          @click="pointOutBreakpoint"
        />
      </div>
    </header>
    <div v-if="breakpointInfo" class="bp-banner">
      Breaking point: {{ breakpointInfo.activity_name }} (step
      {{ breakpointInfo.index_in_trace + 1 }})
    </div>
    <div v-else-if="breakpointError" class="bp-banner error">
      {{ breakpointError }}
    </div>

    <div v-if="breakpointLoading" class="bp-status">Locating breakpoint…</div>
    <div v-else-if="breakpointError" class="bp-error">{{ breakpointError }}</div>

    <!-- Breakpoint info panel -->
    <div v-if="breakpointInfo" class="breakpoint-panel">
      <div class="bp-panel-header">
        <strong>Breakpoint</strong>
        <button class="bp-close" @click="breakpointIndex = null">✕</button>
      </div>
      <div class="bp-panel-body">
        <div class="bp-field"><strong>Activity:</strong> {{ breakpointInfo.activity }}</div>
        <div class="bp-field"><strong>Resource:</strong> <span class="bp-resource">{{ breakpointInfo.resource ?? '-' }}</span></div>
        <div class="bp-field"><strong>Timestamp:</strong> {{ formatTimestamp(breakpointInfo.timestamp) }}</div>
        <div v-if="breakpointInfo.durationFromPrev !== null" class="bp-field"><strong>Duration from prev:</strong> {{ breakpointInfo.durationFromPrev }}s</div>
      </div>
    </div>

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
        :class="{ 'breakpoint-row': breakpointIndex === index }"
        :ref="(el) => (eventRefs[index] = el)"
      >
        <div class="event-main">
          <!-- <div v-if="event.resource" class="event-resource">{{ event.resource }}</div> -->
          <div class="event-activity"><strong>{{ index + 1 }}.</strong> {{ event.activity }}</div>
        </div>

        <div class="event-meta">
          <small class="event-timestamp">{{ formatTimestamp(event.timestamp) }}</small>
        </div>
      </li>
    </ul>
  </div>

  <div v-else>
    <em>No Trace Loaded</em>
  </div>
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
</template>

<script setup>
  import Button from 'primevue/button'
  import { defineProps, ref, watch, onUnmounted, computed, nextTick } from 'vue'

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

const emit = defineEmits(['traceLoaded'])

const trace = ref(null)
const deviations = ref(null)
const breakpointIndex = ref(null)
const breakpointInfo = ref(null)
const breakpointError = ref('')
const breakpointLoading = ref(false)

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

    const normalizedEvents = rows.map((row) => {
      const activity =
        row?.activity ??
        row?.['concept:name'] ??
        row?.['concept_name'] ??
        row?.Activity ??
        row?.name ??
        ''
      const timestamp =
        row?.timestamp ?? row?.['time:timestamp'] ?? row?.time ?? row?.date ?? row?.ts ?? ''
      const resource = row?.resource ?? row?.['org:resource'] ?? row?.res ?? ''
      const satisfied = row?.['Satisfied?'] ?? row?.satisfied ?? row?.status ?? ''
      return { activity, timestamp, resource, satisfied }
    })

    const trace = ref(null)
    const deviations = ref(null)
    const breakpointIndex = ref(null)
    const breakpointLoading = ref(false)
    const breakpointError = ref(null)
    const eventRefs = ref([])

    const breakpointInfo = computed(() => {
      if (breakpointIndex.value === null || !trace.value || !trace.value.events) return null
      const idx = breakpointIndex.value
      const ev = trace.value.events[idx]
      if (!ev) return null
      const prev = idx > 0 ? trace.value.events[idx - 1] : null
      let dur = null
      try {
        if (prev && ev && prev.timestamp && ev.timestamp) {
          dur = Math.round((new Date(ev.timestamp) - new Date(prev.timestamp)) / 1000)
        }
      } catch {}
      return {
        index: idx,
        activity: ev.activity,
        timestamp: ev.timestamp,
        resource: ev.resource,
        durationFromPrev: dur,
      }
    })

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

    async function loadTrace(caseIdToLoad, signal) {
      try {
        const url = `${API_BASE}/evaluate/trace-view-of-case-${encodeURIComponent(caseIdToLoad)}`
        const resp = await fetch(url, { headers: { 'Accept': 'application/json' }, signal })
        if (!resp.ok) {
          const text = await resp.text().catch(() => '')
          throw new Error(`Request failed: ${resp.status} ${resp.statusText} - ${text}`)
        }
        const data = await resp.json().catch(() => null)

        let normalized = { case_id: null, status: null, events: [] }

        if (Array.isArray(data)) {
          const rows = data
          if (rows.length > 0) {
            normalized.case_id =
              rows[0].case_id ?? rows[0].caseId ?? rows[0]['case:concept:name'] ?? rows[0].case ?? rows[0].id
            normalized.status = rows[0].status ?? rows[0]['Satisfied?'] ?? rows[0].satisfied
          }
          normalized.events = (rows || []).map((row) => {
            const e = {}
            e.activity =
              row.activity ?? row['concept:name'] ?? row['concept_name'] ?? row['Activity'] ?? row.name ?? ''
            e.timestamp = row.timestamp ?? row['time:timestamp'] ?? row.time ?? row.date ?? row.ts
            e.resource = row.resource ?? row['org:resource'] ?? row['resource'] ?? row.res
            return e
          })
          deviations.value = null
        } else if (data && typeof data === 'object') {
          normalized = { ...data }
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
          deviations.value = data.deviations ?? null
        } else {
          normalized = { case_id: caseIdToLoad, status: null, events: [] }
          deviations.value = null
        }

        trace.value = normalized
      } catch (err) {
        if (err?.name === 'AbortError') return
        console.error('Failed to load trace', err)
        trace.value = null
      }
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
        entry?.case_id ?? entry?.caseId ?? entry?.['case:concept:name'] ?? entry?.case ?? entry?.id ?? 'Unknown'
      )
    }

    // Breakpoint handling
    async function setBreakpoint(idx) {
      if (!trace.value || !trace.value.events) return
      if (idx < 0 || idx >= trace.value.events.length) return
      breakpointIndex.value = idx
      // wait for DOM to render the new state
      await nextTick()
      // remove previous highlights
      try {
        (eventRefs.value || []).forEach((el) => {
          if (el && el.classList) el.classList.remove('breakpoint-highlight')
        })
      } catch {}
      // highlight and scroll to selected event
      const el = (eventRefs.value || [])[idx]
      if (el) {
        try {
          if (el.classList) el.classList.add('breakpoint-highlight')
        } catch {}
        try {
          el.scrollIntoView({ block: 'center', behavior: 'smooth' })
        } catch (e) {
          try { el.scrollIntoView() } catch {}
        }
      }
    }

    async function pointOutBreakpoint() {
    // clear previous error
    breakpointError.value = null

    // if we already have deviations and they contain index info, use it immediately
    if (deviations.value && Array.isArray(deviations.value) && deviations.value.length) {
      const dev = deviations.value[0]
      if (dev && typeof dev.index === 'number') {
        setBreakpoint(dev.index)
        return
      }
      if (dev && dev.activity && trace.value && Array.isArray(trace.value.events)) {
        const idx = trace.value.events.findIndex((e) => e.activity === dev.activity)
        if (idx >= 0) {
          setBreakpoint(idx)
          return
        }
      }
    }

    if (!trace.value?.case_id) {
      const cid = props.caseId ?? null
      if (!cid) {
        if (trace.value && trace.value.events && trace.value.events.length) {
          setBreakpoint(trace.value.events.length - 1)
        }
        return
      }
    }

    const caseIdToQuery = trace.value?.case_id ?? props.caseId

    breakpointLoading.value = true
    let controllerLocal = new AbortController()
    try {
      const resp = await fetch(
        `${API_BASE}/evaluate/find-breaking-point-for-case-${encodeURIComponent(caseIdToQuery)}`,
        { signal: controllerLocal.signal, headers: { Accept: 'application/json' } }
      )
      if (!resp.ok) {
        const txt = await resp.text().catch(() => '')
        if (resp.status === 400) {
          try {
            const parsed = JSON.parse(txt)
            breakpointError.value = parsed.detail || parsed.message || txt || 'Finder not available for this case.'
          } catch {
            breakpointError.value = txt || 'Finder not available for this case.'
          }
        } else {
          breakpointError.value = `Breakpoint lookup failed: ${resp.status} ${resp.statusText}`
        }
        // fallback behaviour: keep previous logic (choose last event if any)
        if (trace.value && trace.value.events && trace.value.events.length) {
          setBreakpoint(trace.value.events.length - 1)
        }
        return
      }

      const data = await resp.json().catch(() => null)
      // backend returns { "index_in_trace": int, "activity_name": "..." }
      const idx = data?.index_in_trace ?? data?.index ?? null
      if (typeof idx === 'number') {
        setBreakpoint(idx)
        // optionally scroll into view or show UI; leave to existing UI handling
      } else if (data?.activity_name) {
        // try to match by activity name if index missing
        const match = trace.value?.events?.findIndex((e) => e.activity === data.activity_name)
        if (match >= 0) {
          setBreakpoint(match)
        } else {
          breakpointError.value = 'Finder returned activity name but could not match it in the trace.'
        }
      } else {
        breakpointError.value = 'Finder returned unexpected payload.'
      }
    } catch (err) {
      if (err?.name === 'AbortError') {
        breakpointError.value = 'Breakpoint lookup aborted.'
      } else {
        console.error('Finder error', err)
        breakpointError.value = 'Network error while looking up breakpoint.'
      }
    } finally {
      breakpointLoading.value = false
    }
}
</script>

<style scoped>
.trace-header {
display: flex;
justify-content: space-between;
align-items: center;
gap: 12px;
}
.trace-header-left {
display: flex;
align-items: center;
gap: 8px;
flex: 1 1 auto;
min-width: 0;
}
.trace-header-right {
flex: 0 0 auto;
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
}

.bp-button {
  font-size: 1rem;
  padding: 6px 10px;
  min-width: 140px;
}

.bp-status { font-size: .9rem; color: #0f172a; margin: 6px 0; }
.bp-error { font-size: .9rem; color: #b91c1c; margin: 6px 0; }

.bp-close {
  float: right;
  color: grey;
  font-weight: bold;;

  background: white;
  
  border: none;
  border-radius: 2px;
  text-align: center;
  padding-bottom: 2px;
}
.bp-close:hover{
  background: linear-gradient(90deg, #000000, #1a1a1a);
  
}

.trace-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.trace-event-row {
  display: grid;
  grid-template-columns: 1fr max-content;
  gap: 16px;
  align-items: center;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  padding: 8px 10px;
  margin: 6px 0;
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
  padding: 0 10px;
}

.trace-header-left,
.trace-header-right {
  font-weight: 600;
}

.trace-header-right {
  text-align: right;
  white-space: nowrap;
}

.breakpoint-highlight {
  background: rgba(99, 102, 241, 0.08);
  border-left: 3px solid rgba(99, 102, 241, 0.9);
  padding-left: 8px;
  border-radius: 4px;
}


</style>
