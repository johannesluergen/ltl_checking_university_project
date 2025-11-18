<template>
  <Dialog
    v-model:visible="visible"
    modal
    header="Guide"
    :style="{ width: '50vw', height: '80vh' }"
    appendTo="body"
  >
    <div class="format-markdown">
      {{ guideText }}
    </div>
  </Dialog>
</template>

<script setup>
import { defineProps, computed } from 'vue'
import Dialog from 'primevue/dialog'
import guideText from '@/assets/user_manual.md?raw'

console.log(guideText)

const props = defineProps({
  guideVisible: Boolean,
})

const emit = defineEmits(['update:guideVisible'])

const visible = computed({
  get: () => props.guideVisible,
  set: (value) => emit('update:guideVisible', value),
})
</script>

<style scoped>
.p-dialog-content {
  padding: 2rem;
  max-height: 60vh;
  overflow-y: auto;
}
.p-dialog-header {
  font-size: 1.25rem;
  font-weight: 600;
  color: #333;
  border-bottom: 1px solid #eee;
  padding: 1rem 2rem;
}

.format-markdown {
  white-space: pre-wrap;
  word-break: break-word;
  overflow-wrap: break-word;
  overflow-x: hidden;
  overflow-y: auto;
  max-height: 100%;
  font-family: monospace;
  font-size: 1rem;
  line-height: 1.5;
}
</style>
