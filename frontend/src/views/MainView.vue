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

  <VariantsComponent
    v-if="isVariantsDialogOpen"
    @close="isVariantsDialogOpen = false"
    :case-entry="selectedCaseId"
    :case-label="selectedCaseLabel"
    :variants="selectedCaseVariants"
    :loading="dialogLoading"
    :error="dialogError"
  />
</template>

<script setup>
import AppSidebar from '@/components/AppSidebar.vue'
import MapColumnsComponent from '@/components/MapColumns.vue'
import VisualizeComponent from '@/components/AppVisualization.vue'
import VariantsComponent from '@/components/AppVariants.vue'
import { ref, onMounted, computed } from 'vue'
import { useRoute } from 'vue-router'
import { apiRequest, API_BASE } from '@/utils/api'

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
const selectedCaseId = ref(null)
const selectedCaseRefId = ref('')
const isVariantsDialogOpen = ref(false)
const selectedCaseVariants = ref([])
const dialogLoading = ref(false)
const dialogError = ref('')

const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

async function loadEvaluation() {
  loading.value = true
  error.value = ''
  cases.value = []
  let lastError = null
  const maxAttempts = 3
  for (let attempt = 1; attempt <= maxAttempts; attempt += 1) {
    try {
      const data = await apiRequest(`${API_BASE}/evaluate/`)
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
  error.value = lastError?.message || 'Network error while fetching evaluation.'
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
  selectedCaseId.value = null
  selectedCaseRefId.value = ''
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

    await apiRequest(`${API_BASE}/filter-rule/currently-active`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(extendedRule),
    })

    await loadCurrentFilter()
    await loadEvaluation()
  } catch (e) {
    console.error('Error while applying filter:', e?.payload || e)
    error.value = e?.message || 'Network error while applying filter.'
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
    const data = await apiRequest(`${API_BASE}/filter-rule/currently-active-with-parameters`)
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
    const data = await apiRequest(url)
    selectedCaseVariants.value = Array.isArray(data) ? data : []
  } catch (e) {
    console.error('Error while fetching case variants:', e?.payload || e)
    dialogError.value = e?.message || 'Network error while fetching case variants.'
  } finally {
    dialogLoading.value = false
  }
}

const caseIdKey = computed(() => mapping.value?.caseId || 'case_id')

function resolveEntryCaseId(entry) {
  if (!entry) return ''
  if (typeof entry === 'string') return entry
  const key = caseIdKey.value
  return entry.ref_case_id ?? entry[key] ?? entry.case_id ?? entry['case:concept:name'] ?? ''
}

const selectedCaseLabel = computed(() => selectedCaseRefId.value || 'Unknown')

async function handleCaseClick({ entry, category }) {
  selectedCaseId.value = entry
  selectedCaseRefId.value = resolveEntryCaseId(entry)
  isVariantsDialogOpen.value = true

  await loadCaseVariants(category, selectedCaseRefId.value)
}
</script>

<style scoped></style>
