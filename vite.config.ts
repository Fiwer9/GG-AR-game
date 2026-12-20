import react from "@vitejs/plugin-react"
import { defineConfig, loadEnv, type ProxyOptions } from "vite"

export default defineConfig(({ mode, command }) => {
  const target =
    command === "serve" && !mode.startsWith("test")
      ? loadEnv(mode, process.cwd(), "BACKEND_").BACKEND_ORIGIN?.trim()
      : ""
  const proxy: Record<string, ProxyOptions> | undefined = target
    ? {
        "^/api/v1(?:/|$)": {
          target,
          changeOrigin: true,
          secure: true,
          configure(server) {
            server.on("proxyReq", (request) => {
              request.removeHeader("cookie")
              if (new URL(target).hostname.endsWith(".2na.am")) {
                request.setHeader("tuna-skip-browser-warning", "1")
              }
            })
          },
        },
      }
    : undefined
  return {
    // Load the ESM reader directly so lazy scans do not depend on Vite’s prebundle cache.
    optimizeDeps: { exclude: ["zxing-wasm"] },
    server: { proxy },
    preview: { proxy },
    plugins: [react()],
  }
})
