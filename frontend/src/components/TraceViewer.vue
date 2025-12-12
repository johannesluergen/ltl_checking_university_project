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
    </header>

    <!-- Timeline -->
    <ul>
      <li
        v-for="(event, index) in trace.events"
        :key="index"
      >
        <div>
          <strong>{{ index + 1 }}.</strong>
          {{ event.activity }}
        </div>

        <div>
          <small>{{ formatTimestamp(event.timestamp) }}</small>
          <span v-if="event.resource"> — {{ event.resource }}</span>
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
    import Dialog from 'primevue/dialog'
    import axios from 'axios'
    import { defineProps, computed, ref, onMounted, defineEmits, watch } from 'vue'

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

    watch(
        () => props.caseId,
        async (newCaseId) => {
          if (!newCaseId) {
            trace.value = null
            return
          }

          await loadTrace(newCaseId)
        },
        { immediate: true }
    )

      async function loadTrace(caseIdToLoad) {
        try {
          const res = await axios.get(`${API_BASE}/trace/${caseIdToLoad}`)
          const data = res.data || {}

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

          trace.value = normalized
        } catch (err) {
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
</script>

<style scoped>

</style>