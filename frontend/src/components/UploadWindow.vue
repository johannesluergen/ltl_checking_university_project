<template>
  <div
    class="dropzone"
    @dragover.prevent
    @dragenter.prevent="isOver = true"
    @dragleave.prevent="isOver = false"
    @drop.prevent="handleDrop"
    @click="triggerFileSelect"
    :class="{ over: isOver }"
  >
    <p>Please upload .XES or .CSV file</p>
    <input type="file" ref="fileInput" accept=".xes,.csv" @change="handleFileSelect" hidden />
  </div>

  <div v-if="error" :class="['error', { shake: shaking }]">{{ error }}</div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'

const allowedExtensions = ['xes', 'csv']

const isOver = ref(false)
const error = ref('')
const shaking = ref(false)
const fileInput = ref(null)
const router = useRouter()

function validateFile(file) {
  const ext = file.name.split('.').pop().toLowerCase()
  if (!allowedExtensions.includes(ext)) {
    error.value = `Wrong type: .${ext}`
    shaking.value = true
    setTimeout(() => {
      shaking.value = false
    }, 500)
    return false
  }
  return true
}

function handleDrop(event) {
  isOver.value = false
  const file = event.dataTransfer.files[0]
  if (!file) return
  processFile(file)
}

function handleFileSelect(event) {
  const file = event.target.files[0]
  if (!file) return
  processFile(file)
}

function triggerFileSelect() {
  fileInput.value?.click()
}

async function processFile(file) {
  error.value = ''
  if (!validateFile(file)) return

  const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api'
  const formData = new FormData()
  formData.append('file', file)

  try {
    const resp = await fetch(`${API_BASE}/eventlog/upload`, {
      method: 'POST',
      body: formData,
    })
    const data = await resp.json().catch(() => null)
    if (!resp.ok) {
      const detail = data?.detail || data?.message || 'Upload failed'
      error.value = detail
      return
    }
    // Expect mapping flow always
    if (data?.mapping_required && data?.temp_file && data?.file_type) {
      if (Array.isArray(data.columns)) {
        sessionStorage.setItem('uploadColumns', JSON.stringify(data.columns))
      } else {
        sessionStorage.removeItem('uploadColumns')
      }
      router.push({ path: '/map', query: { file: data.temp_file, type: data.file_type } })
    } else {
      error.value = 'Unexpected server response.'
    }
  } catch (e) {
    console.error('Upload failed:', e)
    error.value = 'Network error while uploading.'
  }
}
</script>

<style>
.p-dialog {
  background: white !important;
  border: 2px solid white !important;
  border-radius: 12px !important;
  color: black !important;
}

.p-dialog-content {
  background: white !important;
  color: black !important;
}

.dropzone {
  border: 2px dashed #888;
  border-radius: 10px;
  padding: 50px;
  text-align: center;
  cursor: pointer;
  transition: 0.2s;
  background-color: white;
  color: black;
}
.dropzone.over {
  border-color: #007bff;
  background: #eef5ff;
}
.error {
  color: white;
  background-color: #dd3434;
  border: 0px;
  text-align: center;
  border: 2px solid black;
  border-radius: 5px;

  margin-top: 2.5%;
  margin-left: auto;
  margin-right: auto;

  padding-top: 5px;
  padding-bottom: 5px;

  max-width: 30%;
}
.shake {
  animation: shake 0.5s ease-in-out;
}
@keyframes shake {
  0% {
    transform: translateX(0);
  }
  25% {
    transform: translateX(5px);
  }
  50% {
    transform: translateX(-5px);
  }
  75% {
    transform: translateX(5px);
  }
  100% {
    transform: translateX(0);
  }
}

.success {
  color: #16a34a;
  margin-top: 10px;
}

body {
  margin: 0;
  background-color: white;
}
</style>
