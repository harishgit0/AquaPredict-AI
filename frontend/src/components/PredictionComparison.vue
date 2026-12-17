<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Chart, registerables } from 'chart.js'

Chart.register(...registerables)

const props = defineProps({
  observations: { type: Array, default: () => [] },
  prediction: { type: Object, default: null },
  unit: { type: String, default: '' },
})

const canvas = ref(null)
let chart

function renderChart() {
  chart?.destroy()
  if (!canvas.value || !props.prediction?.forecasts?.length) return

  const observed = props.observations.filter((point) => Number.isFinite(point.value))
  const forecasts = props.prediction.forecasts
  const labels = [...new Set([...observed.map((point) => point.date), ...forecasts.map((point) => point.date)])].sort()
  const observedByDate = new Map(observed.map((point) => [point.date, point.value]))
  const predictedByDate = new Map(forecasts.map((point) => [point.date, point.value]))
  const lowerByDate = new Map(forecasts.map((point) => [point.date, point.lower_bound ?? null]))
  const upperByDate = new Map(forecasts.map((point) => [point.date, point.upper_bound ?? null]))
  const hasIntervals = forecasts.some((point) => point.lower_bound != null && point.upper_bound != null)
  const datasets = [{
    label: 'Observed', data: labels.map((date) => observedByDate.get(date) ?? null),
    borderColor: '#177d91', backgroundColor: '#177d91', pointRadius: 2, borderWidth: 2, tension: .2,
  }]
  if (hasIntervals) {
    datasets.push(
      { label: 'Interval lower bound', data: labels.map((date) => lowerByDate.get(date) ?? null), borderColor: 'transparent', pointRadius: 0, fill: false },
      { label: 'Prediction interval', data: labels.map((date) => upperByDate.get(date) ?? null), borderColor: 'transparent', backgroundColor: 'rgba(30, 181, 160, .16)', pointRadius: 0, fill: '-1' },
    )
  }
  datasets.push({
    label: 'Predicted', data: labels.map((date) => predictedByDate.get(date) ?? null),
    borderColor: '#17a991', backgroundColor: '#17a991', pointRadius: 3, borderWidth: 2, borderDash: [6, 4], tension: .2,
  })

  chart = new Chart(canvas.value, {
    type: 'line',
    data: { labels, datasets },
    options: {
      maintainAspectRatio: false,
      interaction: { intersect: false, mode: 'index' },
      plugins: { legend: { position: 'bottom' } },
      scales: {
        x: { grid: { display: false }, ticks: { maxTicksLimit: 8, maxRotation: 0 } },
        y: { title: { display: Boolean(props.unit), text: props.unit } },
      },
    },
  })
}

watch(() => [props.observations, props.prediction, props.unit], async () => {
  await nextTick()
  renderChart()
}, { deep: true })
onMounted(renderChart)
onBeforeUnmount(() => chart?.destroy())
</script>

<template>
  <section class="prediction-comparison" aria-live="polite">
    <template v-if="prediction?.forecasts?.length">
      <div class="comparison-heading">
        <strong>Observed and predicted values</strong>
        <span>{{ prediction.target }} · {{ prediction.unit }}</span>
      </div>
      <div class="comparison-chart"><canvas ref="canvas" aria-label="Observed and predicted groundwater values"></canvas></div>
      <p class="model-attribution">Model {{ prediction.model_metadata?.model_version }} · training data through {{ prediction.model_metadata?.training_data_through }}</p>
    </template>
    <div v-else class="comparison-pending">
      <span class="comparison-symbol">↗</span>
      <span><strong>Actual vs predicted comparison is ready for model integration.</strong><small>No forecast is displayed until a validated model response is available.</small></span>
    </div>
  </section>
</template>

<style scoped>
.prediction-comparison{margin-top:20px;text-align:left}.comparison-heading{display:flex;justify-content:space-between;gap:12px;color:#315158;font-size:10px}.comparison-heading span,.model-attribution{color:#829397;font-size:8px}.comparison-chart{height:220px;margin-top:8px}.model-attribution{margin-top:8px}.comparison-pending{display:flex;align-items:center;gap:11px;padding:13px;border:1px dashed #d8e8e5;border-radius:8px;background:#f8fcfb;color:#52716f;font-size:9px}.comparison-pending strong,.comparison-pending small{display:block}.comparison-pending small{margin-top:4px;color:#849698;font-size:8px}.comparison-symbol{display:grid;place-items:center;width:28px;height:28px;border-radius:8px;background:#e4f7f1;color:#149987;font-size:16px}
</style>
