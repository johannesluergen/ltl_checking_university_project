<template>
  <div v-if="!props.caseId && props.cases && props.cases.length && !trace">
    <h3>All Cases</h3>
    <ul>
      <li v-for="(c, i) in props.cases" :key="i" style="margin-bottom:6px">
        <button @click.prevent="loadTrace(resolveCaseIdFromEntry(c))">View {{ resolveCaseIdFromEntry(c) }}</button>
        <span style="margin-left:8px">- {{ c['Satisfied?'] || c.satisfied || c.status || '' }}</span>
      </li>
    </ul>
  </div>

  <div v-if="trace">
    <!-- Header -->
    <header>
      <strong>Case:</strong> {{ trace.case_id }}
      |
      <strong>Status:</strong>
      <span>{{ trace.status }}</span>
        <Button
          class="bp-button"
          style="float:right"
          label="Point out breakpoint"
          @click="pointOutBreakpoint"
        />
    </header>

    <!-- Timeline -->
    <ul>
      <li
        v-for="(event, index) in trace.events"
        :key="index"
        class="trace-event-row"
      >
        <div>
          <strong>{{ index + 1 }}.</strong>
          {{ event.activity }}
        </div>

        <div>
          <small>{{ formatTimestamp(event.timestamp) }}</small>
          <span v-if="event.resource"> — {{ event.resource }}</span>
          <Button
            class="bp-inline"
            style="margin-left:8px"
            label="BP"
            severity="info"
            @click.stop="setBreakpoint(index)"
            aria-label="Mark breakpoint at this activity"
          />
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
      <li
        v-for="(d, i) in deviations"
        :key="i"
      >
        <span v-if="d.type === 'normal'">
            {{ d.activity }}
        </span>

        <span v-else-if="d.type === 'missing'">
            Missing: {{ d.activity }}
        </span>

        <span v-else-if="d.type === 'extra'">
            Extra: {{ d.activity }}
        </span>

        <span v-else>
            Expected: {{ d.expected }} → Found: {{ d.actual }}
        </span>
      </li>
    </ul>
  </div>
</template>

<script setup>
  import Button from 'primevue/button'
  import { defineProps, computed, ref, watch, onUnmounted } from 'vue'

    const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api'

    const props = defineProps({
      caseId: {
        type: String,
        required: false
      },
      cases: {
        type: Array,
        required: false,
        default: () => []
      }
    })

    const trace = ref(null)
    const deviations = ref(null)
    const breakpointIndex = ref(null)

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
        const url = `${API_BASE}/evaluate/trace-view-of-case-${encodeURIComponent(caseIdToLoad)}`
        const resp = await fetch(url, { headers: { 'Accept': 'application/json' }, signal })
        if (!resp.ok) {
          const text = await resp.text().catch(() => '')
          throw new Error(`Request failed: ${resp.status} ${resp.statusText} - ${text}`)
        }
        const data = await resp.json().catch(() => null)

        // Normalize two supported shapes:
        // 1) Backend returns an array of rows: [{ case_id, activity, timestamp, resource, 'Satisfied?' }, ...]
        // 2) Backend returns an object { case_id, events: [...] }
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

    function formatTimestamp(ts) {
        try {
            return new Date(ts).toLocaleString()
        } catch {
            return ts
        }
    }
    
    function duration(prev, curr) {
        return (new Date(curr) - new Date(prev)) / 1000
    }

    function resolveCaseIdFromEntry(entry) {
      return (
        entry?.case_id ?? entry?.caseId ?? entry?.['case:concept:name'] ?? entry?.case ?? entry?.id ?? 'Unknown'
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
</script>

<style scoped>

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
  box-shadow: 0 8px 24px rgba(0,0,0,0.12);
}

.bp-button {
  font-size: 0.9rem;
}

.bp-inline >>> button,
.bp-inline {
  min-width: 36px;
  padding: 0.25rem 0.6rem;
}

.trace-event-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
}


</style>