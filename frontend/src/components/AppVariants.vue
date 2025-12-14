<template>
  <div class="dialog-backdrop" @click.self="$emit('close')">
    <div class="dialog-window">
      <div class="scrollcontainer">
        <div class="BoxName">
          Variants for Case: {{ caseLabel }}
          <button class="close" @click="$emit('close')">✕</button>
        </div>

        <div class="scrollcontent">
          <div v-if="error" class="error">{{ error }}</div>
          <div v-else-if="loading" class="empty">Please wait, cases will appear shortly.</div>
          <div v-else-if="variants.length === 0" class="empty">No variants for this trace.</div>
          <div v-else class="cases">
            <div
              v-for="(entry, index) in variants"
              :key="entry.ref_case_id ?? entry.case_id ?? index"
              class="case-card"
            >
              <div class="case-header">Case ID: {{ resolveCaseId(entry) }}</div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
defineProps({
  caseEntry: {
    type: Object,
    default: null,
  },
  caseLabel: {
    type: String,
    default: 'Unknown',
  },
  variants: {
    type: Array,
    default: () => [],
  },
  error: String,
  loading: Boolean,
})

const resolveCaseId = (entry) => {
  if (!entry) return 'Unknown'
  if (typeof entry === 'string') return entry
  return entry.ref_case_id ?? entry.case_id ?? entry['case:concept:name'] ?? 'Unknown'
}
</script>

<style scoped>
.dialog-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.55);
  display: flex;
  justify-content: center;
  align-items: center;
  z-index: 2000;
}

.dialog-window {
  background: white;
  border-radius: 12px;
  padding: 0;
  max-height: 90vh;
  max-width: 1400px;
  overflow: hidden;
  box-shadow: 0 15px 40px rgba(0, 0, 0, 0.4);
}

.close {
  position: absolute;
  right: 12px;
  top: 12px;
  border: none;
  background: transparent;
  color: white;
  font-size: 20px;
  cursor: pointer;
}

.BoxName {
  padding: 16px;
  font-size: 20px;
  font-weight: 600;
  text-align: center;
  background: linear-gradient(90deg, #000000, #1a1a1a);
  color: white;
  border-bottom: 1px solid #e2e2e2;
  border-top-left-radius: 0;
  border-top-right-radius: 0;
  position: relative;
}

.scrollcontainer {
  display: flex;
  flex-direction: column;
  min-width: 1000px;
  height: 70vh;
  max-height: 750px;
  flex: 1;
  margin: 0;
  border: 2px solid black;
  border-radius: 10px;
  color: black;
  background-color: white;
  overflow: hidden;
}

.scrollcontent {
  flex: 1;
  overflow-y: auto;
  padding: 8px 10px 12px;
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

.error {
  color: #b91c1c;
  background: #fee2e2;
  border: 1px solid #fecaca;
  border-radius: 8px;
  padding: 8px 10px;
  font-size: 13px;
  max-height: 120px;
  overflow-y: auto;
  width: 100%;
  max-width: 330px;
}

.empty {
  color: #6b7280;
}
</style>
