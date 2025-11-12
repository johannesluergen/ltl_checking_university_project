<template>
  <div class="map-container">
    <h2>Map Columns</h2>
    <p class="hint">Select which columns represent each required field.</p>

    <div class="row">
      <label>Case ID</label>
      <select v-model="caseId">
        <option disabled value="">Select…</option>
        <option v-for="c in columns" :key="`case-${c}`" :value="c">{{ c }}</option>
      </select>
    </div>
    <div class="row">
      <label>Activity</label>
      <select v-model="activity">
        <option disabled value="">Select…</option>
        <option v-for="c in columns" :key="`act-${c}`" :value="c">{{ c }}</option>
      </select>
    </div>
    <div class="row">
      <label>Timestamp</label>
      <select v-model="timestamp">
        <option disabled value="">Select…</option>
        <option v-for="c in columns" :key="`time-${c}`" :value="c">{{ c }}</option>
      </select>
    </div>
    <div class="row">
      <label>Resource</label>
      <select v-model="resource">
        <option disabled value="">Select…</option>
        <option v-for="c in columns" :key="`res-${c}`" :value="c">{{ c }}</option>
      </select>
    </div>

    <p v-if="error" class="error">{{ error }}</p>
    <div class="actions">
      <button class="primary" :disabled="submitting" @click="apply">Apply Mapping</button>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'

const route = useRoute()
const router = useRouter()

const columns = ref([])
const file = ref('')
const fileType = ref('')
const error = ref('')
const submitting = ref(false)

const caseId = ref('')
const activity = ref('')
const timestamp = ref('')
const resource = ref('')

onMounted(() => {
  const qsFile = route.query.file
  const qsType = route.query.type
  if (qsFile && qsType) {
    file.value = String(qsFile)
    fileType.value = String(qsType)
  }
  try {
    const stored = sessionStorage.getItem('uploadColumns')
    if (stored) {
      const arr = JSON.parse(stored)
      if (Array.isArray(arr)) {
        columns.value = arr
      }
    }
  } catch (err) {
    console.error('Failed to read stored columns', err)
  }
})

async function apply() {
  error.value = ''
  if (!file.value || !fileType.value) {
    error.value = 'Missing file info from upload.'
    return
  }
  if (!caseId.value || !activity.value || !timestamp.value || !resource.value) {
    error.value = 'Please select all required mappings.'
    return
  }

  const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api'
  const payload = {
    file: file.value,
    file_type: fileType.value,
    mapping: {
      case_id: caseId.value,
      activity: activity.value,
      timestamp: timestamp.value,
      resource: resource.value,
    },
  }
  submitting.value = true
  try {
    const resp = await fetch(`${API_BASE}/eventlog/map`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    })
    const data = await resp.json().catch(() => null)
    if (!resp.ok) {
      error.value = data?.detail || data?.message || 'Failed to apply mapping.'
      submitting.value = false
      return
    }
    sessionStorage.removeItem('uploadColumns')
    if (data?.stored_file) {
      router.push({ path: '/visualize', query: { file: data.stored_file } })
    } else {
      router.push('/app')
    }
  } catch (e) {
    console.error('Mapping request failed:', e)
    error.value = 'Network error while applying mapping.'
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.map-container {
  max-width: 560px;
  margin: 40px auto;
  padding: 24px;
  background: white;
  color: black;
  border: 1px solid #e5e7eb;
  border-radius: 12px;
  box-shadow: 0 6px 18px rgba(0, 0, 0, 0.06);
}
h2 {
  margin: 0 0 8px;
}
.hint {
  margin: 0 0 18px;
  color: #555;
}
.row {
  display: flex;
  align-items: center;
  gap: 12px;
  margin: 10px 0;
}
label {
  width: 110px;
}
select {
  flex: 1;
  padding: 8px 10px;
}
.actions {
  margin-top: 20px;
}
.primary {
  padding: 10px 18px;
  background: #16b864;
  color: #0f172a;
  border: none;
  border-radius: 8px;
  cursor: pointer;
}
.primary:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
.error {
  color: #b91c1c;
}
</style>
