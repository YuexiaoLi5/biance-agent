<template>
  <div class="market-analysis">
    <h2>📊 市场技术分析</h2>

    <!-- 选择交易对 -->
    <div class="symbol-selector">
      <label>选择交易对：</label>
      <select v-model="selectedSymbol" @change="loadAnalysis">
        <option v-for="symbol in availableSymbols" :key="symbol" :value="symbol">
          {{ symbol }}
        </option>
      </select>
      <button @click="loadAnalysis" :disabled="loading">刷新分析</button>
    </div>

    <!-- 加载状态 -->
    <div v-if="loading" class="loading">
      <p>🔄 正在分析市场数据...</p>
    </div>

    <!-- 错误状态 -->
    <div v-else-if="error" class="error">
      <p>❌ {{ error }}</p>
    </div>

    <!-- 分析结果 -->
    <div v-else-if="analysis" class="analysis-results">
      <!-- 基本信息 -->
      <div class="basic-info">
        <h3>📈 {{ analysis.symbol }} 市场概览</h3>
        <div class="info-grid">
          <div class="info-item">
            <span class="label">当前价格：</span>
            <span class="value">${{ analysis.current_price.toFixed(2) }}</span>
          </div>
          <div class="info-item">
            <span class="label">数据质量：</span>
            <span class="value quality-good" v-if="analysis.data_quality.indicators_calculated">
              ✅ 完整 ({{ analysis.data_quality.available_periods }} 周期)
            </span>
            <span class="value quality-warning" v-else>
              ⚠️ 有限数据
            </span>
          </div>
          <div class="info-item">
            <span class="label">最后更新：</span>
            <span class="value">{{ formatTimestamp(analysis.timestamp) }}</span>
          </div>
        </div>
      </div>

      <!-- 市场状态 -->
      <div class="market-status">
        <h3>🎯 市场状态</h3>
        <div class="status-grid">
          <div class="status-item">
            <span class="label">趋势：</span>
            <span :class="getTrendClass(analysis.market_status.trend)">
              {{ getTrendText(analysis.market_status.trend) }}
            </span>
          </div>
          <div class="status-item">
            <span class="label">强度：</span>
            <span :class="getStrengthClass(analysis.market_status.strength)">
              {{ getStrengthText(analysis.market_status.strength) }}
            </span>
          </div>
          <div class="status-item">
            <span class="label">波动率：</span>
            <span :class="getVolatilityClass(analysis.market_status.volatility)">
              {{ getVolatilityText(analysis.market_status.volatility) }}
            </span>
          </div>
          <div class="status-item">
            <span class="label">动量：</span>
            <span :class="getMomentumClass(analysis.market_status.momentum)">
              {{ getMomentumText(analysis.market_status.momentum) }}
            </span>
          </div>
        </div>
      </div>

      <!-- 技术指标 -->
      <div class="technical-indicators">
        <h3>📊 技术指标</h3>
        <div class="indicators-grid">
          <!-- 移动平均线 -->
          <div class="indicator-group">
            <h4>📈 移动平均线 (MA)</h4>
            <div class="indicator-list">
              <div v-if="analysis.technical_indicators.MA5" class="indicator-item">
                <span class="name">MA5:</span>
                <span class="value">{{ analysis.technical_indicators.MA5.toFixed(2) }}</span>
              </div>
              <div v-if="analysis.technical_indicators.MA10" class="indicator-item">
                <span class="name">MA10:</span>
                <span class="value">{{ analysis.technical_indicators.MA10.toFixed(2) }}</span>
              </div>
              <div v-if="analysis.technical_indicators.MA20" class="indicator-item">
                <span class="name">MA20:</span>
                <span class="value">{{ analysis.technical_indicators.MA20.toFixed(2) }}</span>
              </div>
              <div v-if="analysis.technical_indicators.MA50" class="indicator-item">
                <span class="name">MA50:</span>
                <span class="value">{{ analysis.technical_indicators.MA50.toFixed(2) }}</span>
              </div>
            </div>
          </div>

          <!-- RSI -->
          <div class="indicator-group">
            <h4>📊 RSI 相对强弱指数</h4>
            <div v-if="analysis.technical_indicators.RSI" class="rsi-indicator">
              <div class="rsi-value" :class="getRSIClass(analysis.technical_indicators.RSI)">
                {{ analysis.technical_indicators.RSI.toFixed(1) }}
              </div>
              <div class="rsi-label">
                {{ getRSIText(analysis.technical_indicators.RSI) }}
              </div>
            </div>
          </div>

          <!-- MACD -->
          <div class="indicator-group">
            <h4>📈 MACD 指数平滑异同移动平均线</h4>
            <div class="indicator-list">
              <div v-if="analysis.technical_indicators.MACD" class="indicator-item">
                <span class="name">MACD:</span>
                <span class="value">{{ analysis.technical_indicators.MACD.toFixed(4) }}</span>
              </div>
              <div v-if="analysis.technical_indicators.MACD_signal" class="indicator-item">
                <span class="name">Signal:</span>
                <span class="value">{{ analysis.technical_indicators.MACD_signal.toFixed(4) }}</span>
              </div>
              <div v-if="analysis.technical_indicators.MACD_histogram" class="indicator-item">
                <span class="name">Histogram:</span>
                <span :class="getMACDClass(analysis.technical_indicators.MACD_histogram)">
                  {{ analysis.technical_indicators.MACD_histogram.toFixed(4) }}
                </span>
              </div>
            </div>
          </div>

          <!-- 布林带 -->
          <div class="indicator-group">
            <h4>🎯 布林带 (Bollinger Bands)</h4>
            <div class="indicator-list">
              <div v-if="analysis.technical_indicators.BB_upper" class="indicator-item">
                <span class="name">Upper:</span>
                <span class="value">{{ analysis.technical_indicators.BB_upper.toFixed(2) }}</span>
              </div>
              <div v-if="analysis.technical_indicators.BB_middle" class="indicator-item">
                <span class="name">Middle:</span>
                <span class="value">{{ analysis.technical_indicators.BB_middle.toFixed(2) }}</span>
              </div>
              <div v-if="analysis.technical_indicators.BB_lower" class="indicator-item">
                <span class="name">Lower:</span>
                <span class="value">{{ analysis.technical_indicators.BB_lower.toFixed(2) }}</span>
              </div>
            </div>
          </div>

          <!-- 动量和波动率 -->
          <div class="indicator-group">
            <h4>⚡ 动量 & 波动率</h4>
            <div class="indicator-list">
              <div v-if="analysis.technical_indicators.momentum" class="indicator-item">
                <span class="name">动量 (10日):</span>
                <span :class="getMomentumValueClass(analysis.technical_indicators.momentum)">
                  {{ analysis.technical_indicators.momentum.toFixed(1) }}%
                </span>
              </div>
              <div v-if="analysis.technical_indicators.volatility" class="indicator-item">
                <span class="name">波动率 (年化):</span>
                <span :class="getVolatilityValueClass(analysis.technical_indicators.volatility)">
                  {{ analysis.technical_indicators.volatility.toFixed(1) }}%
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 价格行为 -->
      <div class="price-action">
        <h3>💹 价格行为分析</h3>
        <div class="action-grid">
          <div class="action-item">
            <span class="label">近期最高：</span>
            <span class="value">${{ analysis.price_action.recent_high.toFixed(2) }}</span>
          </div>
          <div class="action-item">
            <span class="label">近期最低：</span>
            <span class="value">${{ analysis.price_action.recent_low.toFixed(2) }}</span>
          </div>
          <div class="action-item">
            <span class="label">日涨幅：</span>
            <span :class="getChangeClass(analysis.price_action.price_change_1d)">
              {{ analysis.price_action.price_change_1d.toFixed(2) }}%
            </span>
          </div>
          <div class="action-item">
            <span class="label">5日涨幅：</span>
            <span :class="getChangeClass(analysis.price_action.price_change_5d)">
              {{ analysis.price_action.price_change_5d.toFixed(2) }}%
            </span>
          </div>
        </div>
      </div>

      <!-- 成交量分析 -->
      <div class="volume-analysis">
        <h3>📊 成交量分析</h3>
        <div class="volume-grid">
          <div class="volume-item">
            <span class="label">平均成交量：</span>
            <span class="value">{{ analysis.volume_analysis.avg_volume.toFixed(0) }}</span>
          </div>
          <div class="volume-item">
            <span class="label">当前成交量：</span>
            <span class="value">{{ analysis.volume_analysis.current_volume.toFixed(0) }}</span>
          </div>
          <div class="volume-item">
            <span class="label">成交量趋势：</span>
            <span :class="getVolumeTrendClass(analysis.volume_analysis.volume_trend)">
              {{ getVolumeTrendText(analysis.volume_analysis.volume_trend) }}
            </span>
          </div>
        </div>
      </div>

      <!-- 趋势分析 -->
      <div class="trend-analysis">
        <h3>📈 趋势分析</h3>
        <div class="trend-grid">
          <div class="trend-item">
            <span class="label">主要趋势：</span>
            <span :class="getTrendDirectionClass(analysis.trend_analysis.primary_trend)">
              {{ getTrendDirectionText(analysis.trend_analysis.primary_trend) }}
            </span>
          </div>
          <div class="trend-item">
            <span class="label">中期趋势：</span>
            <span :class="getTrendDirectionClass(analysis.trend_analysis.intermediate_trend)">
              {{ getTrendDirectionText(analysis.trend_analysis.intermediate_trend) }}
            </span>
          </div>
          <div class="trend-item">
            <span class="label">短期趋势：</span>
            <span :class="getTrendDirectionClass(analysis.trend_analysis.short_trend)">
              {{ getTrendDirectionText(analysis.trend_analysis.short_trend) }}
            </span>
          </div>
          <div class="trend-item">
            <span class="label">趋势强度：</span>
            <div class="strength-bar">
              <div class="strength-fill" :style="{ width: analysis.trend_analysis.trend_strength * 100 + '%' }"></div>
            </div>
            <span class="strength-text">{{ (analysis.trend_analysis.trend_strength * 100).toFixed(0) }}%</span>
          </div>
        </div>
      </div>

      <!-- 风险指标 -->
      <div class="risk-metrics">
        <h3>⚠️ 风险指标</h3>
        <div class="risk-grid">
          <div class="risk-item">
            <span class="label">夏普比率：</span>
            <span :class="getSharpeClass(analysis.risk_metrics.sharpe_ratio)">
              {{ analysis.risk_metrics.sharpe_ratio.toFixed(2) }}
            </span>
          </div>
          <div class="risk-item">
            <span class="label">最大回撤：</span>
            <span :class="getDrawdownClass(analysis.risk_metrics.max_drawdown)">
              {{ analysis.risk_metrics.max_drawdown.toFixed(2) }}%
            </span>
          </div>
          <div class="risk-item">
            <span class="label">波动率：</span>
            <span :class="getRiskVolatilityClass(analysis.risk_metrics.volatility)">
              {{ analysis.risk_metrics.volatility.toFixed(2) }}%
            </span>
          </div>
        </div>
      </div>

      <!-- 持仓信息（如果有） -->
      <div v-if="analysis.position" class="position-info">
        <h3>💼 当前持仓</h3>
        <div class="position-grid">
          <div class="position-item">
            <span class="label">持仓数量：</span>
            <span class="value">{{ analysis.position.quantity.toFixed(6) }}</span>
          </div>
          <div class="position-item">
            <span class="label">平均成本：</span>
            <span class="value">${{ analysis.position.avg_price.toFixed(2) }}</span>
          </div>
          <div class="position-item">
            <span class="label">未实现盈亏：</span>
            <span :class="getPnLClass(analysis.position.current_pnl)">
              ${{ analysis.position.current_pnl.toFixed(2) }}
              ({{ analysis.position.pnl_percentage.toFixed(2) }}%)
            </span>
          </div>
          <div class="position-item">
            <span class="label">持仓状态：</span>
            <span :class="getPositionStatusClass(analysis.position.status)">
              {{ analysis.position.status }}
            </span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { getMarketAnalysis } from '@/api/agent'
import type { MarketAnalysisResponse } from '@/types/agent'

// 响应式数据
const selectedSymbol = ref('BTCUSDT')
const analysis = ref<MarketAnalysisResponse['analysis'] | null>(null)
const loading = ref(false)
const error = ref('')

// 可用交易对
const availableSymbols = [
  'BTCUSDT', 'ETHUSDT', 'ADAUSDT', 'SOLUSDT', 'DOTUSDT',
  'LINKUSDT', 'UNIUSDT', 'AAVEUSDT', 'SUSHIUSDT', 'COMPUSDT'
]

// 加载市场分析
const loadAnalysis = async () => {
  loading.value = true
  error.value = ''

  try {
    const result = await getMarketAnalysis(selectedSymbol.value, 50)
    analysis.value = result.analysis
  } catch (err: any) {
    error.value = err.response?.data?.detail || err.message || '加载分析数据失败'
    console.error('Market analysis error:', err)
  } finally {
    loading.value = false
  }
}

// 格式化时间戳
const formatTimestamp = (timestamp: string) => {
  return new Date(timestamp).toLocaleString('zh-CN')
}

// 趋势相关方法
const getTrendClass = (trend: string) => {
  switch (trend) {
    case 'uptrend': return 'trend-up'
    case 'downtrend': return 'trend-down'
    default: return 'trend-sideways'
  }
}

const getTrendText = (trend: string) => {
  switch (trend) {
    case 'uptrend': return '📈 上升趋势'
    case 'downtrend': return '📉 下降趋势'
    default: return '➡️ 横盘震荡'
  }
}

// 强度相关方法
const getStrengthClass = (strength: string) => {
  switch (strength) {
    case 'strong': return 'strength-strong'
    case 'weak': return 'strength-weak'
    default: return 'strength-neutral'
  }
}

const getStrengthText = (strength: string) => {
  switch (strength) {
    case 'strong': return '强'
    case 'weak': return '弱'
    default: return '中性'
  }
}

// 波动率相关方法
const getVolatilityClass = (volatility: string) => {
  switch (volatility) {
    case 'high': return 'volatility-high'
    case 'low': return 'volatility-low'
    default: return 'volatility-normal'
  }
}

const getVolatilityText = (volatility: string) => {
  switch (volatility) {
    case 'high': return '高波动'
    case 'low': return '低波动'
    default: return '正常波动'
  }
}

// 动量相关方法
const getMomentumClass = (momentum: string) => {
  switch (momentum) {
    case 'bullish': return 'momentum-bullish'
    case 'bearish': return 'momentum-bearish'
    default: return 'momentum-neutral'
  }
}

const getMomentumText = (momentum: string) => {
  switch (momentum) {
    case 'bullish': return '看涨'
    case 'bearish': return '看跌'
    default: return '中性'
  }
}

// RSI相关方法
const getRSIClass = (rsi: number) => {
  if (rsi >= 70) return 'rsi-overbought'
  if (rsi <= 30) return 'rsi-oversold'
  return 'rsi-neutral'
}

const getRSIText = (rsi: number) => {
  if (rsi >= 70) return '超买区'
  if (rsi <= 30) return '超卖区'
  return '正常区'
}

// MACD相关方法
const getMACDClass = (histogram: number) => {
  return histogram >= 0 ? 'macd-positive' : 'macd-negative'
}

// 动量数值相关方法
const getMomentumValueClass = (momentum: number) => {
  if (momentum > 5) return 'value-positive'
  if (momentum < -5) return 'value-negative'
  return 'value-neutral'
}

// 波动率数值相关方法
const getVolatilityValueClass = (volatility: number) => {
  if (volatility > 50) return 'value-high'
  if (volatility < 20) return 'value-low'
  return 'value-normal'
}

// 价格变动相关方法
const getChangeClass = (change: number) => {
  if (change > 0) return 'change-positive'
  if (change < 0) return 'change-negative'
  return 'change-neutral'
}

// 成交量趋势相关方法
const getVolumeTrendClass = (trend: string) => {
  switch (trend) {
    case 'increasing': return 'volume-increasing'
    case 'decreasing': return 'volume-decreasing'
    default: return 'volume-stable'
  }
}

const getVolumeTrendText = (trend: string) => {
  switch (trend) {
    case 'increasing': return '📈 增加'
    case 'decreasing': return '📉 减少'
    default: return '➡️ 稳定'
  }
}

// 趋势方向相关方法
const getTrendDirectionClass = (trend: string) => {
  switch (trend) {
    case 'bullish': return 'trend-bullish'
    case 'bearish': return 'trend-bearish'
    default: return 'trend-neutral'
  }
}

const getTrendDirectionText = (trend: string) => {
  switch (trend) {
    case 'bullish': return '🐂 多头'
    case 'bearish': return '🐻 空头'
    default: return '⚖️ 中性'
  }
}

// 风险指标相关方法
const getSharpeClass = (sharpe: number) => {
  if (sharpe > 1.5) return 'risk-excellent'
  if (sharpe > 1.0) return 'risk-good'
  if (sharpe > 0.5) return 'risk-fair'
  return 'risk-poor'
}

const getDrawdownClass = (drawdown: number) => {
  if (drawdown < 0.05) return 'risk-low'
  if (drawdown < 0.10) return 'risk-medium'
  if (drawdown < 0.20) return 'risk-high'
  return 'risk-critical'
}

const getRiskVolatilityClass = (volatility: number) => {
  if (volatility < 20) return 'risk-low'
  if (volatility < 40) return 'risk-medium'
  return 'risk-high'
}

// 盈亏相关方法
const getPnLClass = (pnl: number) => {
  return pnl >= 0 ? 'pnl-positive' : 'pnl-negative'
}

// 持仓状态相关方法
const getPositionStatusClass = (status: string) => {
  return status === '持有' ? 'position-long' : 'position-neutral'
}

// 组件挂载时加载数据
onMounted(() => {
  loadAnalysis()
})
</script>

<style scoped>
.market-analysis {
  max-width: 1200px;
  margin: 0 auto;
  padding: 20px;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}

.symbol-selector {
  margin-bottom: 30px;
  padding: 20px;
  background: #f8f9fa;
  border-radius: 8px;
  display: flex;
  align-items: center;
  gap: 15px;
}

.symbol-selector select {
  padding: 8px 12px;
  border: 1px solid #ddd;
  border-radius: 4px;
  font-size: 16px;
}

.symbol-selector button {
  padding: 8px 16px;
  background: #007bff;
  color: white;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  font-size: 14px;
}

.symbol-selector button:hover:not(:disabled) {
  background: #0056b3;
}

.symbol-selector button:disabled {
  background: #6c757d;
  cursor: not-allowed;
}

.loading, .error {
  text-align: center;
  padding: 40px;
  font-size: 18px;
}

.analysis-results {
  display: grid;
  gap: 30px;
}

.basic-info, .market-status, .technical-indicators,
.price-action, .volume-analysis, .trend-analysis,
.risk-metrics, .position-info {
  background: white;
  border-radius: 8px;
  padding: 20px;
  box-shadow: 0 2px 4px rgba(0,0,0,0.1);
}

.basic-info h3, .market-status h3, .technical-indicators h3,
.price-action h3, .volume-analysis h3, .trend-analysis h3,
.risk-metrics h3, .position-info h3 {
  margin-top: 0;
  margin-bottom: 20px;
  color: #333;
  border-bottom: 2px solid #f0f0f0;
  padding-bottom: 10px;
}

.info-grid, .status-grid, .action-grid, .volume-grid,
.trend-grid, .risk-grid, .position-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
  gap: 15px;
}

.info-item, .status-item, .action-item, .volume-item,
.trend-item, .risk-item, .position-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 10px 0;
  border-bottom: 1px solid #f0f0f0;
}

.label {
  font-weight: 500;
  color: #666;
}

.value {
  font-weight: 600;
  font-size: 16px;
}

/* 质量状态 */
.quality-good { color: #28a745; }
.quality-warning { color: #ffc107; }

/* 趋势状态 */
.trend-up { color: #28a745; font-weight: bold; }
.trend-down { color: #dc3545; font-weight: bold; }
.trend-sideways { color: #6c757d; }

/* 强度状态 */
.strength-strong { color: #28a745; }
.strength-weak { color: #dc3545; }
.strength-neutral { color: #ffc107; }

/* 波动率状态 */
.volatility-high { color: #dc3545; }
.volatility-low { color: #28a745; }
.volatility-normal { color: #ffc107; }

/* 动量状态 */
.momentum-bullish { color: #28a745; }
.momentum-bearish { color: #dc3545; }
.momentum-neutral { color: #6c757d; }

/* 技术指标样式 */
.indicators-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 20px;
}

.indicator-group {
  background: #f8f9fa;
  padding: 15px;
  border-radius: 6px;
}

.indicator-group h4 {
  margin-top: 0;
  margin-bottom: 15px;
  color: #333;
  font-size: 14px;
}

.indicator-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.indicator-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 4px 0;
}

.indicator-item .name {
  font-weight: 500;
  color: #666;
  font-size: 14px;
}

.indicator-item .value {
  font-weight: 600;
  font-size: 14px;
}

/* RSI特殊样式 */
.rsi-indicator {
  text-align: center;
  padding: 20px;
}

.rsi-value {
  font-size: 24px;
  font-weight: bold;
  margin-bottom: 5px;
}

.rsi-overbought { color: #dc3545; }
.rsi-oversold { color: #28a745; }
.rsi-neutral { color: #ffc107; }

.rsi-label {
  font-size: 12px;
  color: #666;
}

/* MACD样式 */
.macd-positive { color: #28a745; }
.macd-negative { color: #dc3545; }

/* 数值颜色 */
.value-positive { color: #28a745; }
.value-negative { color: #dc3545; }
.value-neutral { color: #6c757d; }
.value-high { color: #dc3545; }
.value-low { color: #28a745; }
.value-normal { color: #ffc107; }

/* 变动颜色 */
.change-positive { color: #28a745; }
.change-negative { color: #dc3545; }
.change-neutral { color: #6c757d; }

/* 成交量趋势 */
.volume-increasing { color: #28a745; }
.volume-decreasing { color: #dc3545; }
.volume-stable { color: #6c757d; }

/* 趋势方向 */
.trend-bullish { color: #28a745; font-weight: bold; }
.trend-bearish { color: #dc3545; font-weight: bold; }
.trend-neutral { color: #6c757d; }

/* 趋势强度条 */
.strength-bar {
  flex: 1;
  height: 8px;
  background: #e9ecef;
  border-radius: 4px;
  margin: 0 10px;
  overflow: hidden;
}

.strength-fill {
  height: 100%;
  background: linear-gradient(90deg, #dc3545, #ffc107, #28a745);
  transition: width 0.3s ease;
}

.strength-text {
  font-weight: 600;
  color: #333;
}

/* 风险指标 */
.risk-excellent { color: #28a745; font-weight: bold; }
.risk-good { color: #20c997; }
.risk-fair { color: #ffc107; }
.risk-poor { color: #dc3545; font-weight: bold; }

.risk-low { color: #28a745; }
.risk-medium { color: #ffc107; }
.risk-high { color: #fd7e14; }
.risk-critical { color: #dc3545; font-weight: bold; }

/* 盈亏 */
.pnl-positive { color: #28a745; font-weight: bold; }
.pnl-negative { color: #dc3545; font-weight: bold; }

/* 持仓状态 */
.position-long { color: #28a745; font-weight: bold; }
.position-neutral { color: #6c757d; }

@media (max-width: 768px) {
  .market-analysis {
    padding: 10px;
  }

  .indicators-grid {
    grid-template-columns: 1fr;
  }

  .info-grid, .status-grid, .action-grid, .volume-grid,
  .trend-grid, .risk-grid, .position-grid {
    grid-template-columns: 1fr;
  }
}
</style>
