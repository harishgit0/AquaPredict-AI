<script setup>
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import axios from 'axios'
import L from 'leaflet'
import { Chart, registerables } from 'chart.js'
import 'leaflet/dist/leaflet.css'

Chart.register(...registerables)

const datasets = [
  { id: 'quarterly_2021_2025', label: 'Quarterly — 2021–2025', cadence: 'Quarterly' },
  { id: 'quarterly_1991_2020', label: 'Quarterly — 1991–2020', cadence: 'Quarterly' },
  { id: 'monthly', label: 'Monthly — 2011–2024', cadence: 'Monthly' },
]
const selectedDataset = ref(datasets[0].id)
const summary = ref(null)
const observations = ref([])
const stations = ref([])
const qualityResults = ref(null)
const groupAnalysis = ref(null)
const qualityLoading = ref(false)
const qualityError = ref('')
const groupBy = ref('Station')
const loading = ref(true)
const error = ref('')
const activeView = ref('Overview')
const chartCanvas = ref(null)
const mapElement = ref(null)
const blockFilter = ref('')
const rechargeLayers = [
  { icon: '⌁', name: 'Digital elevation & slope', role: 'Terrain shape and runoff movement.' },
  { icon: '◈', name: 'Geology & lithology', role: 'Aquifer materials and structural context.' },
  { icon: '⛰', name: 'Geomorphology', role: 'Landforms that influence runoff and infiltration.' },
  { icon: '◌', name: 'Soil type & texture', role: 'Near-surface conditions that influence infiltration.' },
  { icon: '≋', name: 'Drainage & watershed', role: 'Hydrological context for catchments and flow.' },
  { icon: '☂', name: 'Historical rainfall', role: 'Regional context for recharge inputs.' },
]
let trendChart
let stationMap
let markerLayer

const currentMeta = computed(() => datasets.find((item) => item.id === selectedDataset.value))
const currentSummary = computed(() => summary.value?.[selectedDataset.value])
const predictionWells = ref([])
const selectedPredictionWellId = ref('')
const predictionHistory = ref([])
const predictionWellsLoading = ref(false)
const predictionHistoryLoading = ref(false)
const predictionError = ref('')
const chronologicalPredictionHistory = computed(() => [...predictionHistory.value].sort((a, b) => {
  if (!a.observation_date) return 1
  if (!b.observation_date) return -1
  return a.observation_date.localeCompare(b.observation_date) || (a.source_row || 0) - (b.source_row || 0)
}))
const validPredictionHistory = computed(() => chronologicalPredictionHistory.value.filter((record) => {
  if (!record.observation_date || record.water_level == null || String(record.water_level).trim() === '') return false
  return Number.isFinite(Number(record.water_level))
}))
const persistenceObservation = computed(() => validPredictionHistory.value.at(-1) || null)
const rechargeAnalysis = ref(null)
const rechargeAnalysisLoading = ref(false)
const rechargeAnalysisError = ref('')
const rechargeQuarterlySummary = computed(() => summary.value?.quarterly_2021_2025)

function finiteNumber(value) {
  if (value == null || String(value).trim() === '') return null
  const number = Number(value)
  return Number.isFinite(number) ? number : null
}

function fitSourceTrend(records) {
  const points = records.map((record) => ({
    x: Date.parse(`${record.date}T00:00:00Z`),
    y: finiteNumber(record.water_level),
  })).filter((point) => Number.isFinite(point.x) && point.y != null)
  if (points.length < 3) return { slope: null, validDatedObservations: points.length }
  const origin = Math.min(...points.map((point) => point.x))
  const years = points.map((point) => (point.x - origin) / (86400 * 1000 * 365.2425))
  const meanYear = years.reduce((sum, value) => sum + value, 0) / years.length
  const meanValue = points.reduce((sum, point) => sum + point.y, 0) / points.length
  const denominator = years.reduce((sum, value) => sum + (value - meanYear) ** 2, 0)
  if (!denominator) return { slope: null, validDatedObservations: points.length }
  const numerator = points.reduce((sum, point, index) => sum + (years[index] - meanYear) * (point.y - meanValue), 0)
  return {
    slope: Math.round((numerator / denominator) * 1e6) / 1e6,
    validDatedObservations: points.length,
  }
}

function rechargeBlockKey(value) {
  const name = value == null ? '' : String(value).trim()
  return !name || ['nan', '<na>', 'none', '-', '—'].includes(name.toLowerCase()) ? '[unreported block]' : name
}

const rechargeBlockRows = computed(() => {
  const groups = rechargeAnalysis.value?.groups || []
  const byBlock = new Map()
  for (const record of rechargeAnalysis.value?.observations || []) {
    const name = rechargeBlockKey(record.block)
    if (!byBlock.has(name)) byBlock.set(name, [])
    byBlock.get(name).push(record)
  }
  const mergedGroups = new Map()
  for (const group of groups) {
    const name = rechargeBlockKey(group.group)
    const current = mergedGroups.get(name)
    if (!current) {
      mergedGroups.set(name, { ...group, group: name })
      continue
    }
    current.records += group.records
    current.valid_measurements += group.valid_measurements
    current.earliest = [current.earliest, group.earliest].filter(Boolean).sort()[0] || null
    current.latest = [current.latest, group.latest].filter(Boolean).sort().at(-1) || null
  }
  const rows = [...mergedGroups.values()].map((group) => {
    const name = group.group
    const trend = fitSourceTrend(byBlock.get(name) || [])
    const spanStart = Date.parse(`${group.earliest}T00:00:00Z`)
    const spanEnd = Date.parse(`${group.latest}T00:00:00Z`)
    return {
      ...group,
      group: name,
      sourceTrend: trend.slope,
      validDatedObservations: trend.validDatedObservations,
      coverageDays: Number.isFinite(spanStart) && Number.isFinite(spanEnd) ? spanEnd - spanStart : 0,
    }
  })
  const eligible = rows.filter((row) => row.group !== '[unreported block]' && row.sourceTrend != null && row.validDatedObservations >= 3)
    .sort((a, b) => Math.abs(b.sourceTrend) - Math.abs(a.sourceTrend)
      || b.validDatedObservations - a.validDatedObservations
      || b.coverageDays - a.coverageDays
      || a.group.localeCompare(b.group))
  const rankByName = new Map(eligible.map((row, index) => [row.group, index + 1]))
  return rows.sort((a, b) => {
    const rankA = rankByName.get(a.group) || Number.MAX_SAFE_INTEGER
    const rankB = rankByName.get(b.group) || Number.MAX_SAFE_INTEGER
    return rankA - rankB || a.group.localeCompare(b.group)
  }).map((row) => ({ ...row, rank: rankByName.get(row.group) || null }))
})

async function loadRechargeScreening() {
  rechargeAnalysisLoading.value = true
  rechargeAnalysisError.value = ''
  try {
    const [analysisResponse, observationsResponse] = await Promise.all([
      axios.get('/api/v1/analysis', { params: { dataset: 'quarterly_2021_2025', group_by: 'Block', limit: 500 } }),
      axios.get('/api/v1/observations', { params: { dataset: 'quarterly_2021_2025', limit: 5000 } }),
    ])
    rechargeAnalysis.value = {
      ...analysisResponse.data,
      observations: observationsResponse.data.records || [],
    }
  } catch (requestError) {
    rechargeAnalysisError.value = requestError.response?.data?.error || requestError.message || 'Could not load quarterly block evidence.'
    rechargeAnalysis.value = null
  } finally {
    rechargeAnalysisLoading.value = false
  }
}

async function loadPredictionWells() {
  predictionWellsLoading.value = true
  predictionError.value = ''
  try {
    const response = await axios.get('/api/v1/wells', { params: {
      dataset: 'monthly', district: 'AJMER', status: 'inferred_unambiguous', limit: 1000,
    } })
    const wells = response.data?.wells
    if (!Array.isArray(wells)) {
      throw new Error('The wells API response did not contain a wells array.')
    }
    predictionWells.value = wells
      .filter((well) => well && typeof well.well_id === 'string' && well.identity_status === 'inferred_unambiguous')
      .map((well) => ({
        well_id: well.well_id,
        well_type: well.well_type || 'Well type unavailable',
        block: well.source_attribute_variants?.Block?.[0] || 'Block unavailable',
      }))
    if (!predictionWells.value.some((well) => well.well_id === selectedPredictionWellId.value)) {
      selectedPredictionWellId.value = predictionWells.value[0]?.well_id || ''
    }
    if (!selectedPredictionWellId.value) predictionHistory.value = []
  } catch (requestError) {
    console.error('Failed to load eligible Ajmer wells:', requestError)
    predictionError.value = requestError.response?.data?.error || requestError.message || 'Could not load eligible Ajmer wells.'
    predictionWells.value = []
    predictionHistory.value = []
  } finally {
    predictionWellsLoading.value = false
  }
}

async function loadPredictionHistory(wellId) {
  predictionHistory.value = []
  predictionError.value = ''
  if (!wellId) return
  predictionHistoryLoading.value = true
  try {
    const response = await axios.get(`/api/v1/wells/${encodeURIComponent(wellId)}/observations`)
    if (selectedPredictionWellId.value === wellId) predictionHistory.value = response.data.records || []
  } catch (requestError) {
    if (selectedPredictionWellId.value === wellId) {
      predictionError.value = requestError.response?.data?.error || 'Could not load this well’s observations.'
    }
  } finally {
    predictionHistoryLoading.value = false
  }
}

watch(selectedPredictionWellId, loadPredictionHistory)
async function loadQualityAnalysis() {
  qualityLoading.value = true
  qualityError.value = ''
  groupAnalysis.value = null
  if (selectedDataset.value === 'monthly') groupBy.value = 'Block'
  else if (!['Block', 'Station'].includes(groupBy.value)) groupBy.value = 'Station'
  try {
    const [qualityResponse, analysisResponse] = await Promise.all([
      qualityResults.value ? Promise.resolve({ data: qualityResults.value }) : axios.get('/api/v1/data-quality'),
      axios.get('/api/v1/analysis', { params: { dataset: selectedDataset.value, group_by: groupBy.value, limit: 100 } }),
    ])
    qualityResults.value = qualityResponse.data
    groupAnalysis.value = analysisResponse.data
  } catch (requestError) {
    qualityError.value = requestError.response?.data?.error || 'Could not load quality analysis.'
  } finally {
    qualityLoading.value = false
  }
}

async function loadDashboard() {
  loading.value = true
  error.value = ''
  observations.value = []
  stations.value = []
  trendChart?.destroy()
  try {
    const stationRequest = selectedDataset.value === 'monthly'
      ? axios.get('/api/v1/wells', { params: { dataset: 'monthly', district: 'AJMER', limit: 10000 } })
      : axios.get('/api/v1/stations', { params: { dataset: selectedDataset.value } })
    const [summaryResponse, observationResponse, stationResponse] = await Promise.all([
      axios.get('/api/v1/summary'),
      axios.get('/api/v1/observations', { params: { dataset: selectedDataset.value, limit: 1500, ...(blockFilter.value ? { block: blockFilter.value } : {}) } }),
      stationRequest,
    ])
    summary.value = summaryResponse.data
    observations.value = observationResponse.data.records || []
    stations.value = selectedDataset.value === 'monthly'
      ? stationResponse.data.wells.map((well) => ({
        id: well.well_id,
        label: well.well_id,
        latitude: well.latitude,
        longitude: well.longitude,
        block: well.source_attribute_variants?.Block?.[0] || 'Block unavailable',
        observations: well.source_record_count,
        detail: `${well.well_type} · ${well.identity_status} inferred ID`,
        identityStatus: well.identity_status,
      }))
      : (Array.isArray(stationResponse.data) ? stationResponse.data : stationResponse.data.stations || []).map((station) => ({
        id: station.Station,
        label: station.Station,
        latitude: station.latitude,
        longitude: station.longitude,
        block: station.block || 'Block unavailable',
        observations: station.observations,
        detail: 'Source station ID',
      }))
    loading.value = false
    await new Promise((resolve) => requestAnimationFrame(resolve))
    drawTrend()
    drawMap()
  } catch (requestError) {
    error.value = requestError.response?.data?.error || 'Could not load groundwater data. Check that the Flask API is running.'
    loading.value = false
  }
}

function drawTrend() {
  if (!chartCanvas.value) return
  trendChart?.destroy()
  const series = [...observations.value].sort((a, b) => a.date.localeCompare(b.date))
  trendChart = new Chart(chartCanvas.value, {
    type: 'scatter',
    data: { datasets: [{
      label: currentMeta.value?.cadence === 'Monthly' ? 'Monthly source value' : 'Quarterly groundwater level (m)',
      data: series.map((item) => ({ x: Date.parse(`${item.date}T00:00:00Z`), y: item.water_level, location: item.location })),
      showLine: false, borderColor: '#087f79', backgroundColor: 'rgba(32,184,164,.68)',
      pointRadius: series.length > 160 ? 2 : 4, pointHoverRadius: 6,
    }] },
    options: { maintainAspectRatio: false, interaction: { intersect: false, mode: 'index' },
      plugins: { legend: { display: false }, tooltip: { backgroundColor: '#10252c', padding: 12,
        callbacks: {
          title: (items) => items.length ? new Date(items[0].parsed.x).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric', timeZone: 'UTC' }) : '',
          label: (item) => `${item.raw.location}: ${item.parsed.y}${currentMeta.value?.cadence === 'Monthly' ? ' (source unit unspecified)' : ' m'}`,
        },
      } },
      scales: { x: { type: 'linear', grid: { display: false }, ticks: { color: '#85999e', maxTicksLimit: 7, maxRotation: 0,
        callback: (value) => new Date(Number(value)).toLocaleDateString('en-IN', { month: 'short', year: '2-digit', timeZone: 'UTC' }) },
        title: { display: true, text: 'Observation date', color: '#6c8085' } },
        y: { grid: { color: '#e9eff0' }, ticks: { color: '#85999e' }, title: { display: true, text: currentMeta.value?.cadence === 'Monthly' ? 'Source value · unit unspecified' : 'Groundwater level · m', color: '#6c8085' } } },
    },
  })
}

function drawMap() {
  if (!mapElement.value) return
  if (!stationMap) {
    stationMap = L.map(mapElement.value, { scrollWheelZoom: false, zoomControl: false }).setView([26.45, 74.65], 8)
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', { attribution: '&copy; OpenStreetMap contributors', maxZoom: 18 }).addTo(stationMap)
    L.control.zoom({ position: 'topright' }).addTo(stationMap)
    markerLayer = L.layerGroup().addTo(stationMap)
  }
  markerLayer.clearLayers()
  const valid = stations.value.filter((s) => Number.isFinite(Number(s.latitude)) && Number.isFinite(Number(s.longitude)) && Math.abs(Number(s.latitude)) <= 90 && Math.abs(Number(s.longitude)) <= 180)
  valid.forEach((station) => {
    const popup = document.createElement('div')
    const title = document.createElement('strong')
    title.textContent = station.label
    const detail = document.createElement('div')
    detail.textContent = `${station.block} · ${station.detail}`
    const count = document.createElement('div')
    count.textContent = `${station.observations} source observations`
    popup.append(title, detail, count)
    const needsReview = station.identityStatus === 'review_required'
    L.circleMarker([Number(station.latitude), Number(station.longitude)], {
      radius: 6,
      color: needsReview ? '#9a7027' : '#087f79',
      weight: 2,
      fillColor: needsReview ? '#e6b95b' : '#20c6b3',
      fillOpacity: .85,
    })
      .bindPopup(popup).addTo(markerLayer)
  })
  if (valid.length) stationMap.fitBounds(L.latLngBounds(valid.map((s) => [Number(s.latitude), Number(s.longitude)])), { padding: [25, 25], maxZoom: 10 })
  setTimeout(() => stationMap.invalidateSize(), 50)
}

watch([selectedDataset, blockFilter], loadDashboard)
watch(selectedDataset, () => { if (activeView.value === 'Data quality & analysis') loadQualityAnalysis() })
watch(groupBy, () => { if (activeView.value === 'Data quality & analysis') loadQualityAnalysis() })
watch(activeView, (view) => {
  if (['Overview', 'Groundwater explorer', 'Groundwater map'].includes(view)) {
    nextTick(() => {
      drawTrend()
      drawMap()
      if (view === 'Groundwater map') setTimeout(() => stationMap?.invalidateSize(), 60)
    })
  }
  if (view === 'Data quality & analysis') loadQualityAnalysis()
  if (view === 'Decline prediction') loadPredictionWells()
  if (view === 'Recharge planner') loadRechargeScreening()
})
onMounted(loadDashboard)
</script>

<template>
  <div class="app-shell">
    <aside class="sidebar">
      <a class="brand" href="#overview" @click="activeView = 'Overview'"><span class="brand-mark"><svg viewBox="0 0 40 40" aria-hidden="true"><path d="M20 4C15 12 8 19 8 26a12 12 0 0 0 24 0C32 19 25 12 20 4Z"/><path d="M14 27c1 4 4 6 8 6"/></svg></span><span><strong>AquaPredict</strong><small>GROUNDWATER INTELLIGENCE</small></span></a>
      <div class="nav-label">WORKSPACE</div><nav><button v-for="item in ['Overview', 'Groundwater explorer', 'Groundwater map', 'Data quality & analysis']" :key="item" :class="['nav-item', { active: activeView === item }]" @click="activeView = item"><span class="nav-icon">{{ item === 'Overview' ? '◫' : item === 'Groundwater map' ? '⌖' : item === 'Data quality & analysis' ? '▤' : '≋' }}</span>{{ item }}</button></nav>
      <div class="nav-label tools-label">PLANNING TOOLS</div><nav><button v-for="item in ['Decline prediction', 'Recharge planner']" :key="item" :class="['nav-item', { active: activeView === item }]" @click="activeView = item"><span class="nav-icon">{{ item === 'Decline prediction' ? '⌁' : '◉' }}</span>{{ item }}<span class="soon-dot"></span></button></nav>
      <div class="sidebar-spacer"></div><div class="pilot-card"><span class="pulse"></span><div><b>Ajmer pilot area</b><small>Rajasthan, India</small></div><span class="chevron">⌄</span></div><div class="sidebar-foot">ENIGMA 2.0 <span>•</span> PROBLEM EN2-10</div>
    </aside>

    <main class="main-content">
      <header class="topbar"><div class="breadcrumb">AquaPredict <span>/</span> <b>{{ activeView }}</b></div><div class="top-actions"><span class="live-status source-status"><i></i> SOURCE CSVs</span><span class="date-chip">{{ new Date().toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' }) }}</span><div class="avatar">AP</div></div></header>
      <div v-if="error" class="alert error-alert"><strong>Data connection issue</strong><span>{{ error }}</span><button @click="loadDashboard">Retry</button></div>
      <div v-if="loading" class="loading-banner"><span class="spinner"></span> Loading verified groundwater records…</div>

      <template v-if="activeView === 'Decline prediction' || activeView === 'Recharge planner'">
        <section class="page-heading"><div><div class="eyebrow">AQUAPREDICT · AJMER PILOT</div><h1>{{ activeView === 'Recharge planner' ? 'Aquifer Recharge Planner' : activeView }}</h1><p>{{ activeView === 'Recharge planner' ? 'Evidence-led recharge assessment for the Ajmer pilot.' : 'Evidence-led groundwater planning for the Ajmer pilot.' }}</p></div></section>

        <template v-if="activeView === 'Decline prediction'">
          <section class="panel persistence-panel">
            <div class="panel-heading"><div><div class="eyebrow">LOCATION-BASED BASELINE</div><h2>Well history and persistence estimate</h2><p>Select an unambiguous inferred Ajmer well to inspect its source history.</p></div><label class="prediction-well-select"><span>REGISTERED AJMER WELL</span><select v-model="selectedPredictionWellId" :disabled="predictionWellsLoading || !predictionWells.length"><option value="">{{ predictionWellsLoading ? 'Loading eligible wells…' : 'Select a well' }}</option><option v-for="well in predictionWells" :key="well.well_id" :value="well.well_id">{{ well.well_id }} · {{ well.well_type }} · {{ well.block }}</option></select></label></div>
            <div v-if="predictionError" class="baseline-message error">{{ predictionError }}</div>
            <div v-else-if="predictionHistoryLoading" class="baseline-message">Loading this well’s source observations…</div>
            <template v-else-if="selectedPredictionWellId">
              <div class="persistence-result">
                <div><span class="eyebrow">PERSISTENCE ESTIMATE · NEXT OBSERVATION</span><strong v-if="persistenceObservation">{{ persistenceObservation.water_level }}</strong><strong v-else>Not available</strong><small v-if="persistenceObservation">Carried forward from the latest source measurement · unit unconfirmed</small><small v-else>No valid dated numeric observation is available for this well.</small></div>
                <div v-if="persistenceObservation" class="baseline-source"><span>Latest observation used</span><b>{{ persistenceObservation.observation_date }}</b><span>Source unit remains unconfirmed.</span></div>
              </div>
            </template>
            <div v-else-if="!predictionWellsLoading" class="baseline-message">No inferred_unambiguous Ajmer wells are currently available.</div>
          </section>
          <div v-if="selectedPredictionWellId && !predictionError && !predictionHistoryLoading" class="history-scene-divider">
            <div><span>MONITORING RECORD</span><strong>History behind this estimate</strong></div>
            <span class="history-record-count">{{ chronologicalPredictionHistory.length.toLocaleString('en-IN') }} source records</span>
          </div>
          <section v-if="selectedPredictionWellId && !predictionError && !predictionHistoryLoading" class="panel prediction-history-panel">
            <div class="panel-heading"><div><div class="eyebrow">CHRONOLOGICAL SOURCE HISTORY</div><h2>Historical observations</h2><p>Recorded values and dates for the selected well, shown in source order.</p></div><span class="source-tag">{{ chronologicalPredictionHistory.length.toLocaleString('en-IN') }} RECORDS</span></div>
            <div class="table-scroll prediction-history-table"><table><thead><tr><th>OBSERVATION DATE</th><th>SOURCE MEASUREMENT</th><th>SOURCE ROW</th></tr></thead><tbody><tr v-for="(record, index) in chronologicalPredictionHistory" :key="`${record.observation_date}-${record.source_row}-${index}`"><td>{{ record.observation_date || 'Date unavailable' }}</td><td>{{ record.water_level ?? '—' }} <span class="unit">unit unconfirmed</span></td><td>{{ record.source_row ?? '—' }}</td></tr><tr v-if="!chronologicalPredictionHistory.length"><td colspan="3" class="empty-row">No source observations are available for this well.</td></tr></tbody></table></div>
          </section>
          <section class="panel model-status-panel model-architecture-panel">
            <div class="model-status-top"><div><div class="eyebrow">SEPARATE ML MODEL STATUS</div><h2>Two event-based XGBoost forecast targets</h2></div><span class="model-validation-label">Model validation</span></div>
            <p>Model artifacts have been loaded and structurally inspected. Reproducible inference validation remains in progress.</p>
            <div class="model-facts architecture-facts"><article><b>H1 · FORECAST TARGET</b><strong>Next recorded observation</strong><small>347 ordered model features</small></article><article><b>H2 · FORECAST TARGET</b><strong>Second-next observation</strong><small>336 ordered model features</small></article><article><b>MODEL FAMILY</b><strong>XGBoost 3.4.1</strong><small>H1 and H2 files loaded and inspected</small></article></div>
          </section>
        </template>

        <template v-else>
          <section class="panel recharge-context-panel">
            <div class="recharge-context-copy"><div class="eyebrow">GROUNDWATER CONTEXT · {{ currentMeta?.label }}</div><h2>Monitoring observations provide the starting context</h2><p>Explore historical groundwater records and the monitoring locations represented in the selected source. These observations inform context; they do not determine recharge suitability on their own.</p></div>
            <div class="recharge-context-stats"><article><span>Ajmer quarterly records · 2021–2025 source</span><strong>{{ rechargeQuarterlySummary?.ajmer_records?.toLocaleString('en-IN') ?? '—' }}</strong></article><article><span>Distinct source stations</span><strong>{{ rechargeQuarterlySummary?.locations?.toLocaleString('en-IN') ?? '—' }}</strong></article><article><span>Observed date coverage</span><strong>{{ rechargeQuarterlySummary?.earliest || '—' }} <i>to</i> {{ rechargeQuarterlySummary?.latest || '—' }}</strong></article></div>
          </section>

          <section class="recharge-workflow" aria-label="Recharge assessment workflow">
            <article class="recharge-stage stage-context"><div class="stage-top"><span>01</span><small>OBSERVED INPUT</small></div><h2>Groundwater Context</h2><p>Review historical observations and monitoring coverage.</p><b>Source-backed</b></article>
            <article class="recharge-stage"><div class="stage-top"><span>02</span><small>SPATIAL INPUTS</small></div><h2>Spatial Evidence</h2><p>Assemble and validate the six evidence categories below.</p><b>Evidence catalogue</b></article>
            <article class="recharge-stage"><div class="stage-top"><span>03</span><small>DECISION PROCESS</small></div><h2>Suitability Assessment</h2><p>Evaluate evidence, uncertainty and field conditions.</p><b>Method framework</b></article>
          </section>

          <section class="panel area-shortlist-panel">
            <div class="panel-heading"><div><div class="eyebrow">PRELIMINARY MONITORING SCREEN</div><h2>Priority Areas for Further Field Investigation</h2><p>Quarterly records with source District = AJMER, grouped by the reported Block field. Prioritization is descriptive and intended to guide investigation only.</p></div><span class="source-tag">SOURCE OBSERVATIONS</span></div>
            <div v-if="rechargeAnalysisLoading" class="baseline-message">Calculating block-level evidence from quarterly observations…</div>
            <div v-else-if="rechargeAnalysisError" class="baseline-message error">{{ rechargeAnalysisError }}</div>
            <div v-else-if="rechargeBlockRows.length" class="table-scroll shortlist-table"><table><thead><tr><th>RANK</th><th>BLOCK</th><th>OBSERVATIONS</th><th>VALID MEASUREMENTS</th><th>DATE COVERAGE</th><th>DESCRIPTIVE SOURCE-VALUE TREND</th><th>INVESTIGATION PRIORITY &amp; REASON</th></tr></thead><tbody><tr v-for="row in rechargeBlockRows" :key="row.group"><td>{{ row.rank ?? '—' }}</td><td><strong>{{ row.group === '[unreported block]' ? 'Unreported / placeholder' : row.group }}</strong></td><td>{{ row.records.toLocaleString('en-IN') }}</td><td>{{ row.valid_measurements.toLocaleString('en-IN') }}</td><td>{{ row.earliest || '—' }} <span>to</span> {{ row.latest || '—' }}</td><td>{{ row.sourceTrend == null ? `Not calculated · ${row.validDatedObservations} valid dated observations` : `${row.sourceTrend > 0 ? '+' : ''}${row.sourceTrend.toFixed(6)} source-value units/year` }}</td><td><strong>{{ row.rank ? `Rank ${row.rank} · further investigation` : 'Not ranked' }}</strong><small>{{ row.rank ? `Sorted by absolute trend; tie-breaks use ${row.validDatedObservations} valid dated observations and date span.` : row.group === '[unreported block]' ? 'No usable administrative block label; not assigned an area rank.' : row.sourceTrend == null ? `Trend requires at least 3 valid dated observations with date variation; ${row.validDatedObservations} available.` : 'Trend available, but this group is not eligible for area ranking.' }}</small></td></tr></tbody></table></div>
            <div v-else-if="!rechargeAnalysisLoading && !rechargeAnalysisError" class="baseline-message">No block-level quarterly observations are available to summarize.</div>
            <p class="ranking-method">Ranking rule: eligible blocks are ordered by the absolute ordinary-least-squares slope of all valid, dated quarterly source measurements within each block. Ties are ordered by valid dated observation count, then date span, then block name. Slope sign is shown only as a source-value direction; no decline or recovery interpretation is assigned. The source schedule is irregular, station-level differences are not adjusted, and source Block labels are not reconciled against a verified district boundary or merged across spelling variants.</p>
          </section>

          <section class="panel recharge-catalogue">
            <div class="panel-heading"><div><div class="eyebrow">SPATIAL EVIDENCE CATALOGUE</div><h2>Inputs for a future assessment</h2><p>Geology, soil, DEM/slope, geomorphology, drainage and rainfall layers have not yet been acquired and validated.</p></div></div>
            <div class="recharge-evidence-grid"><article v-for="layer in rechargeLayers" :key="layer.name"><span class="evidence-icon">{{ layer.icon }}</span><div><strong>{{ layer.name }}</strong><p>{{ layer.role }}</p><small>Evidence category</small></div></article></div>
          </section>

          <section class="panel recharge-method-panel">
            <div class="method-heading"><div class="eyebrow">ASSESSMENT METHODOLOGY</div><h2>How evidence contributes</h2></div>
            <div class="method-points"><p><b>Terrain & slope</b> help explain runoff pathways.</p><p><b>Geology & geomorphology</b> provide aquifer and landform context.</p><p><b>Soil</b> helps assess near-surface infiltration.</p><p><b>Drainage & rainfall</b> provide hydrological context.</p><p><b>Final suitability</b> requires validated spatial analysis, uncertainty review and field verification.</p></div>
          </section>

          <section class="panel spatial-workspace">
            <div class="spatial-illustration" aria-hidden="true"><svg viewBox="0 0 520 240" preserveAspectRatio="xMidYMid slice"><path d="M-30 160C48 98 92 210 166 145S288 86 350 137s121 12 206-52M-25 192c73-67 116 37 190-24s125-61 190-12 124 16 190-38M-12 120C63 59 104 171 178 107S296 49 359 99s120 10 191-45"/><path d="M56 238c30-49 75-58 113-46s63 7 92-28 85-44 116-18 55 36 96 14M104 3c25 28 42 52 33 78s1 40 25 54 26 39 10 65"/></svg><span class="illustration-mark">⌖</span></div>
            <div class="spatial-copy"><div class="eyebrow">SPATIAL ASSESSMENT WORKSPACE</div><h2>Site screening will appear here</h2><p>Validated GIS layers are required before spatial screening can be shown. This workspace will support evidence review and field verification; it does not currently display suitability results.</p><span class="workspace-note">No scores or site recommendations are shown.</span></div>
          </section>
        </template>
      </template>

      <template v-else-if="activeView === 'Data quality & analysis'">
        <section class="page-heading"><div><div class="eyebrow">DATA VALIDATION <span>/</span> AJMER, RAJASTHAN</div><h1>Data quality &amp; exploratory analysis</h1><p>Dataset-specific checks and descriptive summaries of observed source records.</p></div><label class="dataset-control"><span>ANALYSIS SOURCE</span><select v-model="selectedDataset"><option v-for="dataset in datasets" :key="dataset.id" :value="dataset.id">{{ dataset.label }}</option></select></label></section>
        <div v-if="qualityError" class="alert error-alert"><strong>Analysis unavailable</strong><span>{{ qualityError }}</span><button @click="loadQualityAnalysis">Retry</button></div>
        <div v-if="qualityLoading" class="loading-banner"><span class="spinner"></span> Checking source records and calculating summaries…</div>
        <section class="quality-intro panel"><div><div class="eyebrow">METHOD AND SCOPE</div><h2>Each source is analyzed independently</h2><p>Ajmer is selected from the source District field. Monthly “Water Level” is not pooled with quarterly meter measurements. Duplicate candidates, coordinate issues, and statistical outliers are flagged only; no source records are removed.</p></div><span class="source-tag">OBSERVED DATA ONLY</span></section>
        <section class="quality-grid" v-if="qualityResults"><article v-for="dataset in datasets" :key="dataset.id" class="panel quality-card"><div class="panel-heading"><div><div class="eyebrow">{{ dataset.cadence.toUpperCase() }} SOURCE</div><h2>{{ dataset.label }}</h2></div><span class="quality-records">{{ qualityResults[dataset.id]?.records?.toLocaleString('en-IN') ?? '—' }} <small>rows</small></span></div><div class="quality-lines"><div><span>Missing measurement values</span><b>{{ qualityResults[dataset.id]?.missing_values?.[qualityResults[dataset.id]?.measurement_field]?.missing_percent ?? '—' }}%</b></div><div><span>Duplicate candidate rows</span><b>{{ qualityResults[dataset.id]?.duplicates?.duplicate_rows_involved?.toLocaleString('en-IN') ?? '—' }}</b></div><div><span>IQR review flags</span><b>{{ qualityResults[dataset.id]?.measurements?.iqr_outlier_flags?.toLocaleString('en-IN') ?? '—' }}</b></div><div><span>Out-of-range coordinates</span><b>{{ (qualityResults[dataset.id]?.coordinates?.out_of_range_latitude || 0) + (qualityResults[dataset.id]?.coordinates?.out_of_range_longitude || 0) }}</b></div><div><span>Observation period</span><b>{{ qualityResults[dataset.id]?.date_coverage?.earliest || '—' }} – {{ qualityResults[dataset.id]?.date_coverage?.latest || '—' }}</b></div></div></article></section>
        <section v-if="qualityResults?.[selectedDataset]" class="content-grid quality-detail-grid"><article class="panel"><div class="panel-heading"><div><div class="eyebrow">FIELD COMPLETENESS</div><h2>Missing values by field</h2><p>Ajmer records · blank and null source cells counted as missing.</p></div></div><div class="quality-lines"><div v-for="(item, field) in qualityResults[selectedDataset].missing_values" :key="field"><span>{{ field }} <small v-if="!item.available">· not in this source</small></span><b>{{ item.available ? `${item.missing_count.toLocaleString('en-IN')} (${item.missing_percent}%)` : 'N/A' }}</b></div></div></article><article class="panel"><div class="panel-heading"><div><div class="eyebrow">MEASUREMENT REVIEW</div><h2>Flags for inspection</h2><p>No automatic exclusions or corrections.</p></div></div><div class="quality-lines"><div><span>Non-numeric measurement values</span><b>{{ qualityResults[selectedDataset].measurements.non_numeric_values }}</b></div><div><span>Non-finite numeric values</span><b>{{ qualityResults[selectedDataset].measurements.non_finite_values }}</b></div><div><span>Statistical IQR outlier flags</span><b>{{ qualityResults[selectedDataset].measurements.iqr_outlier_flags }}</b></div><div><span>Valid coordinate pairs</span><b>{{ qualityResults[selectedDataset].coordinates.valid_pair_count.toLocaleString('en-IN') }}</b></div><div><span>Invalid latitude / longitude</span><b>{{ qualityResults[selectedDataset].coordinates.out_of_range_latitude }} / {{ qualityResults[selectedDataset].coordinates.out_of_range_longitude }}</b></div><div><span>Distinct observation dates</span><b>{{ qualityResults[selectedDataset].date_coverage.gaps.unique_observation_dates.toLocaleString('en-IN') }}</b></div><div><span>Median observed date interval</span><b>{{ qualityResults[selectedDataset].date_coverage.gaps.within_location_interval_days.median ?? '—' }} days</b></div></div></article></section>
        <section v-if="groupAnalysis" class="panel records-panel analysis-panel"><div class="panel-heading records-heading"><div><div class="eyebrow">HISTORICAL GROUP SUMMARY</div><h2>{{ groupAnalysis.group_by }}-wise observed values</h2><p>Sorted by record count · limited to {{ groupAnalysis.groups_returned }} of {{ groupAnalysis.groups_available }} groups.</p></div><label class="group-control"><span>GROUP BY</span><select v-model="groupBy"><option value="Block">Block</option><option v-if="selectedDataset !== 'monthly'" value="Station">Station</option></select></label></div><div class="table-scroll"><table><thead><tr><th>{{ groupAnalysis.group_by.toUpperCase() }}</th><th>RECORDS</th><th>VALID VALUES</th><th>MEAN</th><th>MEDIAN</th><th>MIN – MAX</th><th>RAW-VALUE SLOPE / YEAR</th></tr></thead><tbody><tr v-for="row in groupAnalysis.groups" :key="row.group"><td><strong>{{ row.group }}</strong></td><td>{{ row.records }}</td><td>{{ row.valid_measurements }}</td><td>{{ row.mean ?? '—' }}</td><td>{{ row.median ?? '—' }}</td><td>{{ row.minimum ?? '—' }} – {{ row.maximum ?? '—' }}</td><td>{{ row.descriptive_trend ? `${row.descriptive_trend.value_change_per_year} (${row.descriptive_trend.raw_value_direction})` : 'Insufficient dated values' }}</td></tr></tbody></table></div><div class="analysis-caveat">{{ groupAnalysis.trend_method }} {{ groupAnalysis.limitations }} A rising or falling raw value is not itself classified as groundwater decline.</div></section>
        <section v-if="qualityResults?.[selectedDataset]" class="panel methodology-panel"><div class="eyebrow">READING THESE RESULTS</div><p><b>Duplicate candidates:</b> quarterly Station + observation date; monthly block + village + coordinates + date. <b>Outlier flags:</b> dataset-specific 1.5 × IQR fences, which identify values for review and do not establish invalidity. <b>Date gaps:</b> report observed intervals only; the source does not provide a validated visit schedule. <b>Trends:</b> ordinary least-squares slope against elapsed years, requiring at least three dated values per group. Seasonal effects and groundwater-level sign conventions are not resolved, so slopes are descriptive only—not predictions or confirmed decline.</p></section>
      </template>

      <template v-else>
        <section class="page-heading"><div><div class="eyebrow">GROUNDWATER MONITORING <span>/</span> AJMER, RAJASTHAN</div><h1>{{ activeView === 'Groundwater explorer' ? 'Groundwater explorer' : activeView === 'Groundwater map' ? 'Monitoring network' : 'Groundwater overview' }}</h1><p>Explore observed groundwater records for the Ajmer pilot area.</p></div><label class="dataset-control"><span>DATA SOURCE</span><select v-model="selectedDataset"><option v-for="dataset in datasets" :key="dataset.id" :value="dataset.id">{{ dataset.label }}</option></select></label></section>
        <section class="kpi-grid"><article class="kpi-card"><div class="kpi-top"><span>AJMER OBSERVATIONS</span><span class="kpi-icon teal">≋</span></div><div class="kpi-value">{{ currentSummary?.ajmer_records?.toLocaleString('en-IN') ?? '—' }}</div><div class="kpi-note">Records in selected source</div></article><article class="kpi-card"><div class="kpi-top"><span>MAPPED LOCATIONS</span><span class="kpi-icon blue">⌖</span></div><div class="kpi-value">{{ stations.length ? stations.length.toLocaleString('en-IN') : '—' }}</div><div class="kpi-note">{{ selectedDataset === 'monthly' ? 'Inferred wells with valid coordinates' : 'Source stations with valid coordinates' }}</div></article><article class="kpi-card"><div class="kpi-top"><span>OBSERVATION PERIOD</span><span class="kpi-icon amber">◷</span></div><div class="kpi-value period">{{ currentSummary?.earliest || '—' }} <span>→</span> {{ currentSummary?.latest || '—' }}</div><div class="kpi-note">{{ currentSummary?.valid_dates?.toLocaleString('en-IN') || 0 }} records with valid dates</div></article><article class="kpi-card"><div class="kpi-top"><span>VALID LEVEL VALUES</span><span class="kpi-icon violet">⌁</span></div><div class="kpi-value">{{ currentSummary?.valid_levels?.toLocaleString('en-IN') ?? '—' }}</div><div class="kpi-note">{{ selectedDataset === 'monthly' ? 'Source unit unspecified; missing values unfilled' : 'Meter field; missing values unfilled' }}</div></article></section>
        <section class="content-grid"><article class="panel trend-panel"><div class="panel-heading"><div><div class="eyebrow">OBSERVED RECORDS · NO LOCATION AVERAGING</div><h2>Observed groundwater values by date</h2><p>{{ currentMeta?.label }} · Ajmer district · each point is one source observation</p></div><span class="source-tag">{{ currentMeta?.cadence }} SOURCE</span></div><div v-if="!loading && !observations.length" class="empty-state">No valid observations are available for this selection.</div><div v-else class="chart-wrap"><canvas ref="chartCanvas"></canvas></div><div class="panel-foot"><span><i class="legend-dot"></i> Individual observed value</span><span>{{ observations.length.toLocaleString('en-IN') }} records displayed</span></div></article><article class="panel map-panel"><div class="panel-heading"><div><div class="eyebrow">SPATIAL COVERAGE</div><h2>{{ selectedDataset === 'monthly' ? 'Inferred monthly well locations' : 'Quarterly station locations' }}</h2><p>Source coordinates passing latitude/longitude range checks</p></div><button class="text-button" @click="activeView = 'Groundwater map'">Explore map ↗</button></div><div v-if="!loading && !stations.length" class="empty-state map-empty">No source locations with valid coordinates.</div><div ref="mapElement" class="leaflet-map"></div><div class="panel-foot"><span><i class="legend-dot"></i> {{ selectedDataset === 'monthly' ? 'Inferred source well' : 'Source station' }}</span><span>{{ stations.length.toLocaleString('en-IN') }} locations mapped</span></div></article></section>
        <section class="panel records-panel"><div class="panel-heading records-heading"><div><div class="eyebrow">FIELD OBSERVATIONS</div><h2>Recent groundwater records</h2><p>Showing observed values from the selected source only.</p></div><div class="filter-wrap"><span>⌕</span><input v-model="blockFilter" placeholder="Filter by block" aria-label="Filter by block"></div></div><div class="records-scene-strip"><div><span>OBSERVATION STREAM</span><strong>{{ currentMeta?.label }} · source records</strong></div><span class="records-strip-mark" aria-hidden="true">⌁</span></div><div class="table-scroll"><table><thead><tr><th>OBSERVATION DATE</th><th>LOCATION / STATION</th><th>BLOCK</th><th>GROUNDWATER VALUE</th><th>COORDINATES</th></tr></thead><tbody><tr v-for="(record, index) in observations.slice(0, 12)" :key="`${record.date}-${record.location}-${index}`"><td><span class="record-date">{{ record.date }}</span></td><td><strong>{{ record.location }}</strong><small>{{ record.measurement_type }}</small></td><td><span class="record-block">{{ record.block || '—' }}</span></td><td><b class="record-level">{{ record.water_level }}</b> <span class="unit">{{ currentMeta?.cadence === 'Monthly' ? 'source unit' : 'm' }}</span></td><td><span class="record-coordinates">{{ record.latitude != null && record.longitude != null ? `${record.latitude.toFixed(4)}, ${record.longitude.toFixed(4)}` : '—' }}</span></td></tr><tr v-if="!loading && !observations.length"><td colspan="5" class="empty-row">No records match this filter.</td></tr></tbody></table></div><div class="table-foot">Source: NWIC / Rajasthan groundwater monitoring CSVs · Original source fields and units retained.</div></section>
        <footer class="page-footer"><span>AquaPredict AI <b>·</b> ENIGMA 2.0</span><span>Observed values only · Predictions and recharge assessment pending validated integration</span></footer>
      </template>
    </main>
  </div>
</template>
