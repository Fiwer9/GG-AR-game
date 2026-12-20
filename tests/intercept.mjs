import { handler, reset, state } from "./api-fixture.ts"
export const testConfig = {
  configFile: false,
  envDir: false,
  mode: "test",
  define: {
    "import.meta.env.VITE_FEATURES": JSON.stringify(
      "goal,photo,statistics,merch,ranking,inventory,analytics",
    ),
    "import.meta.env.VITE_API_BASE_URL": JSON.stringify("/api/v1"),
  },
}
export async function isolate(p, role, shared = false) {
  if (!shared) reset()
  await p.route("**/api/v1/**", async (route) => {
    const req = route.request(),
      url = new URL(req.url()),
      path = url.pathname.slice(7)
    const body = req.postDataJSON() ?? {}
    if (path === "/auth/login") body.role = role
    state().role = role
    const response = handler(
      path,
      req.method(),
      body,
      req.headers()["idempotency-key"] || "",
      url.searchParams,
    )
    await route.fulfill({
      status: response.status,
      headers: Object.fromEntries(response.headers),
      body: await response.text(),
    })
  })
  await p.route("**/shop/reward-*.svg", (r) =>
    r.fulfill({ path: "tests/" + new URL(r.request().url()).pathname.split("/").pop() }),
  )
}
export async function login(p) {
  await p.fill("[name=email]", "employee@example.org")
  await p.fill("[name=password]", "test-only")
  await p.click(".auth-submit")
}
export { state }
