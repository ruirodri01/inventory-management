<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else>
      <div class="card">
        <div class="budget-header">
          <label class="stat-label" for="restock-budget">{{ t('restocking.budget') }}</label>
          <div class="stat-value">{{ formatMoney(budget) }}</div>
        </div>
        <input
          id="restock-budget"
          class="budget-slider"
          type="range"
          min="0"
          :max="maxBudget"
          :step="BUDGET_STEP"
          :value="budget"
          :disabled="submitting"
          @input="onBudgetInput"
        />
        <div class="budget-range">
          <span>{{ formatMoney(0) }}</span>
          <span>{{ formatMoney(maxBudget) }}</span>
        </div>
      </div>

      <div v-if="loadError" class="error">{{ loadError }}</div>

      <template v-if="recommendation">
        <!-- Dimmed while the figures belong to a different budget than the slider shows -->
        <div :class="{ stale: isStale }" :aria-busy="isStale">
          <div class="stats-grid">
            <div class="stat-card info">
              <div class="stat-label">{{ t('restocking.totalCost') }}</div>
              <div class="stat-value">{{ formatMoney(recommendation.total_cost) }}</div>
            </div>
            <div class="stat-card success">
              <div class="stat-label">{{ t('restocking.remaining') }}</div>
              <div class="stat-value">{{ formatMoney(recommendation.remaining_budget) }}</div>
            </div>
          </div>

          <div class="card">
            <div class="card-header">
              <h3 class="card-title">
                {{ t('restocking.recommendations') }} ({{ recommendation.items.length }})
              </h3>
              <button
                type="button"
                class="place-order-button"
                :disabled="!canPlaceOrder"
                @click="placeOrder"
              >
                {{ submitting ? t('restocking.placing') : t('restocking.placeOrder') }}
              </button>
            </div>

            <div v-if="orderError" class="error">{{ orderError }}</div>
            <div v-if="placedOrderNumber" class="success-message" role="status">
              <span>{{ t('restocking.orderPlaced', { number: placedOrderNumber }) }}</span>
              <router-link to="/orders">{{ t('nav.orders') }}</router-link>
            </div>

            <div v-if="recommendation.items.length === 0" class="empty-state">
              {{ t('restocking.noRecommendations') }}
            </div>
            <div v-else class="table-container">
              <table>
                <thead>
                  <tr>
                    <th>{{ t('restocking.table.sku') }}</th>
                    <th>{{ t('restocking.table.item') }}</th>
                    <th>{{ t('restocking.table.demandGrowth') }}</th>
                    <th>{{ t('restocking.table.quantity') }}</th>
                    <th>{{ t('restocking.table.unitCost') }}</th>
                    <th>{{ t('restocking.table.lineTotal') }}</th>
                    <th>{{ t('restocking.table.leadTime') }}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="item in recommendation.items" :key="item.sku">
                    <td><strong>{{ item.sku }}</strong></td>
                    <td>{{ translateProductName(item.name) }}</td>
                    <td>
                      <span :class="['badge', item.trend]">{{ formatGrowth(item.demand_growth_pct) }}</span>
                    </td>
                    <td><strong>{{ item.quantity.toLocaleString() }}</strong> / {{ item.needed_quantity.toLocaleString() }}</td>
                    <td>{{ formatMoney(item.unit_cost) }}</td>
                    <td><strong>{{ formatMoney(item.line_total) }}</strong></td>
                    <td>{{ t('orders.submitted.days', { count: item.lead_time_days }) }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </template>
    </div>
  </div>
</template>

<script>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrencyWithDecimals } from '../utils/currency'

const BUDGET_STEP = 500
const DEBOUNCE_MS = 250

export default {
  name: 'Restocking',
  setup() {
    const { t, currentCurrency, translateProductName } = useI18n()

    // Initial page load only; later refetches keep the page (and slider) in place
    const loading = ref(true)
    const error = ref(null)

    const budget = ref(0)
    const maxBudget = ref(0)
    const recommendation = ref(null)
    // The budget that the displayed recommendation was computed for
    const recommendedBudget = ref(null)
    const loadError = ref(null)

    const submitting = ref(false)
    const orderError = ref(null)
    const placedOrderNumber = ref(null)

    let debounceTimer = null
    let latestRequestId = 0

    const isStale = computed(() => recommendedBudget.value !== budget.value)

    // Ordering is only allowed when what is on screen matches the slider.
    // After a successful order it stays disabled until the budget changes, to avoid duplicates.
    const canPlaceOrder = computed(() => {
      return !submitting.value && !placedOrderNumber.value && !isStale.value &&
        recommendation.value?.items.length > 0
    })

    const fetchRecommendations = async () => {
      const requestId = ++latestRequestId
      const requestedBudget = budget.value
      try {
        const result = await api.getRestockRecommendations(requestedBudget)
        // A newer request was sent while this one was in flight, so drop this response
        if (requestId !== latestRequestId) return
        recommendation.value = result
        recommendedBudget.value = requestedBudget
        loadError.value = null
      } catch (err) {
        if (requestId !== latestRequestId) return
        loadError.value = `${t('restocking.loadFailed')}: ${err.message}`
      }
    }

    const onBudgetInput = (event) => {
      budget.value = Number(event.target.value)
      placedOrderNumber.value = null
      orderError.value = null

      clearTimeout(debounceTimer)
      debounceTimer = setTimeout(fetchRecommendations, DEBOUNCE_MS)
    }

    const loadInitialData = async () => {
      try {
        // A zero budget recommends nothing but reports the cost of restocking everything
        const { full_restock_cost: fullCost } = await api.getRestockRecommendations(0)
        // Round up so the far end of the slider always covers the full restock
        maxBudget.value = Math.ceil(fullCost / BUDGET_STEP) * BUDGET_STEP
        // Start near the middle, snapped to a slider step
        budget.value = Math.round(maxBudget.value / 2 / BUDGET_STEP) * BUDGET_STEP
        await fetchRecommendations()
      } catch (err) {
        error.value = `${t('restocking.loadFailed')}: ${err.message}`
      } finally {
        loading.value = false
      }
    }

    const placeOrder = async () => {
      if (!canPlaceOrder.value) return
      submitting.value = true
      orderError.value = null
      placedOrderNumber.value = null
      try {
        const order = await api.createRestockOrder(budget.value)
        placedOrderNumber.value = order.order_number
      } catch (err) {
        const detail = err.response?.data?.detail
        // FastAPI validation errors send an array in `detail`; only show plain strings
        orderError.value = `${t('restocking.orderFailed')}: ${typeof detail === 'string' ? detail : err.message}`
      } finally {
        submitting.value = false
      }
    }

    const formatMoney = (amount) => formatCurrencyWithDecimals(amount, currentCurrency.value, 2)

    const formatGrowth = (pct) => `${pct > 0 ? '+' : ''}${pct.toFixed(1)}%`

    onMounted(loadInitialData)
    onUnmounted(() => clearTimeout(debounceTimer))

    return {
      t,
      translateProductName,
      BUDGET_STEP,
      loading,
      error,
      budget,
      maxBudget,
      recommendation,
      loadError,
      submitting,
      orderError,
      placedOrderNumber,
      isStale,
      canPlaceOrder,
      onBudgetInput,
      placeOrder,
      formatMoney,
      formatGrowth
    }
  }
}
</script>

<style scoped>
.budget-header {
  display: flex;
  flex-direction: column;
  margin-bottom: 0.75rem;
}

.budget-slider {
  width: 100%;
  accent-color: #2563eb;
  cursor: pointer;
}

.budget-slider:disabled {
  cursor: not-allowed;
}

.budget-range {
  display: flex;
  justify-content: space-between;
  margin-top: 0.375rem;
  color: #64748b;
  font-size: 0.813rem;
}

.stale {
  opacity: 0.6;
  transition: opacity 0.2s ease;
}

.place-order-button {
  background: #2563eb;
  color: white;
  border: none;
  border-radius: 6px;
  padding: 0.625rem 1.25rem;
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
  transition: background-color 0.2s ease;
}

.place-order-button:hover:not(:disabled) {
  background: #1d4ed8;
}

.place-order-button:disabled {
  background: #94a3b8;
  cursor: not-allowed;
}

.success-message {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
  background: #d1fae5;
  border: 1px solid #a7f3d0;
  color: #065f46;
  padding: 1rem;
  border-radius: 8px;
  margin: 1rem 0;
  font-size: 0.938rem;
}

.success-message a {
  color: #065f46;
  font-weight: 600;
}

.empty-state {
  text-align: center;
  padding: 2rem;
  color: #64748b;
  font-size: 0.938rem;
}
</style>
