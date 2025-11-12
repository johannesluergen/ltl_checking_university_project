<template>
  <div class="visualize">
    <h2>Upload completed successfully</h2>
    <p class="sub">Preview of process traces (first 50 cases)</p>
    <p v-if="error" class="error">{{ error }}</p>
    <div v-if="cases.length" class="cases">
      <div v-for="c in cases" :key="c.case_id" class="case-card">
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
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()
const error = ref('')
const cases = ref([])

onMounted(async () => {
  const file = route.query.file
  if (!file) {
    error.value = 'Missing file reference.'
    return
  }
  const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api'
  try {
    const resp = await fetch(`${API_BASE}/eventlog/preview?file=${encodeURIComponent(file)}`)
    const data = await resp.json().catch(() => null)
    if (!resp.ok) {
      error.value = data?.detail || data?.message || 'Failed to load preview.'
      return
    }
    cases.value = Array.isArray(data?.cases) ? data.cases : []
  } catch (e) {
    console.error('Preview fetch failed:', e)
    error.value = 'Network error while fetching preview.'
  }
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
