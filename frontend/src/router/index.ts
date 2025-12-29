import { createRouter, createWebHistory, RouteRecordRaw } from "vue-router";
import Dashboard from "@/views/Dashboard.vue";
import Strategies from "@/views/Strategies.vue";
import ManualRun from "@/views/ManualRun.vue";
import MarketAnalysis from "@/views/MarketAnalysis.vue";

const routes: RouteRecordRaw[] = [
  {
    path: "/",
    name: "dashboard",
    component: Dashboard
  },
  {
    path: "/strategies",
    name: "strategies",
    component: Strategies
  },
  {
    path: "/manual-run",
    name: "manual-run",
    component: ManualRun
  },
  {
    path: "/market-analysis",
    name: "market-analysis",
    component: MarketAnalysis
  }
];

const router = createRouter({
  history: createWebHistory(),
  routes
});

export default router;


