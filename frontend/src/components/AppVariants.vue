<template>
  <div class="variants-root">
    <div class="scrollcontent">
      <div v-if="error" class="error">{{ error }}</div>
      <div v-else-if="loading" class="empty">Please wait, cases will appear shortly.</div>
      <div v-else-if="variants.length === 0" class="empty">No variants for this trace.</div>

      <div v-else class="cases">
        <div
          v-for="(entry, index) in variants"
          :key="entry.ref_case_id ?? entry.case_id ?? index"
          class="case-card"
          role="button"
          tabindex="0"
          @click="clickOnCase(entry)"
          @keydown.enter="clickOnCase(entry)"
        >
          <div class="case-header">Case ID: {{ resolveCaseId(entry) }}</div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
const emit = defineEmits(['select-case'])

defineProps({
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

const clickOnCase = (entry) => {
  emit('select-case', { entry })
}
</script>

<style scoped>
.variants-root {
  display: flex;
  flex-direction: column;
  height: 70vh;
  background: white;
}

.scrollcontent {
  flex: 1;
  overflow-y: auto;
  padding: 12px 16px;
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

.case-card:focus {
  outline: 3px solid rgba(34, 211, 122, 0.25);
}

.case-card:hover {
  transform: translateY(-3px);
  box-shadow: 0 6px 18px rgba(0, 0, 0, 0.06);
}

.case-header {
  font-weight: 600;
}

.error {
  color: #b91c1c;
  background: #fee2e2;
  border: 1px solid #fecaca;
  border-radius: 8px;
  padding: 8px 10px;
  font-size: 13px;
}

.empty {
  color: #6b7280;
}
</style>
