<script setup>
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import axios from 'axios'
import L from 'leaflet'
import { Chart, registerables } from 'chart.js'
import PredictionComparison from './components/PredictionComparison.vue'
import 'leaflet/dist/leaflet.css'

Chart.register(...registerables)

const datasets = [
  { id: 'quarterly_2021_2025', label: 'Quarterly · 2021–2025', cadence: 'Quarterly' },
  { id: 'quarterly_1991_2020', label: 'Quarterly · 1991–2020', cadence: 'Quarterly' },
  { id: 'monthly', label: 'Monthly · 2011–2024', cadence: 'Monthly' },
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
const predictionLocations = ref([])
const predictionLocationId = ref('')
const predictionHorizon = ref(6)
const predictionResult = ref(null)
const predictionStatus = ref('')
const predictionLoading = ref(false)
const predictionLocationsLoading = ref(false)
const predictionError = ref('')
const loading = ref(true)
const error = ref('')
const activeView = ref('Overview')
const chartCanvas = ref(null)
const mapElement = ref(null)
const blockFilter = ref('')
let trendChart
let stationMap
let markerLayer

const currentMeta = computed(() => datasets.find((item) => item.id === selectedDataset.value))
const currentSummary = computed(() => summary.value?.[selectedDataset.value])
const selectedPredictionLocation = computed(() => predictionLocations.value.find((location) => location.id === predictionLocationId.value) || null)

async function loadPredictionLocations() {
  predictionLocationsLoading.value = true
  predictionError.value = ''
  predictionResult.value = null
  try {
    if (selectedDataset.value === 'monthly') {
      const response = await axios.get('/api/v1/wells', { params: { dataset: 'monthly', district: 'AJMER', limit: 10000 } })
      predictionLocations.value = response.data.wells.map((well) => ({
        id: well.well_id,
        label: `${well.well_id} · ${well.well_type} · ${well.latitude}, ${well.longitude}`,
        status: well.identity_status,
        statusLabel: well.identity_status === 'review_required' ? well.identity_conflicts.join(', ') : 'Inferred; provisional',
      }))
    } else {
      const response = await axios.get('/api/v1/stations', { params: { dataset: selectedDataset.value } })
      const stationRows = Array.isArray(response.data) ? response.data : response.data.stations || []
      predictionLocations.value = stationRows.map((station) => ({
        id: station.Station,
        label: `${station.Station} · ${station.block || 'Block unavailable'}`,
        status: 'source_station',
        statusLabel: 'Source station identifier',
      }))
    }
    predictionLocationId.value = predictionLocations.value.find((location) => location.status !== 'review_required')?.id || ''
  } catch (requestError) {
    predictionError.value = requestError.response?.data?.error || 'Could not load location identifiers.'
    predictionLocations.value = []
  } finally {
    predictionLocationsLoading.value = false
  }
}

async function requestPrediction() {
  predictionStatus.value = ''
  predictionError.value = ''
  predictionResult.value = null
  predictionLoading.value = true
  const payload = {
    dataset: selectedDataset.value,
    target: selectedDataset.value === 'monthly' ? 'water_level' : 'groundwater_level',
    horizon: Number(predictionHorizon.value),
    as_of_date: new Date().toISOString().slice(0, 10),
  }
  if (selectedDataset.value === 'monthly') payload.well_id = predictionLocationId.value
  else payload.location_id = predictionLocationId.value
  try {
    const response = await axios.post('/api/v1/predictions', payload)
    if (response.data.status === 'ok') predictionResult.value = response.data
    predictionStatus.value = response.data.message || response.data.status
  } catch (requestError) {
    const response = requestError.response?.data
    if (response?.status === 'model_pending' || response?.status === 'well_identity_review_required') predictionStatus.value = response.message || response.error
    else predictionError.value = response?.error || 'Prediction request could not be validated.'
  } finally {
    predictionLoading.value = false
  }
}

async function loadQualityAnalysis() {
  qualityLoading.value = true
  qualityError.value = ''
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
  try {
    const [summaryResponse, observationResponse, stationResponse] = await Promise.all([
      axios.get('/api/v1/summary'),
      axios.get('/api/v1/observations', { params: { dataset: selectedDataset.value, limit: 1500, ...(blockFilter.value ? { block: blockFilter.value } : {}) } }),
      axios.get('/api/v1/stations', { params: { dataset: selectedDataset.value } }),
    ])
    summary.value = summaryResponse.data
    observations.value = observationResponse.data.records || []
    stations.value = Array.isArray(stationResponse.data) ? stationResponse.data : stationResponse.data.stations || []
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
    type: 'line',
    data: { labels: series.map((item) => item.date), datasets: [{
      label: currentMeta.value?.cadence === 'Monthly' ? 'Monthly source value' : 'Quarterly groundwater level (m)',
      data: series.map((item) => item.water_level), borderColor: '#20b8a4', backgroundColor: 'rgba(32,184,164,.1)',
      fill: true, tension: .28, pointRadius: series.length > 160 ? 0 : 2, pointHoverRadius: 5, borderWidth: 2,
    }] },
    options: { maintainAspectRatio: false, interaction: { intersect: false, mode: 'index' },
      plugins: { legend: { display: false }, tooltip: { backgroundColor: '#10252c', padding: 12 } },
      scales: { x: { grid: { display: false }, ticks: { color: '#85999e', maxTicksLimit: 7, maxRotation: 0 } },
        y: { grid: { color: '#e9eff0' }, ticks: { color: '#85999e' }, title: { display: true, text: currentMeta.value?.cadence === 'Monthly' ? 'Source value · original unit' : 'Groundwater level · m', color: '#6c8085' } } },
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
  valid.forEach((station) => L.circleMarker([Number(station.latitude), Number(station.longitude)], { radius: 6, color: '#087f79', weight: 2, fillColor: '#20c6b3', fillOpacity: .85 })
    .bindPopup(`<strong>${station.Station}</strong><br>${station.block || 'Block unavailable'}<br>${station.observations} observations`).addTo(markerLayer))
  if (valid.length) stationMap.fitBounds(L.latLngBounds(valid.map((s) => [Number(s.latitude), Number(s.longitude)])), { padding: [25, 25], maxZoom: 10 })
  setTimeout(() => stationMap.invalidateSize(), 50)
}

watch([selectedDataset, blockFilter], loadDashboard)
watch(selectedDataset, () => { if (activeView.value === 'Data quality & analysis') loadQualityAnalysis() })
watch(selectedDataset, () => { if (activeView.value === 'Decline prediction') loadPredictionLocations() })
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
  if (view === 'Decline prediction') loadPredictionLocations()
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
      <header class="topbar"><div class="breadcrumb">AquaPredict <span>/</span> <b>{{ activeView }}</b></div><div class="top-actions"><span class="live-status"><i></i> LIVE DATA</span><span class="date-chip">{{ new Date().toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' }) }}</span><div class="avatar">AP</div></div></header>
      <div v-if="error" class="alert error-alert"><strong>Data connection issue</strong><span>{{ error }}</span><button @click="loadDashboard">Retry</button></div>
      <div v-if="loading" class="loading-banner"><span class="spinner"></span> Loading verified groundwater records…</div>

      <template v-if="activeView === 'Decline prediction' || activeView === 'Recharge planner'"><section class="page-heading"><div><div class="eyebrow">AQUAPREDICT · AJMER PILOT</div><h1>{{ activeView }}</h1><p>Decision support for groundwater resilience planning.</p></div></section><section class="pending-panel"><div class="pending-icon">{{ activeView === 'Decline prediction' ? '⌁' : '◉' }}</div><div class="eyebrow">INTEGRATION IN PROGRESS</div><h2>Coming soon — model/data integration pending.</h2><p>{{ activeView === 'Decline prediction' ? 'A validated forecasting model from the ML team is required before this tool can produce predictions.' : 'Verified rainfall, soil, geology, geomorphology, slope and drainage layers are required before recharge suitability can be assessed.' }}</p><div class="pending-foot"><span class="status-pill">● Pending validation</span><span>No estimates or suitability scores are shown.</span></div><form v-if="activeView === 'Decline prediction'" class="prediction-controls" @submit.prevent="requestPrediction"><label><span>SOURCE DATASET</span><select v-model="selectedDataset"><option v-for="dataset in datasets" :key="dataset.id" :value="dataset.id">{{ dataset.label }}</option></select></label><label class="prediction-location"><span>{{ selectedDataset === 'monthly' ? 'REGISTERED WELL ID' : 'MONITORING STATION' }}</span><select v-model="predictionLocationId" :disabled="predictionLocationsLoading"><option value="">{{ predictionLocationsLoading ? 'Loading locations...' : 'Select a location' }}</option><option v-for="location in predictionLocations" :key="location.id" :value="location.id" :disabled="location.status === 'review_required'">{{ location.label }}{{ location.status === 'review_required' ? ' · review required' : '' }}</option></select></label><label><span>FORECAST HORIZON</span><select v-model.number="predictionHorizon"><option :value="6">6 steps</option><option :value="12">12 steps</option></select></label><button type="submit" :disabled="predictionLoading || !predictionLocationId">{{ predictionLoading ? 'Checking...' : 'Check model availability' }}</button></form><p v-if="selectedPredictionLocation" class="prediction-status">Identity: {{ selectedPredictionLocation.status }} · {{ selectedPredictionLocation.statusLabel }}</p><p v-if="predictionStatus" class="prediction-status">{{ predictionStatus }}</p><p v-if="predictionError" class="prediction-error">{{ predictionError }}</p><PredictionComparison v-if="activeView === 'Decline prediction'" :observations="observations.map(({ date, water_level }) => ({ date, value: water_level }))" :prediction="predictionResult" /></section></template>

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
        <section class="kpi-grid"><article class="kpi-card"><div class="kpi-top"><span>AJMER OBSERVATIONS</span><span class="kpi-icon teal">≋</span></div><div class="kpi-value">{{ currentSummary?.ajmer_records?.toLocaleString('en-IN') ?? '—' }}</div><div class="kpi-note">Records in selected source</div></article><article class="kpi-card"><div class="kpi-top"><span>MONITORING STATIONS</span><span class="kpi-icon blue">⌖</span></div><div class="kpi-value">{{ stations.length ? stations.length.toLocaleString('en-IN') : '—' }}</div><div class="kpi-note">With valid coordinates</div></article><article class="kpi-card"><div class="kpi-top"><span>OBSERVATION PERIOD</span><span class="kpi-icon amber">◷</span></div><div class="kpi-value period">{{ currentSummary?.earliest || '—' }} <span>→</span> {{ currentSummary?.latest || '—' }}</div><div class="kpi-note">{{ currentSummary?.valid_dates?.toLocaleString('en-IN') || 0 }} records with valid dates</div></article><article class="kpi-card"><div class="kpi-top"><span>VALID LEVEL VALUES</span><span class="kpi-icon violet">⌁</span></div><div class="kpi-value">{{ currentSummary?.valid_levels?.toLocaleString('en-IN') ?? '—' }}</div><div class="kpi-note">Missing values remain unfilled</div></article></section>
        <section class="content-grid"><article class="panel trend-panel"><div class="panel-heading"><div><div class="eyebrow">OBSERVED RECORDS</div><h2>Groundwater level over time</h2><p>{{ currentMeta?.label }} · Ajmer district</p></div><span class="source-tag">{{ currentMeta?.cadence }} SOURCE</span></div><div v-if="!loading && !observations.length" class="empty-state">No valid observations are available for this selection.</div><div v-else class="chart-wrap"><canvas ref="chartCanvas"></canvas></div><div class="panel-foot"><span><i class="legend-dot"></i> Observed</span><span>{{ observations.length.toLocaleString('en-IN') }} records displayed</span></div></article><article class="panel map-panel"><div class="panel-heading"><div><div class="eyebrow">SPATIAL COVERAGE</div><h2>Station locations</h2><p>Source coordinates passing range checks</p></div><button class="text-button" @click="activeView = 'Groundwater map'">Explore map ↗</button></div><div ref="mapElement" class="leaflet-map"></div><div class="panel-foot"><span><i class="legend-dot"></i> Monitoring station</span><span>{{ stations.length }} stations mapped</span></div></article></section>
        <section class="panel records-panel"><div class="panel-heading records-heading"><div><div class="eyebrow">FIELD OBSERVATIONS</div><h2>Recent groundwater records</h2><p>Showing observed values from the selected source only.</p></div><div class="filter-wrap"><span>⌕</span><input v-model="blockFilter" placeholder="Filter by block" aria-label="Filter by block"></div></div><div class="table-scroll"><table><thead><tr><th>OBSERVATION DATE</th><th>LOCATION / STATION</th><th>BLOCK</th><th>GROUNDWATER VALUE</th><th>COORDINATES</th></tr></thead><tbody><tr v-for="(record, index) in observations.slice(0, 12)" :key="`${record.date}-${record.location}-${index}`"><td>{{ record.date }}</td><td><strong>{{ record.location }}</strong><small>{{ record.measurement_type }}</small></td><td>{{ record.block || '—' }}</td><td><b>{{ record.water_level }}</b> <span class="unit">{{ currentMeta?.cadence === 'Monthly' ? 'source unit' : 'm' }}</span></td><td>{{ record.latitude != null && record.longitude != null ? `${record.latitude.toFixed(4)}, ${record.longitude.toFixed(4)}` : '—' }}</td></tr><tr v-if="!loading && !observations.length"><td colspan="5" class="empty-row">No records match this filter.</td></tr></tbody></table></div><div class="table-foot">Source: NWIC / Rajasthan groundwater monitoring CSVs · Original source fields and units retained.</div></section>
        <footer class="page-footer"><span>AquaPredict AI <b>·</b> ENIGMA 2.0</span><span>Observed values only · Predictions and recharge assessment pending validated integration</span></footer>
      </template>
    </main>
  </div>
</template>
