<template>
  <div
    class="dropzone"
    @dragover.prevent
    @dragenter.prevent="isOver = true"
    @dragleave.prevent="isOver = false"
    @drop.prevent="handleDrop"
    :class="{ over: isOver }"
  >
    <p>Please upload .XES or .CSV file</p>
    <input type="file" ref="fileInput" @change="handleFileSelect" hidden />
  </div>

  <p v-if="error" class="error">{{ error }}</p>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'

const allowedExtensions = ['xes', 'csv'] 

const isOver = ref(false)
const error = ref('')
const fileInput = ref(null)
const router = useRouter()

function validateFile(file) {
  const ext = file.name.split('.').pop().toLowerCase()
  if (!allowedExtensions.includes(ext)) {
    error.value = `Wrong type: .${ext}`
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

function processFile(file) {
  error.value = ''
  if (validateFile(file)) {
    router.push('/app')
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
  color: red;
  margin-top: 15px;
}

body {
  margin: 0;
  background-color: white;
}
</style>