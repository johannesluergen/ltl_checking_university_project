<template>
  <div class="visualize">
    <h2>Upload completed successfully</h2>
    <p class="sub">Preview of process traces (first 50 cases)</p>
    <p v-if="props.error" class="error">{{ props.error }}</p>
    <div v-if="props.cases.length" class="cases">
      <div v-for="c in props.cases" :key="c.case_id" class="case-card">
        <div class="case-header">Case ID: {{ c.case_id }}</div>
        <div class="activities">
          <span v-for="(a, idx) in c.activities" :key="idx" class="activity">{{ a }}</span>
        </div>
      </div>
    </div>
    <div v-else-if="!error" class="empty">No cases to display.</div>
  </div>
</template>

<script setup>
import { defineProps } from 'vue'

const props = defineProps({
  file: String,
  mapping: Object,
  cases: Array,
  error: String,
})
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
}
.case-header {
  font-weight: 600;
  margin-bottom: 8px;
}
.activities {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.activity {
  background: #eef2ff;
  color: #1f2937;
  padding: 4px 8px;
  border-radius: 6px;
  font-size: 12px;
}
.error {
  color: #b91c1c;
}
.empty {
  color: #6b7280;
}
</style>
