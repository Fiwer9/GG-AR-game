import { isolate, testConfig, state } from "./intercept.mjs"
import { chromium } from "playwright-core"
import { createServer } from "vite"
import { createRequire } from "node:module"
import assert from "node:assert/strict"
const require = createRequire(import.meta.url)
const server = await createServer({
  ...testConfig,
  server: { hmr: false, host: "localhost", port: 5191, strictPort: false },
  cacheDir: "node_modules/.vite-employee",
})
let browser, p
try {
  await server.listen()
  browser = await chromium.launch({
    channel: "chrome",
    args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"],
  })
  p = await browser.newPage({ viewport: { width: 375, height: 812 }, reducedMotion: "reduce" })
  p.setDefaultTimeout(9000)
  const errors = []
  p.on("pageerror", (e) => errors.push(e.message))
  await p.route("https://**", (r) => r.abort())
  const go = (x) => p.goto(new URL(x, server.resolvedUrls.local[0]).href),
    c = (x) => p.click(x),
    t = (x) => p.getByText(x, { exact: true }).first().click(),
    see = (x) => p.getByText(x, { exact: false }).first().waitFor()
  await isolate(p, "employee")
  await go("/")
  await t("Регистрация")
  const fields = {first_name:"Иван",last_name:"Иванов",email:"employee@example.org",password:"test-only"}
  for (const [k,v] of Object.entries(fields)) await p.fill("[name="+k+"]",v)
  await p.route("**/auth/register",r=>r.fulfill({status:403,json:{error:{message:"Регистрация отключена"}}}),{times:1})
  await c(".auth-submit")
  await see("Регистрация отключена")
  const registration = p.waitForRequest("**/auth/register")
  await c(".auth-submit")
  assert.deepEqual((await registration).postDataJSON(),fields)
  await c("fieldset:first-of-type .choice:last-child")
  await c(".face:last-child")
  await c(".outfit:last-child")
  await c(".avatar-next")
  await p.waitForURL("**/profile")
  await see("Аватар выбран")
  assert.deepEqual((await state()).avatar, { character: "female", face: 2, outfit: 2 })
  await p.click('a.btn[href="/leaderboard"]')
  await see("А. Смирнова")
  await see("50%")
  assert.equal(await p.locator(".podium-card").count(), 3)
  assert.equal(await p.locator(".board-list li").count(), 1)
  for (const period of ["month", "three_years"]) {
    const response = p.waitForResponse("**/leaderboard?period=" + period)
    await p.click(".period-switch [value=" + period + "]")
    assert.equal((await response).status(), 200)
    await see("30%")
  }
  await go("/my-avatar")
  await see("Мой аватар")
  assert.equal(await p.locator(".wardrobe-item").count(), 4)
  assert.equal(await p.locator(".wardrobe-item[aria-pressed=true]").count(), 2)
  await c(".outfit:first-child")
  await c(".face:first-child")
  await c(".round-close")
  await p.waitForURL("**/profile")
  assert.equal((await state()).avatar.face, 1)
  assert.equal((await state()).avatar.outfit, 1)
  await go("/shop")
  await p.waitForSelector(".product-card")
  assert.equal(await p.getByLabel("Сортировка").inputValue(), "price")
  await p.getByLabel("Категория").selectOption("profile_badge")
  assert.equal(await p.locator(".product-card").count(), 1)
  await see("Премьера")
  await p.getByLabel("Категория").selectOption("")
  await c(".goal-toggle")
  await p.waitForSelector('.goal-toggle[aria-pressed="true"]')
  await p.route("**/game-points", r => r.fulfill({ json: [
    {id: 1, name: "Кофе-поинт - холл", status: "assigned", available: true, assignment_id: 8},
    {id: 4, name: "Библиотека", status: "unavailable", available: false, assignment_id: null},
    {id: 3, name: "Переговорная", status: "completed", available: false, assignment_id: 7},
  ] }))
  await go("/")
  await see("Альфа-лис")
  await p.locator(".tabbar a[href='/leaderboard']").waitFor()
  assert.equal(await p.locator(".point a[href='/scan/4']").count(), 1)
  assert.equal(await p.locator(".point a[href='/ar/7']").count(), 1)
  await see("Кофе-поинт — холл")
  assert.equal(await p.locator(".point a[href='/scan/1']").count(),1)
  await p.unroute("**/game-points")
  assert.equal(await p.locator('nav a[href="/activity"]').count(), 0)
  await c('.home-page .card-head a[href="/activity"]')
  await p.waitForURL("**/activity")
  await see("Моя активность")
  await see("Коины")
  await go("/achievements")
  await see("Термокружка")
  const target = p.locator(".merch-grid .goal-toggle").first()
  await target.click()
  await p.waitForSelector('.merch-grid .goal-toggle[aria-pressed="true"]')
  await target.click()
  await p.waitForSelector('.merch-grid .goal-toggle[aria-pressed="false"]')
  assert.equal(await p.locator(".product-card .btn").first().isDisabled(), true)
  async function qr(code) {
    const svg = require("react-dom/server").renderToStaticMarkup(
      require("react").createElement(require("qrcode.react").QRCodeSVG, {
        value: code,
        size: 320,
        marginSize: 4,
      }),
    )
    await p.evaluate(
      (src) => {
        sessionStorage.setItem("video", src)
      },
      "data:image/svg+xml;base64," +
        Buffer.from(
          svg.includes("xmlns=") ? svg : svg.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"'),
        ).toString("base64"),
    )
  }
  await p.addInitScript(() => {
    navigator.mediaDevices.getUserMedia = async () => {
      const src = sessionStorage.getItem("video")
      const el = document.createElement("canvas")
      el.width = el.height = 480
      const ctx = el.getContext("2d"),
        img = new Image()
      img.src = src
      await img.decode().catch((e) => {
        console.error(e.message)
        throw e
      })
      setInterval(() => {
        const current = sessionStorage.getItem("video")
        if (current && current !== img.src) img.src = current
        if (img.complete && img.naturalWidth) ctx.drawImage(img, 80, 80)
      }, 100)
      return el.captureStream(10)
    }
  })
  const writer = require("zxing-wasm/writer")
  writer.prepareZXingModule({
    overrides: {
      wasmBinary: require("node:fs").readFileSync(require.resolve("zxing-wasm/writer/zxing_writer.wasm")),
    },
  })
  const microCode = "GGAR-POINT-MSK-001"
  const micro = await writer.writeBarcode(microCode, { format: "MicroQRCode", scale: 12 })
  assert.ok(micro.image, micro.error)
  await p.evaluate(
    (src) => sessionStorage.setItem("video", src),
    "data:image/png;base64," + Buffer.from(await micro.image.arrayBuffer()).toString("base64"),
  )
  await p.route("**/game-points/scan", (r) => r.fulfill({ status: 503, body: "offline" }), { times: 1 })
  const request = p.waitForRequest("**/game-points/scan")
  await go("/scan")
  assert.equal((await request).postDataJSON().qr_code, microCode)
  await see("Сервер API не найден, обратитесь к техническому администратору")
  await qr("point-2")
  await go("/scan/2")
  await t("Начать с камерой")
  const firstAnswer = p.waitForRequest("**/answers")
  await c(".scene-options .response")
  await t("Ответить")
  assert.ok((await firstAnswer).headers()["idempotency-key"])
  await see("Неверно, попробуйте ещё раз")
  assert.equal(await p.locator(".answer-review .response").count(),1)
  await t("Попробовать ещё раз")
  await see("Последняя попытка")
  for (const [i, x] of ["В профиле", "Сканировать офисный QR", "Три"].entries()) {
    await p.locator(".response").filter({ hasText: x }).click()
    await t("Ответить")
    await see("Верно!")
    if (i === 0) {
      await p.reload()
      await see("Сохранено ответов")
      await c(".scene-sheet .btn-red")
    } else await t(i === 2 ? "Итоги задания" : "Следующий вопрос")
  }
  await see("Задание завершено")
  await p.waitForFunction(() => document.querySelector("video")?.readyState >= 2)
  assert.equal((await state()).awards[2], 20)
  await go("/achievements")
  await p.locator(".product-card").filter({ hasText: "Термокружка" }).locator(".btn").click()
  await t("Подтвердить")
  await see("Покупка оформлена")
  await qr("point-3")
  await go("/scan/3")
  await p.waitForURL("**/ar/3")
  await p.waitForFunction(() => document.querySelector("video")?.readyState >= 2)
  await c(".scene-sheet .btn-red")
  await see("Сканировать этап")
  await t("Показать подсказку")
  await see("Сканировать этап")
  await t("Скрыть подсказку")
  await qr("point-1")
  await t("Сканировать этап")
  await see("Код распознан, но не подходит")
  await qr("point-2")
  await p.waitForTimeout(300)
  await t("Сканировать снова")
  await t("Продолжить")
  await c(".scene-top a")
  await c(".resume-route")
  await t("Продолжить")
  await see("Этап 3 из 3")
  await qr("point-1")
  await t("Сканировать этап")
  await see("Задание завершено")
  assert.equal((await state()).awards[3], 40)
  await qr("point-3")
  await go("/scan/3")

  await see("Задание завершено")
  assert.equal((await state()).balance, 700)
  await qr("point-1")
  await go("/scan/1")
  await t("Начать с камерой")
  for (let attempt=0;attempt<2;attempt++) {
    await c(".scene-options .response")
    await t("Ответить")
    await t(attempt===0 ? "Попробовать ещё раз" : "Итоги задания")
  }
  await see("Задание не выполнено")
  await p.waitForFunction(() => document.querySelector("video")?.readyState >= 2)
  assert.equal((await state()).balance,700)
  await go("/shop-wheel")
  await c(".wheel-spin")
  await p.waitForSelector(".wheel-result")
  assert.equal((await state()).balance, 740)
  for (let i = 1; i < 5; i++) {
    await c(".wheel-result button")
    await c(".wheel-spin")
    await p.waitForSelector(".wheel-result")
    if (i === 1) {
      await p.locator(".wheel-result strong").filter({ hasText: "Премьера" }).waitFor()
      assert.equal(await p.locator(".wheel-result button").innerText(), "Забрать")
      assert.doesNotMatch(await p.locator(".wheel-result").innerText(), /Списано/)
    }
  }
  await see("Приз ожидает выдачи")
  await c(".wheel-result button")
  await see("Попытки закончились")
  await qr("GGAR1.test")
  await go("/scan")
  await see("Выход зарегистрирован")
  await go("/shop")
  await p.click('[aria-label="Уведомления"]')
  const panel = p.locator(".notice-panel")
  await panel.waitFor()
  assert.equal(new URL(p.url()).pathname, "/shop")
  await panel.getByText("Прочитано").click()
  await panel.locator("[data-unread=false]").waitFor()
  await panel.getByText("Напоминания").click()
  await panel.locator("[name=enabled]").check()
  await panel.locator("[name=start]").fill("08:45")
  await panel.locator("[name=end]").fill("17:30")
  await panel.getByText("Сохранить", { exact: true }).click()
  await panel.getByText("Сохранено").waitFor()
  await p.mouse.click(2, 2)
  await panel.waitFor({ state: "detached" })
  await p.click('[aria-label="Уведомления"]')
  await panel.locator("[data-unread=false]").waitFor()
  await panel.getByText("Напоминания").click()
  assert.equal(await panel.locator("[name=start]").inputValue(), "08:45")
  assert.equal(await panel.locator("[name=end]").inputValue(), "17:30")
  await p.keyboard.press("Escape")
  console.log("Notifications and reminders ok")
  for (const nav of [".tabbar", ".side-nav"]) {
    const paths = await p.locator(nav + " a").evaluateAll(links => links.map(a => a.pathname))
    assert.deepEqual(paths.slice(-2), ["/leaderboard", "/profile"])
  }
  for (const [path, selector] of [
    ["/", ".goal"],
    ["/shop", ".goal-toggle"],
    ["/profile", ".player-card"],
    ["/achievements", ".unlock"],
    ["/shop-wheel", ".wheel-stage"],
    ["/notifications", ".notice-panel"],
    ["/activity", ".card"],
    ["/leaderboard", ".podium"],
    ["/my-avatar", ".face"],
  ]) {
    if (path === "/activity") {
      await p.route("**/me/office-visits?*", r => r.fulfill({ json: {
        total: 3, items: ["open", "missing_exit", "closed"].map((status, id) => ({
          id, status, office: {name: "Москва — главный офис", timezone: "Europe/Moscow"},
          check_in_at: "2026-12-19T15:00:00Z",
          check_out_at: id === 2 ? "2026-12-19T15:05:00Z" : null
        }))
      }}))
      await p.route("**/me/attendance", r => r.fulfill({ json: { weeks: [
        {week_start:"2026-12-21", status:"completed", charged:12000}
      ] }}))
      await p.route("**/me/game-activity?*", r => r.fulfill({json:{total:3,items:[0,10,1234567].map((coins_awarded, assignment_id)=>({
        assignment_id, coins_awarded, task_title:"Корпоративная культура и знакомство с офисом",status:"completed",assigned_at:new Date().toISOString()
      }))}}))
    }
    await go(path)
    await p.waitForSelector(selector)
    await p.waitForTimeout(260)
    for (const [width, height] of [
      [320, 568],
      [360, 800],
      [390, 844],
      [768, 1024],
      [1440, 900],
    ]) {
      await p.setViewportSize({ width, height })
      await p.waitForTimeout(75)
      if (path === "/activity") {
        await p.locator(".ledger .tab-btn").filter({hasText:"Посещения"}).click()
        const statuses = p.locator(".visit-entry > b")
        await statuses.first().waitFor()
        const lines = await statuses.evaluateAll(nodes => nodes.map(el => {
          const range = document.createRange()
          range.selectNodeContents(el)
          const right = el.parentElement.getBoundingClientRect().right
          const rects = Array.from(range.getClientRects())
          return rects.every(rect => Math.abs(rect.right - right) < 1) ? rects.length : -1
        }))
        assert.deepEqual(lines, [1, 2, 1], "Visit statuses at " + width)
        for (const name of ["Коины","Задания","Недели"]) {
          await p.getByRole("button", {name, exact:true}).click()
          const amounts = p.locator(".coin-entry > b")
          await amounts.first().waitFor()
          if (name === "Задания") assert.equal(await amounts.count(), 3)
          assert.ok(await amounts.evaluateAll(nodes => nodes.every(el => {
            const range = document.createRange()
            range.selectNodeContents(el)
            const lines = new Set(Array.from(range.getClientRects(), rect => rect.top))
            const row = el.parentElement.getBoundingClientRect()
            const box = el.getBoundingClientRect()
            return lines.size === 1 && box.right <= row.right + 1 && box.left >= row.left
          })), name + " " + width)
        }
      }
      const extra = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth)
      if (extra > 1) errors.push(path + " " + width + " overflow " + extra)
    }
  }
  assert.deepEqual(errors, [])
  console.log("Employee scenarios passed")
} catch (e) {
  console.error(p?.url(), (await p?.innerText("body"))?.slice(-350))
  throw e
} finally {
  await browser?.close()
  await server.close()
}
