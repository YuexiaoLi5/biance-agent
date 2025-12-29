<template>
  <div class="dashboard">
    <!-- Agent 状态条（右上角固定） -->
    <div class="agent-status-bar">
      <el-card shadow="never" class="status-card">
        <div class="status-content">
          <div class="status-item">
            <span class="label">当前策略:</span>
            <el-tag v-if="agentState.current_strategy" type="success" size="small">
              {{ agentState.current_strategy }}
            </el-tag>
            <span v-else class="text-muted">无</span>
          </div>
          <div class="status-item">
            <span class="label">最近循环:</span>
            <span class="text-muted">{{ lastCycleTime || "未执行" }}</span>
          </div>
          <div class="status-item">
            <span class="label">信心度:</span>
            <el-progress
              :percentage="lastConfidence * 100"
              :color="getConfidenceColor(lastConfidence)"
              :stroke-width="8"
              :show-text="false"
              style="width: 80px"
            />
            <span class="confidence-text">{{ (lastConfidence * 100).toFixed(0) }}%</span>
          </div>
        </div>
      </el-card>
    </div>

    <!-- 主要内容区域 -->
    <el-row :gutter="16" class="main-content">
      <!-- 左侧：K 线图和指标 -->
      <el-col :span="16">
        <!-- Symbol 选择器 -->
        <el-card class="chart-card">
          <template #header>
            <div class="card-header">
              <div class="chart-controls">
                <el-select v-model="selectedSymbol" @change="onSymbolChange" style="width: 150px">
                  <el-option
                    v-for="s in status.symbols"
                    :key="s"
                    :label="s"
                    :value="s"
                  />
                </el-select>
                <el-select v-model="selectedInterval" @change="onIntervalChange" style="width: 120px; margin-left: 8px">
                  <el-option label="1分钟" value="1m" />
                  <el-option label="5分钟" value="5m" />
                  <el-option label="15分钟" value="15m" />
                  <el-option label="1小时" value="1h" />
                  <el-option label="4小时" value="4h" />
                  <el-option label="1天" value="1d" />
                </el-select>
                <el-checkbox-group v-model="selectedIndicators" style="margin-left: 16px">
                  <el-checkbox label="BOLL">布林带</el-checkbox>
                  <el-checkbox label="KDJ">KDJ</el-checkbox>
                </el-checkbox-group>
              </div>
              <div class="chart-actions">
                <el-button type="primary" link @click="refreshChart" :loading="chartLoading">
                  刷新图表
                </el-button>
                <el-button type="info" link @click="toggleDarkMode" :icon="isDarkMode ? 'Sunny' : 'Moon'">
                  {{ isDarkMode ? "浅色" : "深色" }}
                </el-button>
              </div>
            </div>
          </template>
          <!-- K 线图容器 -->
          <div ref="klineChartRef" style="width: 100%; height: 400px"></div>
          <!-- 指标图容器 -->
          <div ref="indicatorChartRef" style="width: 100%; height: 200px; margin-top: 16px"></div>
        </el-card>

        <!-- 系统状态 -->
        <el-card class="mt-16">
          <template #header>
            <span>系统状态</span>
          </template>
          <el-descriptions :column="2" border>
            <el-descriptions-item label="调度器运行">
              <el-tag :type="status.scheduler_running ? 'success' : 'info'">
                {{ status.scheduler_running ? "运行中" : "未启动" }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="Binance 配置">
              <el-tag :type="status.binance_configured ? 'success' : 'warning'">
                {{ status.binance_configured ? "已配置" : "未配置" }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="LLM 配置">
              <el-tag :type="status.llm_configured ? 'success' : 'warning'">
                {{ status.llm_configured ? "已配置" : "未配置 (使用 fallback)" }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="自动交易">
              <el-switch
                v-model="autoTrading"
                active-text="开启"
                inactive-text="关闭"
                @change="onToggleAutoTrading"
              />
            </el-descriptions-item>
          </el-descriptions>
        </el-card>
      </el-col>

      <!-- 右侧：Agent 状态、事件时间线、实时事件流 -->
      <el-col :span="8">
        <!-- Agent 状态 -->
        <el-card>
          <template #header>
            <span>Agent 状态</span>
          </template>
          <el-descriptions :column="1" border>
            <el-descriptions-item label="状态">
              <el-tag :type="getStateType(agentState.state)">
                {{ agentState.state }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="循环计数">
              观察: {{ agentState.observation_count }}，
              规划: {{ agentState.plan_count }}，
              执行: {{ agentState.execution_count }}
            </el-descriptions-item>
          </el-descriptions>
        </el-card>

        <!-- 执行历史时间线 -->
        <el-card class="mt-16">
          <template #header>
            <div class="card-header">
              <span>执行历史</span>
              <el-button type="primary" link @click="refreshHistory" :loading="historyLoading" size="small">
                刷新
              </el-button>
            </div>
          </template>
          <el-timeline>
            <el-timeline-item
              v-for="(item, idx) in executionHistory"
              :key="idx"
              :timestamp="item.timestamp"
              :type="item.success ? 'success' : 'danger'"
              placement="top"
            >
              <el-card shadow="hover">
                <div class="timeline-content">
                  <div class="timeline-header">
                    <el-tag :type="item.success ? 'success' : 'danger'" size="small">
                      {{ item.success ? "成功" : "失败" }}
                    </el-tag>
                    <el-tag size="small">{{ item.symbol }}</el-tag>
                  </div>
                  <div class="timeline-body">
                    <div>信心度: <strong>{{ (item.confidence * 100).toFixed(0) }}%</strong></div>
                    <div v-if="item.error" class="error-text">{{ item.error }}</div>
                  </div>
                </div>
              </el-card>
            </el-timeline-item>
            <el-empty v-if="executionHistory.length === 0" description="暂无执行历史" :image-size="80" />
          </el-timeline>
        </el-card>

        <!-- 实时事件流 -->
        <el-card class="mt-16">
          <template #header>
            <div class="card-header">
              <span>实时事件流</span>
              <el-button
                type="primary"
                link
                @click="toggleEventStream"
                :loading="wsConnecting"
                size="small"
              >
                {{ wsConnected ? "断开" : "连接" }}
              </el-button>
            </div>
          </template>
          <div class="event-stream">
            <div
              v-for="(event, idx) in recentEvents"
              :key="idx"
              class="event-item"
              :class="`event-${event.type}`"
            >
              <div class="event-header">
                <el-tag :type="getEventTypeColor(event.type)" size="small">
                  {{ event.type }}
                </el-tag>
                <span class="event-time">{{ event.timestamp }}</span>
              </div>
              <div class="event-body">{{ event.message }}</div>
            </div>
            <el-empty v-if="recentEvents.length === 0" description="暂无事件" :image-size="60" />
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { onMounted, onUnmounted, ref, reactive, nextTick } from "vue";
import { ElMessage } from "element-plus";
import * as echarts from "echarts";
import { getStatus, getAgentState, setAutoTrading, getKlines, getIndicators, getExecutionHistory } from "@/api/agent";
import type { AgentState, KlineData, IndicatorData, ExecutionHistoryItem } from "@/types/agent";

const loading = ref(false);
const chartLoading = ref(false);
const historyLoading = ref(false);
const wsConnecting = ref(false);
const wsConnected = ref(false);

const status = reactive({
  scheduler_running: false,
  binance_configured: false,
  llm_configured: false,
  symbols: [] as string[]
});

const agentState = reactive<AgentState>({
  state: "idle",
  current_strategy: null,
  auto_trading: false,
  symbols: [],
  observation_count: 0,
  plan_count: 0,
  execution_count: 0
});

const autoTrading = ref(false);
const selectedSymbol = ref("BTCUSDT");
const selectedInterval = ref("5m");
const selectedIndicators = ref<string[]>([]);
const isDarkMode = ref(false);
const klineChartRef = ref<HTMLDivElement>();
const indicatorChartRef = ref<HTMLDivElement>();
let klineChart: echarts.ECharts | null = null;
let indicatorChart: echarts.ECharts | null = null;

const lastCycleTime = ref("");
const lastConfidence = ref(0);
const executionHistory = ref<ExecutionHistoryItem[]>([]);
const recentEvents = ref<any[]>([]);
let ws: WebSocket | null = null;

const refreshAll = async () => {
  try {
    loading.value = true;
    const [s, a] = await Promise.all([getStatus(), getAgentState()]);
    Object.assign(status, s);
    Object.assign(agentState, a);
    autoTrading.value = agentState.auto_trading;
    if (status.symbols.length > 0 && !selectedSymbol.value) {
      selectedSymbol.value = status.symbols[0];
    }
  } catch (e: any) {
    ElMessage.error(`获取状态失败: ${e?.message || e}`);
  } finally {
    loading.value = false;
  }
};

const onToggleAutoTrading = async (val: boolean) => {
  try {
    await setAutoTrading(val);
    agentState.auto_trading = val;
    ElMessage.success(`自动交易 ${val ? "已开启" : "已关闭"}`);
  } catch (e: any) {
    autoTrading.value = !val;
    ElMessage.error(`设置失败: ${e?.message || e}`);
  }
};

const onSymbolChange = () => {
  refreshChart();
};

const onIntervalChange = () => {
  refreshChart();
};

const refreshChart = async () => {
  if (!selectedSymbol.value) return;
  try {
    chartLoading.value = true;
    const [klines, indicators] = await Promise.all([
      getKlines(selectedSymbol.value, selectedInterval.value),
      getIndicators(selectedSymbol.value, selectedInterval.value)
    ]);
    updateKlineChart(klines);
    updateIndicatorChart(indicators);
  } catch (e: any) {
    ElMessage.error(`加载图表失败: ${e?.message || e}`);
  } finally {
    chartLoading.value = false;
  }
};

// 性能优化：数据采样（当数据点超过 500 时）
const sampleData = <T,>(data: T[], maxPoints: number = 500): T[] => {
  if (data.length <= maxPoints) return data;
  const step = Math.ceil(data.length / maxPoints);
  return data.filter((_, idx) => idx % step === 0);
};

const updateKlineChart = (data: IndicatorData) => {
  if (!klineChartRef.value) return;
  if (!klineChart) {
    klineChart = echarts.init(klineChartRef.value, isDarkMode.value ? "dark" : undefined);
  }

  // 性能优化：采样数据
  const sampledKlines = sampleData(data.klines, 500);
  const dates = sampledKlines.map((k: any) => new Date(k.open_time).toLocaleString());
  const prices = sampledKlines.map((k: any) => [k.open, k.close, k.low, k.high]);
  const volumes = sampledKlines.map((k: any) => k.volume);

  const legendData = ["K线", "成交量"];
  const series: any[] = [];

  // K 线
  series.push({
    name: "K线",
    type: "candlestick",
    data: prices,
    itemStyle: {
      color: "#26a69a",
      color0: "#ef5350",
      borderColor: "#26a69a",
      borderColor0: "#ef5350"
    }
  });

  // 成交量
  series.push({
    name: "成交量",
    type: "bar",
    xAxisIndex: 1,
    yAxisIndex: 1,
    data: volumes,
    itemStyle: {
      color: (params: any) => {
        const idx = params.dataIndex;
        return prices[idx][1] >= prices[idx][0] ? "#26a69a" : "#ef5350";
      }
    }
  });

  // 布林带（如果选中）
  if (selectedIndicators.value.includes("BOLL") && data.indicators?.boll) {
    const boll = data.indicators.boll;
    // 确保布林带数据长度与 K 线数据一致
    const bollUpper = Array.isArray(boll.upper) ? boll.upper : [];
    const bollMiddle = Array.isArray(boll.middle) ? boll.middle : [];
    const bollLower = Array.isArray(boll.lower) ? boll.lower : [];
    
    // 如果长度不匹配，补齐或截断
    const targetLength = prices.length;
    const padArray = (arr: any[], len: number) => {
      if (arr.length < len) {
        return [...Array(len - arr.length).fill(null), ...arr];
      } else if (arr.length > len) {
        return arr.slice(arr.length - len);
      }
      return arr;
    };
    
    const upperAligned = padArray(bollUpper, targetLength);
    const middleAligned = padArray(bollMiddle, targetLength);
    const lowerAligned = padArray(bollLower, targetLength);
    
    legendData.push("上轨", "中轨", "下轨");
    series.push(
      {
        name: "上轨",
        type: "line",
        data: upperAligned,
        smooth: true,
        lineStyle: { color: "#ff9800", type: "dashed", width: 2 },
        itemStyle: { opacity: 0.8 },
        symbol: "none"
      },
      {
        name: "中轨",
        type: "line",
        data: middleAligned,
        smooth: true,
        lineStyle: { color: "#2196f3", width: 2 },
        itemStyle: { opacity: 0.8 },
        symbol: "none"
      },
      {
        name: "下轨",
        type: "line",
        data: lowerAligned,
        smooth: true,
        lineStyle: { color: "#ff9800", type: "dashed", width: 2 },
        itemStyle: { opacity: 0.8 },
        symbol: "none"
      }
    );
  }

  klineChart.setOption({
    backgroundColor: isDarkMode.value ? "#1e1e1e" : "#fff",
    title: {
      text: `${selectedSymbol.value} K 线图 (${selectedInterval.value})`,
      left: "center",
      textStyle: { color: isDarkMode.value ? "#fff" : "#333" }
    },
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "cross" },
      backgroundColor: isDarkMode.value ? "rgba(50,50,50,0.9)" : "rgba(255,255,255,0.9)"
    },
    legend: {
      data: legendData,
      top: 30,
      textStyle: { color: isDarkMode.value ? "#fff" : "#333" }
    },
    grid: [
      { left: "10%", right: "8%", top: "15%", height: "60%" },
      { left: "10%", right: "8%", top: "80%", height: "15%" }
    ],
    xAxis: [
      {
        type: "category",
        data: dates,
        scale: true,
        boundaryGap: false,
        axisLine: { onZero: false },
        splitLine: { show: false },
        min: "dataMin",
        max: "dataMax"
      },
      {
        type: "category",
        gridIndex: 1,
        data: dates,
        scale: true,
        boundaryGap: false,
        axisLine: { onZero: false },
        axisTick: { show: false },
        splitLine: { show: false },
        min: "dataMin",
        max: "dataMax"
      }
    ],
    yAxis: [
      {
        scale: true,
        splitArea: { show: true }
      },
      {
        scale: true,
        gridIndex: 1,
        splitNumber: 2,
        axisLabel: { show: false },
        axisLine: { show: false },
        axisTick: { show: false },
        splitLine: { show: false }
      }
    ],
    dataZoom: [
      {
        type: "inside",
        xAxisIndex: [0, 1],
        start: 80,
        end: 100
      },
      {
        show: true,
        xAxisIndex: [0, 1],
        type: "slider",
        top: "95%",
        start: 80,
        end: 100
      }
    ],
    series: series
  });
};

const updateIndicatorChart = (data: IndicatorData) => {
  if (!indicatorChartRef.value) return;
  if (!indicatorChart) {
    indicatorChart = echarts.init(indicatorChartRef.value, isDarkMode.value ? "dark" : undefined);
  }

  // 性能优化：采样数据
  const sampledKlines = sampleData(data.klines, 500);
  const dates = sampledKlines.map((k: any) => new Date(k.open_time).toLocaleString());
  
  // 指标数据也需要采样
  const rsi = sampleData(data.indicators.rsi || [], 500);
  const macd = sampleData(data.indicators.macd || [], 500);
  const kdj = data.indicators.kdj || { k: [], d: [], j: [] };
  if (kdj.k.length > 0) {
    kdj.k = sampleData(kdj.k, 500);
    kdj.d = sampleData(kdj.d, 500);
    kdj.j = sampleData(kdj.j, 500);
  }

  const legendData = ["RSI", "MACD"];
  const series: any[] = [];

  // RSI
  series.push({
    name: "RSI",
    type: "line",
    data: rsi,
    smooth: true,
    itemStyle: { color: "#ff9800" },
    markLine: {
      data: [
        { yAxis: 70, name: "超买", lineStyle: { color: "#f56c6c", type: "dashed" } },
        { yAxis: 30, name: "超卖", lineStyle: { color: "#67c23a", type: "dashed" } }
      ]
    }
  });

  // MACD
  series.push({
    name: "MACD",
    type: "line",
    yAxisIndex: 1,
    data: macd,
    smooth: true,
    itemStyle: { color: "#2196f3" }
  });

  // KDJ（如果选中）
  if (selectedIndicators.value.includes("KDJ") && kdj.k.length > 0) {
    legendData.push("K", "D", "J");
    series.push(
      {
        name: "K",
        type: "line",
        data: kdj.k,
        smooth: true,
        itemStyle: { color: "#9c27b0" }
      },
      {
        name: "D",
        type: "line",
        data: kdj.d,
        smooth: true,
        itemStyle: { color: "#3f51b5" }
      },
      {
        name: "J",
        type: "line",
        data: kdj.j,
        smooth: true,
        itemStyle: { color: "#f44336" }
      }
    );
  }

  indicatorChart.setOption({
    backgroundColor: isDarkMode.value ? "#1e1e1e" : "#fff",
    title: {
      text: "技术指标",
      left: "center",
      textStyle: { color: isDarkMode.value ? "#fff" : "#333" }
    },
    tooltip: {
      trigger: "axis",
      backgroundColor: isDarkMode.value ? "rgba(50,50,50,0.9)" : "rgba(255,255,255,0.9)"
    },
    legend: {
      data: legendData,
      top: 30,
      textStyle: { color: isDarkMode.value ? "#fff" : "#333" }
    },
    grid: {
      left: "10%",
      right: "8%",
      top: "15%",
      bottom: "10%"
    },
    xAxis: {
      type: "category",
      data: dates,
      boundaryGap: false,
      axisLabel: { color: isDarkMode.value ? "#fff" : "#333" },
      axisLine: { lineStyle: { color: isDarkMode.value ? "#666" : "#ccc" } }
    },
    yAxis: [
      {
        type: "value",
        name: "RSI",
        min: 0,
        max: 100,
        position: "left",
        axisLabel: { color: isDarkMode.value ? "#fff" : "#333" },
        axisLine: { lineStyle: { color: isDarkMode.value ? "#666" : "#ccc" } },
        splitLine: { lineStyle: { color: isDarkMode.value ? "#333" : "#eee" } }
      },
      {
        type: "value",
        name: "MACD",
        position: "right",
        axisLabel: { color: isDarkMode.value ? "#fff" : "#333" },
        axisLine: { lineStyle: { color: isDarkMode.value ? "#666" : "#ccc" } },
        splitLine: { show: false }
      }
    ],
    series: series
  });
};

const toggleDarkMode = () => {
  isDarkMode.value = !isDarkMode.value;
  localStorage.setItem("darkMode", String(isDarkMode.value));
  document.documentElement.classList.toggle("dark", isDarkMode.value);
  // 重新初始化图表以应用主题
  if (klineChart) {
    klineChart.dispose();
    klineChart = null;
  }
  if (indicatorChart) {
    indicatorChart.dispose();
    indicatorChart = null;
  }
  refreshChart();
};

const refreshHistory = async () => {
  try {
    historyLoading.value = true;
    const history = await getExecutionHistory();
    executionHistory.value = history.slice(0, 10); // 只显示最近10条
  } catch (e: any) {
    ElMessage.error(`加载历史失败: ${e?.message || e}`);
  } finally {
    historyLoading.value = false;
  }
};

const toggleEventStream = () => {
  if (wsConnected.value) {
    disconnectWebSocket();
  } else {
    connectWebSocket();
  }
};

const connectWebSocket = () => {
  if (ws) return;
  wsConnecting.value = true;
  const wsUrl = `ws://${window.location.hostname}:8000/api/ws/events`;
  ws = new WebSocket(wsUrl);

  ws.onopen = () => {
    wsConnected.value = true;
    wsConnecting.value = false;
    ElMessage.success("WebSocket 连接成功");
  };

  ws.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data);
      if (data.type === "event") {
        recentEvents.value.unshift({
          type: data.event_type,
          timestamp: new Date(data.timestamp).toLocaleTimeString(),
          message: JSON.stringify(data.data).substring(0, 100)
        });
        if (recentEvents.value.length > 20) {
          recentEvents.value.pop();
        }
      }
    } catch (e) {
      console.error("解析 WebSocket 消息失败", e);
    }
  };

  ws.onerror = () => {
    wsConnecting.value = false;
    ElMessage.error("WebSocket 连接失败");
  };

  ws.onclose = () => {
    wsConnected.value = false;
    wsConnecting.value = false;
    ws = null;
  };
};

const disconnectWebSocket = () => {
  if (ws) {
    ws.close();
    ws = null;
  }
};

const getStateType = (state: string) => {
  const map: Record<string, string> = {
    idle: "info",
    observing: "primary",
    planning: "warning",
    executing: "success",
    error: "danger"
  };
  return map[state] || "info";
};

const getConfidenceColor = (confidence: number) => {
  if (confidence >= 0.7) return "#67c23a";
  if (confidence >= 0.4) return "#e6a23c";
  return "#f56c6c";
};

const getEventTypeColor = (type: string) => {
  if (type.includes("ERROR") || type.includes("FAILED")) return "danger";
  if (type.includes("COMPLETED") || type.includes("SUCCESS")) return "success";
  if (type.includes("STARTED") || type.includes("SIGNAL")) return "warning";
  return "info";
};

onMounted(async () => {
  // 从 localStorage 读取主题设置
  const saved = localStorage.getItem("darkMode");
  if (saved !== null) {
    isDarkMode.value = saved === "true";
  }
  document.documentElement.classList.toggle("dark", isDarkMode.value);
  
  await refreshAll();
  await nextTick();
  if (selectedSymbol.value) {
    await refreshChart();
  }
  await refreshHistory();
});

onUnmounted(() => {
  disconnectWebSocket();
  if (klineChart) {
    klineChart.dispose();
  }
  if (indicatorChart) {
    indicatorChart.dispose();
  }
});
</script>

<style scoped>
.dashboard {
  padding: 16px;
}

.agent-status-bar {
  position: fixed;
  top: 60px;
  right: 20px;
  z-index: 1000;
  width: 400px;
}

.status-card {
  background: rgba(255, 255, 255, 0.95);
  backdrop-filter: blur(10px);
}

.status-content {
  display: flex;
  gap: 16px;
  align-items: center;
}

.status-item {
  display: flex;
  align-items: center;
  gap: 8px;
}

.label {
  font-size: 12px;
  color: #666;
}

.confidence-text {
  font-size: 12px;
  font-weight: bold;
  min-width: 35px;
}

.text-muted {
  color: #999;
  font-size: 12px;
}

.main-content {
  margin-top: 60px;
}

.mt-16 {
  margin-top: 16px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.chart-controls {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.chart-actions {
  display: flex;
  gap: 8px;
}

.chart-card {
  margin-bottom: 16px;
}

.timeline-content {
  padding: 8px 0;
}

.timeline-header {
  display: flex;
  gap: 8px;
  margin-bottom: 8px;
}

.timeline-body {
  font-size: 12px;
  color: #666;
}

.error-text {
  color: #f56c6c;
  font-size: 11px;
  margin-top: 4px;
}

.event-stream {
  max-height: 300px;
  overflow-y: auto;
}

.event-item {
  padding: 8px;
  margin-bottom: 8px;
  border-left: 3px solid #ddd;
  background: #f5f5f5;
  border-radius: 4px;
}

.event-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 4px;
}

.event-time {
  font-size: 11px;
  color: #999;
}

.event-body {
  font-size: 12px;
  color: #666;
  word-break: break-all;
}

.event-ERROR,
.event-WARNING {
  border-left-color: #f56c6c;
  background: #fef0f0;
}

.event-SUCCESS,
.event-COMPLETED {
  border-left-color: #67c23a;
  background: #f0f9ff;
}

.event-SIGNAL,
.event-STARTED {
  border-left-color: #e6a23c;
  background: #fdf6ec;
}
</style>
