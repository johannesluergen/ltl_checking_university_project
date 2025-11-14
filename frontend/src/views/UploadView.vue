<template>
  <div class="center">
    <Button class="open-upload" label="Upload Event-Log" @click="uploadVisible = true" />

    <Dialog
      v-model:visible="uploadVisible"
      modal
      header="Upload Event-Log"
      :style="{ width: '30vw' }"
    >
      <UploadWindow :navigateAfterUpload="true" />
    </Dialog>
  </div>

  <div class="guide">
    <Button class="open-guide" label="Open user manual" @click="guideVisible = true" />
    <Dialog
      v-model:visible="guideVisible"
      modal
      header="Guide"
      :style="{ width: '50vw', height: '70vh' }"
    >
      <Guide />
    </Dialog>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import UploadWindow from '@/components/UploadWindow.vue'
import Guide from '@/components/AppGuide.vue'

const uploadVisible = ref(false)
const guideVisible = ref(false)
</script>

<style scoped>
.center {
  display: flex;
  justify-content: center;
  align-items: center;
  height: 70vh;
}
.open-upload {
  display: inline-block;
  padding: 26px 70px;
  background: linear-gradient(135deg, #22d37a, #16b864);
  color: #0f172a;
  font-size: 24px;
  font-weight: 600;
  border: none;
  border-radius: 18px;
  cursor: pointer;
  transition:
    transform 0.2s ease,
    box-shadow 0.2s ease;
  box-shadow: 0 10px 28px rgba(0, 0, 0, 0.18);
  letter-spacing: 0.3px;
}

.open-upload:hover {
  transform: translateY(-3px);
  box-shadow: 0 14px 34px rgba(0, 0, 0, 0.22);
}

.open-upload:active {
  transform: translateY(0);
  box-shadow: 0 6px 14px rgba(0, 0, 0, 0.18);
}

.open-guide {
  display: inline-block;
  margin-top: 20px;
  padding: 10px 30px;
  background: white;
  color: black;
  font-size: 18px;
  font-weight: 500;
  border: none;
  border-radius: 15px;
  cursor: pointer;
  transition: all 0.25s ease;
  box-shadow: 0 6px 16px rgba(0, 0, 0, 0.12);
  letter-spacing: 0.4px;
}

.open-guide:hover {
  background: #f0f0f0;
  transform: translateY(-2px);
  box-shadow: 0 10px 22px rgba(0, 0, 0, 0.16);
}

.guide {
  display: flex;
  justify-content: center;
}

body {
  background-color: white;
}
</style>
