import axios from "axios";

const baseURL =
  import.meta.env.VITE_API_BASE || "http://localhost:8000/api";

export const apiClient = axios.create({
  baseURL,
  timeout: 10000
});


