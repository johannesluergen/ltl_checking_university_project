<template>
  <div class="map-container">
    <h2>Map Columns</h2>
    <p class="hint">Select which columns represent each required field.</p>

    <div class="row">
      <label>Case ID</label>
      <select v-model="caseId">
        <option disabled value="">Select…</option>
        <option v-for="c in props.columns" :key="`case-${c}`" :value="c">{{ c }}</option>
      </select>
    </div>
    <div class="row">
      <label>Activity</label>
      <select v-model="activity">
        <option disabled value="">Select…</option>
        <option v-for="c in props.columns" :key="`act-${c}`" :value="c">{{ c }}</option>
      </select>
    </div>
    <div class="row">
      <label>Timestamp</label>
      <select v-model="timestamp">
        <option disabled value="">Select…</option>
        <option v-for="c in props.columns" :key="`time-${c}`" :value="c">{{ c }}</option>
      </select>
    </div>
    <div class="row">
      <label>Resource</label>
      <select v-model="resource">
        <option disabled value="">Select…</option>
        <option v-for="c in props.columns" :key="`res-${c}`" :value="c">{{ c }}</option>
      </select>
    </div>

    <p v-if="error" class="error">{{ error }}</p>
    <div class="actions">
      <Button class="primary" label="Apply Mapping" :disabled="submitting" @click="apply" />
    </div>
  </div>
</template>

<script setup>
import { defineProps, ref } from 'vue'
import Button from 'primevue/button'

const props = defineProps({
  file: String,
  fileType: String,
  columns: Array,
})

const emit = defineEmits(['mapped'])

const error = ref('')
const submitting = ref(false)

const caseId = ref('')
const activity = ref('')
const timestamp = ref('')
const resource = ref('')

async function apply() {
  error.value = ''
  if (!props.file || !props.fileType) {
    error.value = 'Missing file info from upload.'
    return
  }
  if (!caseId.value || !activity.value || !timestamp.value || !resource.value) {
    error.value = 'Please select all required mappings.'
    return
  }

  const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api'
  const payload = {
    file: props.file,
    file_type: props.fileType,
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
    console.log(data)
    if (!resp.ok) {
      error.value = data?.detail || data?.message || 'Failed to apply mapping.'
      submitting.value = false
      return
    }
    const returnedFile = data?.stored_file
    emit('mapped', {
      mapping: {
        caseId: caseId.value,
        activity: activity.value,
        timestamp: timestamp.value,
        resource: resource.value,
      },
      file: returnedFile,
    })

    sessionStorage.removeItem('uploadColumns')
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
  border-radius: 8px;
}
.actions {
  margin-top: 20px;
}
.primary {
  display: inline-block;
  padding: 10px 18px;
  background: linear-gradient(135deg, #22d37a, #16b864);
  color: #0f172a;
  font-weight: 600;
  border: none;
  border-radius: 8px;
  cursor: pointer;
  transition:
    transform 0.2s ease,
    box-shadow 0.2s ease;
  box-shadow: 0 10px 28px rgba(0, 0, 0, 0.18);
  letter-spacing: 0.3px;
}

.primary:hover {
  transform: translateY(-3px);
  box-shadow: 0 14px 34px rgba(0, 0, 0, 0.22);
}

.primary:active {
  transform: translateY(0);
  box-shadow: 0 6px 14px rgba(0, 0, 0, 0.18);
}
.primary:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
.error {
  color: #b91c1c;
}
</style>
