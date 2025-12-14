<template>
  <div class="Sidebar">
    <AppSidebar @uploadedEventLog="handleUploaded" />
  </div>

  <MapColumnsComponent
    v-if="step === 'map'"
    :file="file"
    :fileType="fileType"
    :columns="columns"
    @mapped="handleMapped"
  />
  <VisualizeComponent
    v-if="step === 'visualize'"
    :file="file"
    :mapping="mapping"
    :cases="cases"
    :error="error"
    :loading="loading"
    :currentFilter="currentFilter"
    @applyFilter="onApplyFilter"
    @case_selected="handleCaseClick"
  />

  <Dialog
    v-model:visible="isViewerOpen"
    modal
    class="viewer-dialog"
    :closable="true"
    :style="{ width: '80vw', maxWidth: '1400px' }"
    :contentStyle="{ padding: '0', height: '75vh', overflow: 'hidden' }"
  >
    <template #header>
      <div class="viewer-header-inner">
        <span v-if="viewerStep === 'trace'">Trace for Case: {{ traceCaseId }}</span>
        <span v-else>Variants for Case: {{ selectedCaseLabel }}</span>
      </div>
    </template>

    <TraceComponent
      v-if="viewerStep === 'trace'"
      :caseId="traceCaseId"
      :cases="cases"
      @open-variants="openVariantsFromTraceViewer"
    />

    <VariantsComponent
      v-else
      :case-label="selectedCaseLabel"
      :variants="selectedCaseVariants"
      :loading="dialogLoading"
      :error="dialogError"
      @select-case="handleCaseClick"
    />
  </Dialog>
</template>

<script setup>
import AppSidebar from '@/components/AppSidebar.vue'
import MapColumnsComponent from '@/components/MapColumns.vue'
import VisualizeComponent from '@/components/AppVisualization.vue'
import VariantsComponent from '@/components/AppVariants.vue'
import TraceComponent from '@/components/TraceViewer.vue'
import { ref, onMounted, computed } from 'vue'
import { useRoute } from 'vue-router'
import Dialog from 'primevue/dialog'

const route = useRoute()
const file = ref('')
const fileType = ref('')
const columns = ref([])
const mapping = ref({})
const step = ref('map')
const error = ref('')
const cases = ref([])
const loading = ref(false)
const currentFilter = ref(null)
const viewerStep = ref('trace')
const selectedCaseVariants = ref([])
const dialogLoading = ref(false)
const dialogError = ref('')
const isViewerOpen = ref(false)
const traceCaseId = ref(null)
const selectedCaseEntry = ref(null)

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api'

const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

async function loadEvaluation() {
  loading.value = true
  error.value = ''
  cases.value = []
  let lastError = null
  const maxAttempts = 3
  for (let attempt = 1; attempt <= maxAttempts; attempt += 1) {
    try {
      const resp = await fetch(`${API_BASE}/evaluate/`)
      const data = await resp.json().catch(() => null)
      if (!resp.ok) {
        error.value = data?.detail || data?.message || 'Failed to load evaluation results.'
        loading.value = false
        return
      }
      let payload = data
      if (typeof payload === 'string') {
        try {
          payload = JSON.parse(payload)
        } catch (parseErr) {
          console.warn('Failed to parse evaluation payload', parseErr)
        }
      }
      cases.value = Array.isArray(payload) ? payload : []
      loading.value = false
      return
    } catch (e) {
      lastError = e
      console.error('Evaluate fetch attempt failed:', e)
      if (attempt < maxAttempts) {
        await delay(500 * attempt)
      }
    }
  }
  error.value = 'Network error while fetching evaluation.'
  loading.value = false
  if (lastError) {
    console.error('Evaluate fetch failed:', lastError)
  }
}

onMounted(async () => {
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

  if (!file.value) {
    error.value = 'Missing file reference.'
    return
  }
})

async function handleMapped({ mapping: mappedMapping, file: mappedFile }) {
  step.value = 'visualize'
  mapping.value = mappedMapping
  file.value = mappedFile
  await loadEvaluation()
}

function handleUploaded(payload) {
  file.value = payload.temp_file
  fileType.value = payload.file_type
  columns.value = payload.columns || []
  step.value = 'map'
  currentFilter.value = null
}

async function onApplyFilter(payload) {
  try {
    loading.value = true
    error.value = ''

    // Edge Case if filter comes from saved filter
    if (!payload) {
      await loadCurrentFilter()
      await loadEvaluation()
      return
    }

    const extendedRule = buildExtendedFilterRuleFromPayload(payload)
    if (!extendedRule) {
      error.value = 'No filter conditions specified.'
      await loadEvaluation()
      return
    }

    const resp = await fetch(`${API_BASE}/filter-rule/currently-active`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(extendedRule),
    })

    if (!resp.ok) {
      const data = await resp.json().catch(() => null)
      const rawDetail = data?.detail

      let msg = 'Failed to update currently active filter.'

      if (typeof rawDetail === 'string') {
        if (rawDetail.includes('Required parameters do not match')) {
          msg =
            'Some required parameters are missing or invalid. Please fill all parameter fields of the selected rules.'
        } else if (rawDetail.includes('Wrong payload format')) {
          msg = 'The current filter definition is invalid. Please check your rules and parameters.'
        } else {
          msg = rawDetail
        }
      }

      if (Array.isArray(rawDetail)) {
        msg = rawDetail.map((e) => e.msg).join('; ')
      }

      error.value = msg
      console.error('Filter update failed:', rawDetail)
      return
    }

    await loadCurrentFilter()
    await loadEvaluation()
  } catch (e) {
    console.error('Error while applying filter:', e)
    error.value = 'Network error while applying filter.'
  } finally {
    loading.value = false
  }
}

// Helpers for the apply filter logic
function buildLeaf(condition) {
  const leaf = {
    type_of_node: 'leaf',
    filter_rule_name: condition.ruleName,
    required_params: condition.params || {},
    children: [],
  }

  if (condition.isNot) {
    return {
      type_of_node: 'not',
      filter_rule_name: '',
      required_params: {},
      children: [leaf],
    }
  }

  return leaf
}

function buildExtendedFilterRuleFromPayload(payload) {
  const conditions = payload.conditions || []
  const operators = payload.operators || []

  if (!conditions.length) {
    return null
  }

  if (conditions.length === 1) {
    return buildLeaf(conditions[0])
  }

  let tree = buildLeaf(conditions[0])

  for (let i = 0; i < conditions.length - 1; i += 1) {
    const operator = (operators[i] || 'AND').toUpperCase()
    let right = buildLeaf(conditions[i + 1])

    const nodeType = operator === 'OR' ? 'or' : 'and'

    tree = {
      type_of_node: nodeType,
      filter_rule_name: '',
      required_params: {},
      children: [tree, right],
    }
  }

  return tree
}

async function loadCurrentFilter() {
  try {
    const resp = await fetch(`${API_BASE}/filter-rule/currently-active-with-parameters`)
    if (!resp.ok) return
    const data = await resp.json().catch(() => null)
    currentFilter.value = data
  } catch (e) {
    console.error('Failed to load current filter', e)
  }
}

// For AppVariants.vue

async function loadCaseVariants(category, ref_case_id) {
  dialogLoading.value = true
  dialogError.value = ''
  selectedCaseVariants.value = []

  try {
    const url = `${API_BASE}/evaluate/${category}-variants-of-case-${encodeURIComponent(ref_case_id)}`
    const resp = await fetch(url)
    const data = await resp.json().catch(() => null)

    if (!resp.ok) {
      dialogError.value = data?.detail || data?.message || 'Failed to load case variants.'
      return
    }

    selectedCaseVariants.value = Array.isArray(data) ? data : []
  } catch (e) {
    console.error('Error while fetching case variants:', e)
    dialogError.value = 'Network error while fetching case variants.'
  } finally {
    dialogLoading.value = false
  }
}

const caseIdKey = computed(() => mapping.value?.caseId || 'case_id')

const selectedCaseLabel = computed(() => {
  const entry = selectedCaseEntry.value
  if (!entry) return 'Unknown'

  const key = caseIdKey.value
  return entry.ref_case_id ?? entry[key] ?? 'Unknown'
})

async function handleCaseClick({ entry }) {
  isViewerOpen.value = true
  selectedCaseEntry.value = entry
  viewerStep.value = 'trace'
  const idKey = caseIdKey.value
  traceCaseId.value = entry.ref_case_id ?? entry[idKey] ?? entry.case_id ?? entry.id
}

async function openVariantsFromTraceViewer(payload) {
  console.log('[Parent] open-variants received', payload)

  const { entry, category } = payload || {}
  if (!entry) return

  viewerStep.value = 'variants'
  await loadCaseVariants(category || 'all', entry)
}
</script>

<style scoped>
.viewer-dialog :deep(.p-dialog) {
  border-radius: 16px;
  overflow: hidden;
}

.viewer-dialog :deep(.p-dialog-header) {
  padding: 0 !important;
  min-height: 72px;
  display: flex;
  align-items: center;

  background: linear-gradient(90deg, #000000, #1a1a1a);
  color: white;

  border-radius: 16px 16px 0 0;
}

.viewer-dialog :deep(.p-dialog-header-content) {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
}

.viewer-header-inner {
  width: 100%;
  text-align: center;
  font-size: 22px;
  font-weight: 700;
  padding: 0 56px;
}

.viewer-dialog :deep(.p-dialog-header-icons) {
  position: absolute;
  right: 14px;
  top: 50%;
  transform: translateY(-50%);
}

.viewer-dialog :deep(.p-dialog-header-icon),
.viewer-dialog :deep(.p-dialog-header-close) {
  color: white !important;
}

.viewer-dialog :deep(.p-dialog-header-icon:hover),
.viewer-dialog :deep(.p-dialog-header-close:hover) {
  background: rgba(255, 255, 255, 0.12) !important;
}

.viewer-dialog :deep(.p-dialog-content) {
  padding: 0 !important;
  overflow: hidden;
}

.trace-body {
  height: 75vh;
  display: flex;
  flex-direction: column;
  background: white;
}

.trace-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;

  padding: 12px 20px;
  border-bottom: 1px solid #e5e7eb;
}

.trace-meta {
  display: flex;
  gap: 18px;
  font-weight: 600;
  color: #111827;
}

.trace-actions {
  display: flex;
  gap: 10px;
}

.trace-content {
  flex: 1;
  overflow-y: auto;
  padding: 16px 20px;
}

.trace-list {
  list-style: none;
  padding: 0;
  margin: 0;
}

.trace-event-row {
  display: flex;
  justify-content: space-between;
  align-items: center;

  padding: 10px 6px;
  border-bottom: 1px solid #f1f5f9;
}

.trace-event-row .right {
  display: flex;
  align-items: center;
  gap: 8px;
  color: #334155;
}

.empty {
  padding: 16px;
  font-style: italic;
  color: #475569;
}
</style>
