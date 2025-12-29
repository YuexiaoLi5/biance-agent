<template>
  <div class="page">
    <el-card>
      <template #header>
        <div class="card-header">
          <span>手动运行感知-规划-执行循环</span>
        </div>
      </template>

      <el-form :inline="true" :model="form">
        <el-form-item label="交易对">
          <el-input v-model="form.symbol" placeholder="如 BTCUSDT" style="width: 200px" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="running" @click="onRun">
            运行循环
          </el-button>
        </el-form-item>
      </el-form>

      <el-divider />

      <el-alert
        v-if="result"
        :title="result.success ? '执行成功' : '执行失败/被跳过'"
        :type="result.success ? 'success' : 'warning'"
        show-icon
        class="mb-16"
      />

      <el-collapse v-if="result">
        <el-collapse-item title="观察 (Observation)" name="obs">
          <pre class="pre-block">{{ formatJson(result.observation) }}</pre>
        </el-collapse-item>
        <el-collapse-item title="规划 (Plan)" name="plan">
          <pre class="pre-block">{{ formatJson(result.plan) }}</pre>
        </el-collapse-item>
        <el-collapse-item title="执行结果 (Execution)" name="exec">
          <pre class="pre-block">
{{ formatJson(result.execution_result) }}
          </pre>
        </el-collapse-item>
      </el-collapse>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from "vue";
import { ElMessage } from "element-plus";
import { runCycle } from "@/api/agent";
import type { AgentCycleResult } from "@/types/agent";

const form = reactive({
  symbol: "BTCUSDT"
});

const running = ref(false);
const result = ref<AgentCycleResult | null>(null);

const onRun = async () => {
  try {
    running.value = true;
    result.value = await runCycle(form.symbol || undefined);
    if (result.value.success) {
      ElMessage.success("循环执行成功");
    } else {
      ElMessage.warning(result.value.error || "循环执行完成，但未成功");
    }
  } catch (e: any) {
    ElMessage.error(`执行失败: ${e?.message || e}`);
  } finally {
    running.value = false;
  }
};

const formatJson = (obj: any) => {
  if (!obj) return "null";
  try {
    return JSON.stringify(obj, null, 2);
  } catch {
    return String(obj);
  }
};
</script>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.pre-block {
  white-space: pre-wrap;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono",
    "Courier New", monospace;
  font-size: 12px;
}

.mb-16 {
  margin-bottom: 16px;
}
</style>


