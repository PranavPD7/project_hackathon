import axios from "axios";

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "http://localhost:8000",
  timeout: 300000
});

export function formatDate(value) {
  if (!value || value === "None") {
    return "-";
  }
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return value;
  }
  return parsed.toLocaleString();
}

export function safeError(error, fallback = "Request failed") {
  return error?.response?.data?.detail || error?.message || fallback;
}
