<template>
  <div class="visualize">
    <h2>Evaluation results</h2>
    <p class="sub">Default rule: even cases satisfy the rule (green), odd cases do not (red).</p>
    <p v-if="props.error" class="error">{{ props.error }}</p>
    <div v-else-if="props.loading" class="empty">Please wait, traces will appear shortly.</div>
    <div v-else-if="props.cases.length" class="cases">
      <div v-for="entry in props.cases" :key="entryKey(entry)" class="case-card">
        <div class="case-header">Case ID: {{ resolveCaseId(entry) }}</div>
        <div class="status" :class="statusClass(entry)">{{ statusLabel(entry) }}</div>
      </div>
    </div>
    <div v-else class="empty">No cases satisfy the current rule yet.</div>
  </div>
</template>

<script setup>
import { defineProps, computed } from 'vue'

const props = defineProps({
  file: String,
  mapping: Object,
  cases: Array,
  error: String,
  loading: Boolean,
})

const caseKey = computed(() => props.mapping?.caseId || 'case_id')

function resolveCaseId(entry) {
  return (
    entry[caseKey.value] ??
    entry.case_id ??
    entry['case:concept:name'] ??
    entry['concept:name'] ??
    'Unknown'
  )
}

function statusValue(entry) {
  return entry['Satisfied?'] || entry.satisfied || entry.status || ''
}

function statusClass(entry) {
  return statusValue(entry) === 'SAT' ? 'sat' : 'nsat'
}

function statusLabel(entry) {
  return statusValue(entry) === 'SAT' ? 'Green (SAT)' : 'Red (NSAT)'
}

function entryKey(entry) {
  return `${resolveCaseId(entry)}-${statusValue(entry)}`
}
</script>

<style scoped>
.visualize {
  max-width: 900px;
  margin: 30px auto;
  color: black;
}
h2 {
  margin-bottom: 6px;
}
.sub {
  margin: 0 0 16px;
  color: #555;
}
.cases {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.case-card {
  border: 1px solid #e5e7eb;
  border-radius: 10px;
  padding: 12px;
  background: #fff;
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.case-header {
  font-weight: 600;
}
.status {
  padding: 4px 10px;
  border-radius: 999px;
  font-weight: 600;
  font-size: 13px;
  color: #fff;
}
.status.sat {
  background: #16a34a;
}
.status.nsat {
  background: #dc2626;
}
.error {
  color: #b91c1c;
}
.empty {
  color: #6b7280;
}
</style>
