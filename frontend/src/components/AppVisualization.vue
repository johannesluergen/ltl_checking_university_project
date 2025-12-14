<template>
  <div class="header-bar">
    <label class="Filtering">Current filter: {{ currentFilterLabel }} </label>
    <Button label="Save filter" class="Saving-Button" @click="saveFilter" />
    <!-- Per-case Trace buttons are shown on each case card; remove global Trace Viewer button -->
    <div class="export-wrapper" @mouseenter="openExportMenu" @mouseleave="scheduleExportHide">
      <div class="export-error" v-if="exportError">{{ exportError }}</div>
      <Button label="Export" class="Export-Button" />
      <div v-if="showExportMenu" class="export-menu">
        <button type="button" @click="exportResult('sat')">Export SAT</button>
        <button type="button" @click="exportResult('nsat')">Export NSAT</button>
      </div>
      <div
        class="stats-panel"
        v-if="logStats && showStatsInVisualization"
        @mouseenter.stop.prevent="showExportMenu = false"
      >
        <div class="stats-title">Global Log Statistics</div>
        <div class="stat-row">
          <span>Avg. trace length</span>
          <span class="stat-value">{{ logStats.average_trace_length.toFixed(2) }}</span>
        </div>
        <div class="stat-row">
          <span>Med. trace length</span>
          <span class="stat-value">{{ logStats.median_trace_length }}</span>
        </div>
        <div class="stat-row">
          <span>Min. trace length</span>
          <span class="stat-value">{{ logStats.min_trace_length }}</span>
        </div>
        <div class="stat-row">
          <span>Max. trace length</span>
          <span class="stat-value">{{ logStats.max_trace_length }}</span>
        </div>
      </div>
    </div>
  </div>

  <!-- Filter Box -->
  <div class="evaluation_Window">
    <div class="scrollcontainer" id="FilterBox">
      <div class="BoxName">Filter</div>

      <div class="scrollcontent" id="FilterApplication">
        <!-- FILTER FIELDS LOOP -->
        <div
          v-for="(field, index) in fields"
          :key="index"
          class="FilterSelection"
          style="margin-bottom: 10px"
        >
          <!-- NOT, DROPDOWN and REMOVE BUTTON -->
          <div class="field-row">
            <Button
              :class="{ selected: field.isNot }"
              @click="toggleNot(index)"
              label="NOT"
              class="NotButton"
            />

            <select v-model="field.value" @change="onRuleChange(field)">
              <option disabled value="">Select...</option>
              <option
                v-for="(rule, name) in rules"
                :key="name"
                :value="name"
                :title="rule.description"
                :disabled="isRuleDisabled(name, index)"
                :class="{ 'disabled-option': isRuleDisabled(name, index) }"
              >
                {{ name }}
              </option>
            </select>

            <Button
              v-if="fields.length > 1"
              icon="pi pi-times"
              class="RemoveButton"
              @click="removeField(index)"
            />
          </div>

          <!-- PARAMETER-BLOCK -->
          <div
            v-if="field.value && rules[field.value]?.required_params_types"
            class="param-block"
            :key="field.value"
          >
            <div
              v-for="(paramType, paramName) in rules[field.value].required_params_types"
              :key="field.value + ':' + paramName"
              class="param-row"
            >
              <label class="param-label">{{ paramName }}</label>

              <!-- BOOL -->
              <template v-if="getParamInputType(paramType, paramName) === 'boolean'">
                <select v-model="field.params[paramName]" class="param-select">
                  <option disabled value="">Select...</option>
                  <option :value="true">true</option>
                  <option :value="false">false</option>
                </select>
              </template>

              <!-- FIRST/LAST -->
              <template v-else-if="getParamInputType(paramType, paramName) === 'first_last'">
                <select v-model="field.params[paramName]" class="param-select">
                  <option disabled value="">Select...</option>
                  <option value="first">first</option>
                  <option value="last">last</option>
                </select>
              </template>

              <!-- MODE -->
              <template v-else-if="getParamInputType(paramType, paramName) === 'mode'">
                <select v-model="field.params[paramName]" class="param-select">
                  <option disabled value="">Select...</option>
                  <option value="events">events</option>
                  <option value="traces_contained">traces_contained</option>
                  <option value="traces_intersecting">traces_intersecting</option>
                </select>
              </template>

              <!-- LEVEL(CASE/EVENT) -->
              <template v-else-if="getParamInputType(paramType, paramName) === 'case_event'">
                <select v-model="field.params[paramName]" class="param-select">
                  <option disabled value="">Select...</option>
                  <option value="case">case</option>
                  <option value="event">event</option>
                </select>
              </template>

              <!-- LEVEL(CASES/EVENTS) -->
              <template v-else-if="getParamInputType(paramType, paramName) === 'cases_events'">
                <select v-model="field.params[paramName]" class="param-select">
                  <option disabled value="">Select...</option>
                  <option value="cases">cases</option>
                  <option value="events">events</option>
                </select>
              </template>

              <!-- ACTIVITIES -->

              <!-- TEXT INPUT -->
              <template v-else>
                <input
                  type="text"
                  class="param-input"
                  v-model="field.params[paramName]"
                  :placeholder="getPlaceholderForParam(paramName)"
                />
              </template>
            </div>
          </div>

          <!-- AND / OR OPERATOR FOR ALL BUT LAST FIELD -->
          <div v-if="index < fields.length - 1" class="options">
            <Button
              :class="{ selected: operators[index] === 'AND' }"
              @click="setOperator(index, 'AND')"
              label="AND"
              class="FilterButton"
            />
            <Button
              :class="{ selected: operators[index] === 'OR' }"
              @click="setOperator(index, 'OR')"
              label="OR"
              class="FilterButton"
            />
          </div>
        </div>
        <!-- END v-for -->

        <!-- SAVED FILTER -->
        <Button
          label="Choose saved filter"
          class="FilterButton"
          style="margin-bottom: 10px; width: 100%"
          @click="openSavedFiltersDialog"
        />

        <!-- ADD FIELD & APPLY WRAPPER -->
        <div class="button-row">
          <Button
            label="+"
            @click="addFieldPair"
            :disabled="fields.length >= MAX_FIELDS"
            class="AddButton"
          />

          <!-- APPLY -->
          <Button label="Apply" @click="apply" class="ApplyButton" />
        </div>
      </div>
      <!-- /FilterApplication -->
    </div>
    <!-- /FilterBox -->

    <!-- SAT-Box -->
    <div class="scrollcontainer">
      <div class="BoxName">SAT ({{ satCases.length }})</div>
      <div class="scrollcontent">
        <div v-if="props.error" class="error">{{ props.error }}</div>
        <div v-else-if="props.loading" class="empty">Please wait, cases will appear shortly.</div>
        <div v-else-if="satCases.length === 0" class="empty">
          No cases satisfy the current rule yet.
        </div>
        <div v-else class="cases">
          <div
            v-for="entry in satCases"
            :key="entryKey(entry)"
            class="case-card"
            role="button"
            tabindex="0"
            @click="openTrace(resolveCaseId(entry))"
            @keydown.enter="openTrace(resolveCaseId(entry))"
          >
            <!-- @click="clickOnCase(entry)"   -->
            <div class="case-header">Case ID: {{ resolveCaseId(entry) }}</div>
            <div style="margin-top: 6px">
              <strong>Activities:</strong>
              <div class="activities" style="margin-top: 6px">
                <template v-if="activitiesPreviewForCase(resolveCaseId(entry)).shown?.length">
                  <span
                    v-for="(act, idx) in activitiesPreviewForCase(resolveCaseId(entry)).shown"
                    :key="`${resolveCaseId(entry)}-act-${idx}-${act}`"
                    class="activity-chip"
                    :title="act"
                  >
                    {{ act }}
                  </span>
                  <span
                    v-if="activitiesPreviewForCase(resolveCaseId(entry)).remaining > 0"
                    class="activity-chip more-chip"
                    :title="`${activitiesPreviewForCase(resolveCaseId(entry)).remaining} more activities`"
                  >
                    +{{ activitiesPreviewForCase(resolveCaseId(entry)).remaining }}
                  </span>
                </template>
                <span v-else class="activity-chip empty">Open trace to load activities</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- NSAT-Box -->
    <div class="scrollcontainer">
      <div class="BoxName">NSAT ({{ nsatCases.length }})</div>
      <div class="scrollcontent">
        <div v-if="props.error" class="error">{{ props.error }}</div>
        <div v-else-if="props.loading" class="empty">Please wait, cases will appear shortly.</div>
        <div v-else-if="nsatCases.length === 0" class="empty">
          No cases dissatisfy the current rule yet.
        </div>
        <div v-else class="cases">
          <div
            v-for="entry in nsatCases"
            :key="entryKey(entry)"
            class="case-card"
            role="button"
            tabindex="0"
            @click="openTrace(resolveCaseId(entry))"
            @keydown.enter="openTrace(resolveCaseId(entry))"
          >
            <!-- @click="clickOnCase(entry)" -->
            <div class="case-header">Case ID: {{ resolveCaseId(entry) }}</div>
            <div style="margin-top: 6px">
              <strong>Activities:</strong>
              <div class="activities" style="margin-top: 6px">
                <template v-if="activitiesPreviewForCase(resolveCaseId(entry)).shown?.length">
                  <span
                    v-for="(act, idx) in activitiesPreviewForCase(resolveCaseId(entry)).shown"
                    :key="`${resolveCaseId(entry)}-act-${idx}-${act}`"
                    class="activity-chip"
                    :title="act"
                  >
                    {{ act }}
                  </span>
                  <span
                    v-if="activitiesPreviewForCase(resolveCaseId(entry)).remaining > 0"
                    class="activity-chip more-chip"
                    :title="`${activitiesPreviewForCase(resolveCaseId(entry)).remaining} more activities`"
                  >
                    +{{ activitiesPreviewForCase(resolveCaseId(entry)).remaining }}
                  </span>
                </template>
                <span v-else class="activity-chip empty">Open trace to load activities</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
  <!-- /evaluation_Window -->

  <!-- Saved Filters Dialog -->
  <Dialog
    v-model:visible="traceDialogVisible"
    header="Trace Viewer"
    :modal="true"
    :closable="true"
    :style="{ width: '700px' }"
  >
    <div style="min-height: 300px">
      <TraceViewer :caseId="selectedCase" :cases="props.cases" @traceLoaded="onTraceLoaded" />
    </div>
  </Dialog>

  <Dialog
    v-model:visible="savedFilterDialogVisible"
    header="Choose saved filter"
    :modal="true"
    :closable="true"
    :style="{ width: '400px' }"
  >
    <div v-if="savedFilters.every((f) => !f)" class="empty">No saved filters found.</div>
    <div v-else class="saved-filters-list">
      <div v-for="(filter, index) in savedFilters" :key="index" class="saved-filter-item">
        <div v-if="filter">
          <div class="saved-filter-title">Slot {{ index }}:</div>
          <div class="saved-filter-desc">
            {{ describeFilterNode(filter) }}
          </div>

          <div class="saved-filter-actions">
            <Button label="Use" class="FilterButton" @click="useSavedFilter(index)" />
            <Button
              label="Delete"
              class="FilterButton"
              severity="danger"
              @click="deleteSavedFilter(index)"
            />
          </div>
        </div>

        <div v-else class="saved-filter-empty">Slot {{ index }}: (empty)</div>
      </div>
    </div>
  </Dialog>

  <!-- Category-Selection -->
  <div
    v-if="isCategoryDialogOpen"
    class="category-dialog-backdrop"
    @click.self="cancelDialogCategory"
  >
    <div class="category-dialog">
      <h3>Select category</h3>
      <label class="category-dialog-label">
        Category:
        <select v-model="selectedCategory">
          <option value="all">all</option>
          <option value="mixed">mixed</option>
          <option value="pure_SAT">pure_SAT</option>
          <option value="pure_NSAT">pure_NSAT</option>
        </select>
      </label>

      <div class="category-dialog-actions">
        <button type="button" @click="cancelDialogCategory">Cancel</button>
        <button type="button" @click="confirmCategory">Show variants</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import TraceViewer from './TraceViewer.vue'
import { defineProps, computed, ref, onMounted, defineEmits, watch } from 'vue'
import { apiRequest, API_BASE } from '@/utils/api'

const fields = ref([{ value: '', params: {}, isNot: false }])
const operators = ref([])
const MAX_FIELDS = 15
const rules = ref({})
const showExportMenu = ref(false)
const exportMenuHideTimer = ref(null)
const logStats = ref(null)
const exportError = ref('')
const savedFilters = ref([])
const savedFilterDialogVisible = ref(false)
const traceDialogVisible = ref(false)
const selectedCase = ref(null)
const windowWidth = ref(typeof window !== 'undefined' ? window.innerWidth : 1200)
const isCategoryDialogOpen = ref(false)
const dialogCaseEntry = ref(null)
const selectedCategory = ref('all')

const showStatsInVisualization = computed(() => {
  try {
    const screenWidth =
      typeof window !== 'undefined' && window.screen && window.screen.width
        ? window.screen.width
        : 1920
    const threshold = Math.floor(screenWidth * (2 / 3))
    return windowWidth.value > threshold
  } catch {
    return true
  }
})

const emit = defineEmits(['applyFilter', 'case_selected'])

const props = defineProps({
  file: String,
  mapping: Object,
  cases: Array,
  error: String,
  loading: Boolean,
  currentFilter: Object,
  eventLog: Array,
})

const caseKey = computed(() => {
  return props.mapping?.caseId || 'case_id'
})

// Local per-case trace cache (populated when a card is opened)
const caseCache = ref({})
const caseLoading = ref({})
const _controllers = {}

async function fetchTraceForCase(caseId) {
  if (!caseId) return null
  if (caseCache.value[caseId]) return caseCache.value[caseId]
  caseLoading.value[caseId] = true
  try {
    if (_controllers[caseId]) {
      try { _controllers[caseId].abort() } catch {}
    }
    const controller = new AbortController()
    _controllers[caseId] = controller
    const resp = await fetch(`${API_BASE}/evaluate/trace-view-of-case-${encodeURIComponent(caseId)}`, { signal: controller.signal, headers: { Accept: 'application/json' } })
    if (!resp.ok) {
      const txt = await resp.text().catch(() => '')
      throw new Error(`Trace fetch failed ${resp.status} ${resp.statusText} - ${txt}`)
    }
    const data = await resp.json().catch(() => null)

    let normalized = { case_id: null, status: null, events: [] }
    if (Array.isArray(data)) {
      const rows = data
      if (rows.length > 0) {
        normalized.case_id = rows[0].case_id ?? rows[0].caseId ?? rows[0]['case:concept:name'] ?? rows[0].case ?? rows[0].id
        normalized.status = rows[0].status ?? rows[0]['Satisfied?'] ?? rows[0].satisfied
      }
      normalized.events = (rows || []).map((row) => {
        const e = {}
        e.activity = row.activity ?? row['concept:name'] ?? row['concept_name'] ?? row['Activity'] ?? row.name ?? ''
        e.timestamp = row.timestamp ?? row['time:timestamp'] ?? row.time ?? row.date ?? row.ts
        e.resource = row.resource ?? row['org:resource'] ?? row['resource'] ?? row.res
        return e
      })
    } else if (data && typeof data === 'object') {
      normalized = { ...data }
      normalized.case_id = data.case_id ?? data.caseId ?? data['case:concept:name'] ?? data.case ?? data.id
      normalized.status = data.status ?? data['Satisfied?'] ?? data.satisfied
      normalized.events = (data.events || []).map((ev) => {
        const e = { ...ev }
        e.activity = e.activity ?? e['concept:name'] ?? e['concept_name'] ?? e['Activity'] ?? e.name ?? ''
        e.timestamp = e.timestamp ?? e['time:timestamp'] ?? e.time ?? e.date ?? e.ts
        e.resource = e.resource ?? e['org:resource'] ?? e['resource'] ?? e.res
        return e
      })
    } else {
      normalized = { case_id: caseId, status: null, events: [] }
    }

    caseCache.value[caseId] = normalized
    caseLoading.value[caseId] = false
    delete _controllers[caseId]
    return normalized
  } catch (err) {
    caseLoading.value[caseId] = false
    delete _controllers[caseId]
    console.error('Failed to fetch trace for case', caseId, err)
    return null
  }
}


function setOperator(index, op) {
  const current = operators.value[index]
  operators.value[index] = current === op ? '' : op
}

function getParamInputType(paramType) {
  const typeStr = String(paramType).toLowerCase().trim()

  if (isBoolType(paramType)) return 'boolean'
  if (typeStr.includes('first_or_last')) return 'first_last'
  if (typeStr.includes('mode')) return 'mode'
  if (typeStr.includes('case_or_event')) return 'case_event'
  if (typeStr.includes('cases_or_events')) return 'cases_events'

  return 'text'
}

// Placeholder with examples for parameter inputs
function getPlaceholderForParam(paramName) {
  if (paramName == 'min_relative_stake' || paramName == 'min_coverage_percentage') return 'e.g 0.7'
  if (
    paramName == 'attribute_key' ||
    paramName == 'activity' ||
    paramName == 'activity1' ||
    paramName == 'activity2'
  )
    return 'e.g. A'
  if (
    paramName == 'activities' ||
    paramName == 'values' ||
    paramName == 'act1' ||
    paramName == 'act2'
  )
    return 'e.g. A, B'
  if (paramName == 'variants') return 'e.g. (A, B), (B, C)'
  if (paramName == 'relations') return 'e.g. (A, B), (A, C)'
  if (paramName == 'dt1' || paramName == 'dt2') return 'e.g. 2010-01-01 00:00:00'
  if (
    paramName == 'min_size' ||
    paramName == 'max_size' ||
    paramName == 'min_occurences' ||
    paramName == 'k'
  )
    return 'e.g. 5'
  if (paramName == 'min_occurrences') return 'e.g. 5'
  if (paramName == 'path') return 'e.g source, target'
  if (paramName == 'min_performance') return 'e.g. 1.0'
  if (paramName == 'max_performance') return 'e.g. 3600.0'
  if (paramName == 'admitted_traces') return 'e.g. (A, B, ...)'
}

function resolveCaseId(entry) {
  return (
    entry[caseKey.value] ??
    entry.case_id ??
    entry['case:concept:name'] ??
    entry['concept:name'] ??
    'Unknown'
  )
}

function statusValue(entry) {
  return entry['Satisfied?'] || entry.satisfied || entry.status || ''
}

// Activity display
function activityDisplay(entry) {
  if (!entry) return 'No Activities'

  // Prefer cached per-case events if available
  try {
    const cid = resolveCaseId(entry)
    const cached = caseCache.value?.[cid]
    if (cached && Array.isArray(cached.events) && cached.events.length) {
      const activities = cached.events.map((e) => e?.activity ?? '').filter((a) => !!a)
      return activities.length ? activities.join(' → ') : 'No Activities'
    }
  } catch (e) {
    // ignore and fall back to entry-level values
  }

  // If the case preview provides an events array, extract activity names
  if (entry.events && Array.isArray(entry.events) && entry.events.length) {
    const activities = entry.events
      .map(
        (e) =>
          e?.activity ?? e?.['concept:name'] ?? e?.['concept_name'] ?? e?.Activity ?? e?.name ?? ''
      )
      .filter((a) => !!a)
    return activities.length ? activities.join(' → ') : 'No Activities'
  }

  // If activity is a list on the entry
  if (Array.isArray(entry.activity)) {
    return entry.activity.join(' → ')
  }

  // Fallback to common activity field names
  return entry['activity'] ?? entry['concept:name'] ?? entry['concept_name'] ?? 'No Activities'
}

watch(
  () => props.cases,
  (casesArr) => {
    if (!Array.isArray(casesArr) || casesArr.length === 0) return
    const limit = 12
    let started = 0
    for (const entry of casesArr) {
      if (started >= limit) break
      try {
        const cid = resolveCaseId(entry)
        if (!cid) continue
        if (!caseCache.value[cid] && !caseLoading.value[cid]) {
          fetchTraceForCase(cid).catch(() => {})
          started += 1
        }
      } catch (e) {
        // ignore and continue
      }
    }
  },
  { immediate: true }
)

const satCases = computed(() => (props.cases || []).filter((entry) => statusValue(entry) === 'SAT'))

const nsatCases = computed(() =>
  (props.cases || []).filter((entry) => statusValue(entry) !== 'SAT')
)

function entryKey(entry) {
  return `${resolveCaseId(entry)}-${statusValue(entry)}`
}

function addFieldPair() {
  if (fields.value.length < MAX_FIELDS) {
    fields.value.push({ value: '', params: {}, isNot: false })
  }
  if (fields.value.length > 1) {
    operators.value.push('AND')
  }
}

function openTrace(caseId) {
  // Kick off a background fetch to populate a per-case cache for activities
  fetchTraceForCase(caseId).catch(() => {})
  selectedCase.value = caseId
  traceDialogVisible.value = true
}

function onTraceLoaded(payload) {
  const caseId = payload?.caseId
  const activities = payload?.activities
  const remaining = payload?.remaining
  if (!caseId || !Array.isArray(activities)) return
  caseActivities.value = {
    ...caseActivities.value,
    [caseId]: { shown: activities, remaining: typeof remaining === 'number' ? remaining : 0 },
  }
}

function activitiesPreviewForCase(caseId) {
  const preview = caseActivities.value?.[caseId]
  if (!preview || !Array.isArray(preview.shown) || preview.shown.length === 0) {
    return { shown: [], remaining: 0 }
  }
  return { shown: preview.shown, remaining: preview.remaining || 0 }
}

onMounted(async () => {
  try {
    rules.value = await apiRequest(`${API_BASE}/filter-rule/overview-of-all-rules`)
  } catch (err) {
    console.error('Failed to load filter rules.', err)
  }

  // Track window width for responsive stats-panel
  const handleResize = () => {
    windowWidth.value = window.innerWidth
  }
  window.addEventListener('resize', handleResize)
  return () => window.removeEventListener('resize', handleResize)
})

const onRuleChange = (field) => {
  const ruleDef = rules.value[field.value]
  field.params = {}
  if (ruleDef && ruleDef.required_params_types) {
    Object.keys(ruleDef.required_params_types).forEach((name) => {
      field.params[name] = ''
    })
  }
}

function isBoolType(t) {
  if (!t) return false
  const s = String(t).toLowerCase()
  return s.includes('bool')
}

function apply() {
  const nonEmptyFields = fields.value.filter((f) => f.value)

  const payload = {
    conditions: nonEmptyFields.map((f) => ({
      ruleName: f.value,
      params: normalizeParamsForRule(f.value, f.params || {}),
      isNot: f.isNot || false,
    })),
    operators: operators.value.slice(0, nonEmptyFields.length - 1),
  }

  emit('applyFilter', payload)
}

async function exportResult(kind) {
  showExportMenu.value = false
  exportError.value = ''
  try {
    const resp = await fetch(`${API_BASE}/eventlog/export_results?result=${kind}`)
    if (!resp.ok) {
      const errText = await resp.text()
      console.error('Export failed', errText)
      try {
        const parsed = JSON.parse(errText)
        exportError.value = parsed?.detail || 'Export failed. Please try again.'
      } catch {
        exportError.value = errText || 'Export failed. Please try again.'
      }
      if (exportError.value) {
        setTimeout(() => {
          exportError.value = ''
        }, 5000)
      }
      return
    }
    const blob = await resp.blob()
    const url = window.URL.createObjectURL(blob)
    const a = document.createElement('a')
    const disposition = resp.headers.get('content-disposition') || ''
    const match = disposition.match(/filename="?([^";]+)"?/i)
    if (match?.[1]) {
      a.download = match[1]
    } else {
      const ct = resp.headers.get('content-type') || ''
      const ext = ct.includes('xml') ? 'xes' : ct.includes('csv') ? 'csv' : 'dat'
      a.download = `cases_${kind}.${ext}`
    }
    a.href = url
    a.click()
    window.URL.revokeObjectURL(url)
  } catch (err) {
    console.error('Export failed', err)
  }
}

async function fetchLogStats() {
  try {
    logStats.value = await apiRequest(`${API_BASE}/eventlog/stats`)
  } catch (err) {
    console.error('Failed to load log stats', err)
  }
}

watch(
  () => props.file,
  async () => {
    await fetchLogStats()
  },
  { immediate: true }
)

function openExportMenu() {
  if (exportMenuHideTimer.value) {
    clearTimeout(exportMenuHideTimer.value)
    exportMenuHideTimer.value = null
  }
  showExportMenu.value = true
}

function scheduleExportHide() {
  exportMenuHideTimer.value = setTimeout(() => {
    showExportMenu.value = false
  }, 200)
}

// Helper to describe parameters
function describeParams(params) {
  const entries = Object.entries(params || {})
  if (!entries.length) return ''

  const format = (v) => {
    if (Array.isArray(v)) {
      if (v.length && Array.isArray(v[0])) {
        return v.map((tuple) => `(${tuple.join(', ')})`).join(', ')
      }
      return v.join(', ')
    }

    if (typeof v === 'boolean') {
      return v ? 'true' : 'false'
    }

    return String(v)
  }
  const asText = entries.map(([k, v]) => `${k}=${format(v)}`).join(', ')
  return ` [${asText}]`
}

// Recursive function to describe filter nodes
function describeFilterNode(node) {
  if (!node || typeof node !== 'object') return ''

  const type = String(node.type_of_node || '').toLowerCase()

  if (type === 'leaf') {
    if (!node.filter_rule_name) return 'Leaf'
    return `${node.filter_rule_name}${describeParams(node.required_params)}`
  }

  if (type === 'not') {
    const child = node.children?.[0]
    return `NOT (${describeFilterNode(child)})`
  }

  if (type === 'and' || type === 'or') {
    const left = node.children?.[0]
    const right = node.children?.[1]
    const op = type.toUpperCase()
    return `(${describeFilterNode(left)} ${op} ${describeFilterNode(right)})`
  }

  return ''
}

// Shows current applied filter
const currentFilterLabel = computed(() => {
  if (!props.currentFilter) return 'Default filter'
  const desc = describeFilterNode(props.currentFilter)
  return desc || 'Default filter'
})

// Helper to hand over parameters
function normalizeParamsForRule(ruleName, params) {
  const ruleDef = rules.value?.[ruleName]
  if (!ruleDef || !ruleDef.required_params_types) return params

  const normalized = { ...params }

  for (const [paramName, value] of Object.entries(params || {})) {
    const paramType = ruleDef.required_params_types[paramName]
    const typeStr = String(paramType).toLowerCase().trim()

    // A -> ["A"]
    if (typeStr.includes('list_or_set_of_str') || typeStr.includes('tuple_of_two_str')) {
      if (Array.isArray(value)) {
        normalized[paramName] = value
        continue
      }

      if (typeof value === 'string') {
        normalized[paramName] = value
          .split(',')
          .map((s) => s.trim())
          .filter((s) => s.length > 0)
      }

      continue
    }

    // (A), (B) -> ["A"], ["B"]
    if (typeStr.includes('list_of_tuples_of_str')) {
      if (Array.isArray(value)) {
        normalized[paramName] = value
        continue
      }

      if (typeof value === 'string') {
        const tuples = [...value.matchAll(/\(([^)]*)\)/g)]
          .map((match) =>
            match[1]
              .split(',')
              .map((s) => s.trim())
              .filter((s) => s.length > 0)
          )
          .filter((arr) => arr.length > 0)

        normalized[paramName] = tuples
      }

      continue
    }

    // (A, B), (..., A, B), (A, B, ...), (..., A, B, ...) -> ["...", "A", "B", "..."]
    if (typeStr.includes('list_of_lists_of_str')) {
      if (Array.isArray(value)) {
        normalized[paramName] = value
        continue
      }

      if (typeof value === 'string') {
        const tuples = [...value.matchAll(/\(([^)]*)\)/g)]
          .map((match) =>
            match[1]
              .split(',')
              .map((s) => s.trim())
              .map((s) => (s === '...' ? '...' : s))
              .filter((s) => s.length > 0)
          )
          .filter((arr) => arr.length > 0)

        normalized[paramName] = tuples
      }

      continue
    }

    // ('a','b'),('a','c') -> [['a','b'], ['a','c']]
    if (typeStr.includes('list_of_tuples_of_two_str')) {
      if (Array.isArray(value)) {
        normalized[paramName] = value
        continue
      }

      if (typeof value === 'string') {
        const tuples = [...value.matchAll(/\(([^)]*)\)/g)]
          .map((m) =>
            m[1]
              .split(',')
              .map((s) => s.trim())
              .filter(Boolean)
          )
          .filter((arr) => arr.length > 0)

        if (!tuples.length) {
          const parts = value
            .split(/[,;\n]/)
            .map((s) => s.trim())
            .filter(Boolean)

          for (let i = 0; i < parts.length; i += 2) {
            if (parts[i + 1]) {
              tuples.push([parts[i], parts[i + 1]])
            }
          }
        }

        normalized[paramName] = tuples
      }

      continue
    }
  }

  return normalized
}

// Disable already selected rules in other fields
function isRuleDisabled(ruleName, currentIndex) {
  const usedInOtherFields = fields.value
    .map((f, i) => (i !== currentIndex ? f.value : null))
    .filter((v) => !!v)

  return usedInOtherFields.includes(ruleName)
}

// Function to remove a field
function removeField(index) {
  fields.value.splice(index, 1)

  if (index > 0) {
    operators.value.splice(index - 1, 1)
  } else {
    operators.value.shift()
  }
}

// Function to save the current filter
async function saveFilter() {
  try {
    const activeFilter = await apiRequest(
      `${API_BASE}/filter-rule/currently-active-with-parameters`
    )

    const data = await apiRequest(`${API_BASE}/filter-rule/store-new-user-filter`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(activeFilter),
    })

    console.log('Filter saved with id', data.id)
  } catch (e) {
    console.error('Error saving filter', e?.payload || e)
  }
}

// Functions for saved filters dialog
async function openSavedFiltersDialog() {
  savedFilterDialogVisible.value = true
  await loadSavedFilters()
}

async function loadSavedFilters() {
  try {
    const data = await apiRequest(`${API_BASE}/filter-rule/list-of-user-filters`)
    savedFilters.value = data
  } catch (e) {
    console.error('Failed to load saved filters', e)
  }
}

async function useSavedFilter(index) {
  try {
    await apiRequest(
      `${API_BASE}/filter-rule/replace-currently-active-with-stored-filter/${index}`,
      {
        method: 'PUT',
      }
    )

    emit('applyFilter', null)
    savedFilterDialogVisible.value = false
  } catch (e) {
    console.error('Error using saved filter', e?.payload || e)
  }
}

async function deleteSavedFilter(index) {
  try {
    await apiRequest(`${API_BASE}/filter-rule/user-filter/${index}`, {
      method: 'DELETE',
    })

    savedFilters.value[index] = null
  } catch (e) {
    console.error('Error deleting saved filter', e?.payload || e)
  }
}

// Function to emit caseId for showing variants when clicking on a case
function confirmCategory() {
  if (!dialogCaseEntry.value) return
  emit('case_selected', { entry: dialogCaseEntry.value, category: selectedCategory.value })
  isCategoryDialogOpen.value = false
  dialogCaseEntry.value = null
}

function cancelDialogCategory() {
  isCategoryDialogOpen.value = false
  dialogCaseEntry.value = null
}
</script>

<style scoped>
input {
  width: 30%;
  min-width: 120px;
  height: 30px;

  margin: 0% 5% 1% 5%;
  text-align: center;
  padding: 2.5%;

  background-color: white;
  border-radius: 5px;
  color: black;
}

.NotButton,
.AddButton {
  background: rgba(0, 0, 0, 0.2);
  border: 2px solid black;
  border-radius: 6px;
  padding: 6px 12px;
  color: black;
  font-weight: 500;
  transition:
    background-color 0.2s ease,
    transform 0.15s ease;
}

.FilterButton {
  background: rgba(0, 0, 0, 0.2);
  border: 2px solid black;
  border-radius: 6px;
  padding: 6px 12px;
  color: black;
  font-weight: 500;
  transition:
    background-color 0.2s ease,
    transform 0.15s ease;
}

::placeholder {
  font-weight: bold;
  opacity: 0.6;
}

#FilterInputsDiv {
  display: block;
  justify-content: center;
  align-items: center;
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
}

.Filtering {
  position: sticky;
  float: left;

  margin-left: 90px;
  margin-top: 2.5%;

  color: black;
  font-size: 20px;
}

.Saving-Button {
  width: 10%;
  min-width: 10px;
  height: 50px;

  margin-top: 3%;

  font-size: 120%;
  font-weight: 600;

  border: none;
  border-radius: 18px;

  color: #0f172a;
  background: linear-gradient(135deg, #22d37a, #16b864);
  box-shadow: 0 6px 16px rgba(0, 0, 0, 0.12);
  letter-spacing: 0.4px;
}

.Export-Button {
  text-align: center;
  width: 100%;
  min-width: 140px;
  height: 50px;
  margin: 0;
  margin-top: 3%;
  font-size: 120%;
  font-weight: 600;
  border: none;
  border-radius: 18px;
  color: #0f172a;
  background: linear-gradient(135deg, #22d37a, #16b864);
  box-shadow: 0 6px 16px rgba(0, 0, 0, 0.12);
  letter-spacing: 0.4px;
}
.export-wrapper {
  position: relative;
  display: inline-block;
  width: 10%;
  min-width: 140px;
  margin-top: 3%;
}
.export-menu {
  position: absolute;
  right: 0;
  top: calc(100% + 6px);
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  box-shadow: 0 8px 20px rgba(0, 0, 0, 0.12);
  overflow: hidden;
  z-index: 10;
  min-width: 100%;
}
.export-menu button {
  border: none;
  background: none;
  padding: 10px 16px;
  width: 100%;
  text-align: left;
  font-weight: 600;
  color: #0f172a;
  cursor: pointer;
}
.export-menu button:hover {
  background: #f1f5f9;
}

.stats-panel {
  position: absolute;
  right: 0;
  top: calc(100% + 80px);
  width: 100%;
  min-width: 12rem;
  background: white;
  border: 2px solid #0f172a;
  border-radius: 12px;
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.15);
  padding: 12px 14px;
  color: #0f172a;
}

.stats-title {
  font-size: 1rem;
  font-weight: 700;
  margin-bottom: 8px;
}

.stat-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 4px 0;
  border-bottom: 1px solid #e2e8f0;
}

.stat-row:last-child {
  border-bottom: none;
}

.stat-value {
  font-weight: 700;
}

.export-error {
  color: #b91c1c;
  font-weight: 600;
  position: absolute;
  top: -24px;
  left: 0;
  right: 0;
  text-align: center;
  margin: 0;
  pointer-events: none;
}

.ApplyButton {
  background: linear-gradient(135deg, #22d37a, #16b864);
  color: #0f172a;
  border: none;
  border-radius: 8px;
  padding: 10px 22px;
  font-weight: 600;
  box-shadow: 0 6px 16px rgba(0, 0, 0, 0.12);
  letter-spacing: 0.4px;
  transition:
    background-color 0.2s ease,
    transform 0.15s ease;
}

.header-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin: 0 40px;
}

.evaluation_Window {
  display: flex;
  width: 100%;
  max-width: 1200px;

  margin: 40px auto 0;
  padding: 0 40px;
  box-sizing: border-box;

  justify-content: center;
  align-items: flex-start;
  gap: 20px;
  overflow: hidden;
}

.scrollcontainer {
  display: flex;
  flex-direction: column;

  min-width: 200px;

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

.scrollcontent::-webkit-scrollbar {
  width: 10px;
}

.scrollcontent::-webkit-scrollbar-thumb {
  background: #c9c9c9;
  border-radius: 10px;
}

.scrollcontent::-webkit-scrollbar-thumb:hover {
  background: #a8a8a8;
}

#FilterApplication {
  max-height: 750px;
}

#FilterBox {
  width: 30%;
  min-width: 200px;
  max-width: 300px;
  align-items: stretch;
  gap: 0px;
  overflow: auto;
}

.scrollcontainer .p {
  position: sticky;
}

.evaluation_Window .div .label {
  text-align: center;
}

.visualize {
  max-width: 900px;
  margin: 30px auto;
  color: black;
}

h2 {
  margin-bottom: 6px;
}

.sub {
  margin: 0 0 16px;
  color: #555;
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
  cursor: pointer;
  transition:
    transform 0.08s ease,
    box-shadow 0.12s ease;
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
  margin-bottom: 8px;
}

.activities {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.activity-chip {
  background: #eef2ff;
  color: #1f2937;
  padding: 4px 8px;
  border-radius: 6px;
  font-size: 12px;
}

.activity-chip.more-chip {
  background: #fef9c3;
}

.activity-chip.empty {
  background: #f3f4f6;
  color: #6b7280;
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

.FilterButton.selected,
button.FilterButton.selected,
.NotButton.selected {
  background: rgba(0, 0, 0, 0.35) !important;
  border-color: black !important;
  color: black !important;
}

.FilterButton:hover,
.AddButton:hover,
.ApplyButton:hover {
  background-color: #e2e8f0 !important;
  transform: translateY(-1px);
  border-color: black;
}

#FilterApplication > select {
  width: 75%;
  margin-left: 2.5%;
  box-sizing: border-box;
  height: 30px;
}

.disabled-option {
  color: #9ca3af;
}

.field-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.field-row select {
  width: 100% !important;
  flex: 1;
  height: 30px;
}

.RemoveButton {
  background: transparent !important;
  border: none !important;
  color: #dc2626 !important;
  padding: 0 4px;
  cursor: pointer;
  transition: color 0.2s ease;
}

.RemoveButton:hover {
  color: #b91c1c !important;
  transform: scale(1.1);
}

.param-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}

.param-label {
  min-width: 90px;
  text-align: left;
  white-space: normal;
  word-break: break-word;
}

.param-input,
.param-select {
  flex: 1;
  width: 100%;
  height: 30px;
  box-sizing: border-box;
  margin: 0;
}

.options {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 7.5px;
  margin-top: 10px;
}

.button-row {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 5px;
  margin-top: 10px;
}

.scrollcontainer::-webkit-scrollbar,
.scrollcontent::-webkit-scrollbar {
  width: 10px;
}

.scrollcontainer::-webkit-scrollbar-thumb,
.scrollcontent::-webkit-scrollbar-thumb {
  background: #c9c9c9;
  border-radius: 10px;
}

.scrollcontainer::-webkit-scrollbar-thumb:hover,
.scrollcontent::-webkit-scrollbar-thumb:hover {
  background: #a8a8a8;
}

.category-dialog-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.45);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1500;
}

.category-dialog {
  background: #ffffff;
  padding: 16px 20px;
  border-radius: 12px;
  box-shadow: 0 18px 40px rgba(15, 23, 42, 0.4);
  min-width: 320px;
  max-width: 400px;
}

.category-dialog h3 {
  margin: 0 0 12px;
  font-size: 1rem;
  font-weight: 600;
  color: black;
}

.category-dialog-label {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 16px;
  color: black;
}

.category-dialog-label select {
  flex: 1;
}

.category-dialog-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

.category-dialog-actions button {
  padding: 6px 12px;
  border-radius: 6px;
  border: 1px solid #e5e7eb;
  cursor: pointer;
}
</style>
