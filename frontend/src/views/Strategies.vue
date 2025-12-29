<template>
  <div class="page">
    <el-card>
      <template #header>
        <div class="card-header">
          <span>策略管理</span>
          <el-button type="primary" link @click="loadStrategies" :loading="loading">
            刷新
          </el-button>
        </div>
      </template>

      <el-row :gutter="16">
        <el-col
          v-for="s in strategies"
          :key="s.name"
          :xs="24"
          :sm="12"
          :md="8"
          :lg="6"
        >
          <el-card class="strategy-card" :class="{ active: s.active }">
            <div class="strategy-header">
              <div>
                <div class="strategy-name">
                  {{ s.name }}
                  <el-tag
                    size="small"
                    :type="s.active ? 'success' : 'info'"
                    class="ml-4"
                  >
                    {{ s.active ? "已激活" : "未激活" }}
                  </el-tag>
                </div>
                <div class="strategy-desc">
                  {{ s.description }}
                </div>
              </div>
              <div class="strategy-actions">
                <el-button
                  size="small"
                  type="primary"
                  :disabled="s.active"
                  @click="onActivate(s.name)"
                >
                  激活
                </el-button>
                <el-button
                  size="small"
                  type="warning"
                  :disabled="!s.active"
                  @click="onDeactivate"
                >
                  停用
                </el-button>
              </div>
            </div>
            <div class="strategy-footer">
              <div class="metric">
                <span class="label">胜率 (占位)</span>
                <el-progress :percentage="60" :stroke-width="6" />
              </div>
            </div>
          </el-card>
        </el-col>
      </el-row>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from "vue";
import { ElMessage } from "element-plus";
import {
  listStrategies,
  activateStrategy,
  deactivateStrategy
} from "@/api/agent";
import type { AgentStrategy } from "@/types/agent";

const strategies = ref<AgentStrategy[]>([]);
const loading = ref(false);

const loadStrategies = async () => {
  try {
    loading.value = true;
    const { strategies: list } = await listStrategies();
    strategies.value = list;
  } catch (e: any) {
    ElMessage.error(`获取策略失败: ${e?.message || e}`);
  } finally {
    loading.value = false;
  }
};

const onActivate = async (name: string) => {
  try {
    await activateStrategy(name);
    ElMessage.success(`策略 ${name} 已激活`);
    await loadStrategies();
  } catch (e: any) {
    ElMessage.error(`激活失败: ${e?.message || e}`);
  }
};

const onDeactivate = async () => {
  try {
    await deactivateStrategy();
    ElMessage.success("策略已停用");
    await loadStrategies();
  } catch (e: any) {
    ElMessage.error(`停用失败: ${e?.message || e}`);
  }
};

onMounted(() => {
  loadStrategies();
});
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

.strategy-card {
  margin-bottom: 16px;
  transition: box-shadow 0.2s, transform 0.2s;
}

.strategy-card:hover {
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
  transform: translateY(-2px);
}

.strategy-card.active {
  border-color: var(--el-color-success);
}

.strategy-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 8px;
}

.strategy-name {
  font-weight: 600;
  margin-bottom: 4px;
  display: flex;
  align-items: center;
}

.strategy-desc {
  font-size: 12px;
  color: #888;
}

.strategy-actions {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.strategy-footer {
  margin-top: 8px;
}

.metric .label {
  font-size: 12px;
  color: #999;
  margin-bottom: 4px;
  display: inline-block;
}

.ml-4 {
  margin-left: 4px;
}
</style>


