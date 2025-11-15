<template>
  <aside :class="{ is_expanded: is_expanded }">
    <div class="sidebar-header">
      <h2 v-if="is_expanded">Menu</h2>
      <div class="menu-toggle-wrap">
        <button class="menu-toggle" @click="ToggleMenu">
          <span class="material-icons" :class="{ rotated: is_expanded }">
            keyboard_double_arrow_right
          </span>
        </button>
      </div>
    </div>

    <div class="Change-Event-Log-Button">
      <Button
        v-if="is_expanded"
        class="open-upload"
        label="Change Event-Log"
        @click="uploadVisible = true"
      />
      <Dialog
        v-model:visible="uploadVisible"
        modal
        header="Upload Event-Log"
        :style="{ width: '30vw' }"
      >
        <UploadWindow :navigateAfterUpload="false" @uploaded="handleUploaded" />
      </Dialog>
    </div>

    <nav class="menu-items">
      <li><a href="#" class="menu-link" @click.prevent="guideVisible = true">User manual</a></li>
    </nav>

    <Guide v-model:guideVisible="guideVisible" />
  </aside>
</template>

<script setup>
import { ref } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import UploadWindow from '@/components/UploadWindow.vue'
import Guide from '@/components/AppGuide.vue'

const guideVisible = ref(false)
const is_expanded = ref(false)
const uploadVisible = ref(false)

const emit = defineEmits(['uploadedEventLog'])

const ToggleMenu = () => {
  is_expanded.value = !is_expanded.value
}

function handleUploaded(payload) {
  uploadVisible.value = false
  emit('uploadedEventLog', payload)
}
</script>

<style>
aside {
  display: flex;
  flex-direction: column;
  width: 60px;
  min-height: 100vh;
  padding: 1rem;
  background-color: #f4f4f4;
  color: #333;
  transition: width 0.3s ease;
  box-shadow: 2px 0 8px rgba(0, 0, 0, 0.1);
  overflow: hidden;
  position: fixed;
  top: 0;
  left: 0;
  height: 100vh;
  z-index: 1000;
}

aside.is_expanded {
  width: 250px;
}

.sidebar-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  text-decoration: underline;
}

.menu-toggle-wrap {
  display: flex;
  align-items: center;
}

.menu-toggle {
  background: none;
  border: none;
  cursor: pointer;
  padding: 0.3rem;
  transition: transform 0.3s ease;
}

.menu-toggle:hover {
  background-color: rgba(0, 0, 0, 0.05);
  border-radius: 4px;
}

.material-icons {
  font-size: 24px;
  transition: transform 0.3s ease;
  color: black;
}

.material-icons.rotated {
  transform: rotate(180deg);
}

.Change-Event-Log-Button {
  position: fixed;
  bottom: 20px;
  left: 50px;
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

.menu-items {
  font-size: 2rem;
  font-weight: 700;
  margin-bottom: 1rem;
  list-style: none;
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.3s ease;
}

.menu-list {
  list-style: none;
  padding-left: 50px;
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.3s ease;
}

aside.is_expanded .menu-items,
aside.is_expanded .menu-list {
  opacity: 1;
  pointer-events: auto;
}

.menu-link {
  font-size: 1.2rem;
  color: #333;
  text-decoration: none;
}

.menu-link:hover {
  text-decoration: underline;
}
</style>
