<template>
  <el-container :class="{ 'dark-mode': isDarkMode }" style="height: 100vh">
    <el-header height="56px">
      <div class="app-header">
        <span class="title">Biance Trading Agent Console</span>
        <span class="subtitle">ReAct · 感知-规划-执行 · 多策略 Agent</span>
      </div>
    </el-header>
    <el-container>
      <el-aside width="200px">
        <el-menu
          :default-active="activeMenu"
          @select="onSelect"
          class="el-menu-vertical-demo"
        >
          <el-menu-item index="dashboard">Dashboard</el-menu-item>
          <el-menu-item index="market-analysis">市场分析</el-menu-item>
          <el-menu-item index="strategies">策略管理</el-menu-item>
          <el-menu-item index="manual-run">手动执行</el-menu-item>
        </el-menu>
      </el-aside>
      <el-main>
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { computed, ref, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";

const route = useRoute();
const router = useRouter();
const isDarkMode = ref(false);

onMounted(() => {
  // 从 localStorage 读取主题设置
  const saved = localStorage.getItem("darkMode");
  if (saved !== null) {
    isDarkMode.value = saved === "true";
  } else {
    // 默认跟随系统
    isDarkMode.value = window.matchMedia("(prefers-color-scheme: dark)").matches;
  }
  document.documentElement.classList.toggle("dark", isDarkMode.value);
});

const activeMenu = computed(() => {
  if (route.name === "dashboard") return "dashboard";
  if (route.name === "market-analysis") return "market-analysis";
  if (route.name === "strategies") return "strategies";
  if (route.name === "manual-run") return "manual-run";
  return "dashboard";
});

const onSelect = (index: string) => {
  if (index === "dashboard") router.push({ name: "dashboard" });
  if (index === "market-analysis") router.push({ name: "market-analysis" });
  if (index === "strategies") router.push({ name: "strategies" });
  if (index === "manual-run") router.push({ name: "manual-run" });
};
</script>

<style scoped>
.app-header {
  display: flex;
  align-items: center;
  height: 100%;
}

.title {
  font-weight: 600;
  font-size: 18px;
  margin-right: 12px;
}

.subtitle {
  font-size: 13px;
  color: #999;
}

.dark-mode {
  background-color: #1e1e1e;
  color: #fff;
}

.dark-mode .el-header {
  background-color: #2d2d2d;
  border-bottom: 1px solid #444;
}

.dark-mode .el-aside {
  background-color: #2d2d2d;
  border-right: 1px solid #444;
}

.dark-mode .el-main {
  background-color: #1e1e1e;
}
</style>


