import { readFileSync } from "node:fs"
import { createRequire } from "node:module"
import { isolate, login, testConfig } from "./intercept.mjs"
import { chromium } from "playwright-core"
import { createServer } from "vite"
import assert from "node:assert/strict"
const server = await createServer({
  ...testConfig,
  server: { hmr: false, host: "localhost", port: 5194 },
  cacheDir: "node_modules/.vite-admin",
})
let browser, p
try {
  await server.listen()
  browser = await chromium.launch({ channel: "chrome" })
  const errors = []
  for (const role of ["admin", "manager", "employee"]) {
    p = await browser.newPage({ viewport: { width: 1366, height: 900 } })
    p.setDefaultTimeout(6500)
    p.on("pageerror", (e) => errors.push(e.message))
    await p.route("https://**", (r) => r.abort())
    const go = (path) => p.goto(new URL(path, server.resolvedUrls.local[0]).href)
    const click = (x) => p.getByText(x, { exact: true }).first().click(),
      c = (x) => p.click(x),
      fill = (name, v) => p.fill("dialog [name=" + name + "]", v)
    const commit = async () => {
      await click("Проверить")
      await click("Подтвердить")
      await p.waitForSelector("dialog:not(.record-card)", { state: "detached" })
    }
    await isolate(p, role)
    await go("/")
    await login(p)
    if (role === "employee") {
      await c(".avatar-next")
      await p.waitForURL("**/profile")
      await go("/admin/users")
      await p.waitForSelector(".hero")
      assert.equal(await p.locator(".console").count(), 0)
      continue
    }
    await p.waitForSelector(".hero")
    await go("/admin")
    await p.waitForSelector(".panel-row")
    if (role === "manager") {
      await c(".panel-row")
      await click("Статистика")
      await p.waitForSelector(".row-info dl")
      assert.equal(await p.locator(".panel-content .btn-red").count(), 0)
      await go("/admin/settings")
      await p.waitForURL("**/admin/employees")
      await click("Сводка")
      await p.waitForSelector(".panel-row")
      assert.equal(await p.locator("dialog").count(), 0)
      continue
    }
    await click("Сотрудники")
    for (const checked of [false, true]) {
      const toggle = p.waitForRequest((r) => r.method() === "PATCH" && r.url().includes("/admin/users/"))
      await c(".staff input[role=switch]")
      assert.equal((await toggle).postDataJSON().is_active, checked)
      await p.waitForSelector(
        ".staff tr:first-child input:enabled" + (checked ? ":checked" : ":not(:checked)"),
      )
      assert.equal(await p.locator("dialog").count(), 0)
    }
    await c(".panel-row")
    await click("Посещения")
    await c(".month button")
    await click("Прогул")
    await fill("reason", "Проверка календаря")
    await commit()
    await p.locator("dialog .switches").getByText("Профиль").click()
    await click("Корректировка коинов")
    await fill("amount", "17")
    await fill("reason", "Проверка")
    await commit()
    await click("Баланс и операции")
    await p.getByText("1257", { exact: true }).first().waitFor()
    await p.keyboard.press("Escape")
    // Separate browser storage so the employee cannot receive the admin tab's change signal.
    const employee = await browser.newPage()
    await isolate(employee, "employee", true)
    await employee.goto(server.resolvedUrls.local[0])
    await login(employee)
    await employee.click(".avatar-next")
    await employee.waitForURL("**/profile")
    await employee.goto(new URL("/shop", server.resolvedUrls.local[0]).href)
    await employee.locator(".product-card .btn-red").first().click()
    await click("Товары")
    await c(".panel-row")
    await fill("description", "Описание после изменения администратором")
    await fill("price", "245")
    await commit()
    await employee.getByText("Описание после изменения администратором").waitFor({ timeout: 22000 })
    await employee.getByText(/Товар изменился/).waitFor()
    assert.equal(await employee.locator(".modal .btn-red").count(), 0)
    await employee.close()
    console.log("separate user catalog refresh and purchase guard ok")
    await click("Мерч")
    await c(".panel-row")
    await fill("condition", "Посетить офис")
    await fill("required", "60")
    await p.selectOption('dialog [name="metric"]', "participation_days")
    await fill("stock", "7")
    const stockUpdate = p.waitForRequest(
      (r) => r.method() === "PATCH" && r.url().includes("/admin/achievements/"),
    )
    await commit()
    const stockBody = (await stockUpdate).postDataJSON()
    assert.equal(stockBody.revision, 0)
    assert.equal(stockBody.stock, 7)
    assert.equal(stockBody.required, 60)
    assert.equal(stockBody.metric, "participation_days")
    assert.equal(stockBody.condition, "Посетить офис")
    await click("+ Создать")
    await fill("name", "Тестовая награда")
    await fill("price", "55")
    await fill("stock", "2")
    await fill("condition", "Выполнить задания")
    await fill("required", "3")
    await p.setViewportSize({ width: 320, height: 800 })
    assert.ok(
      await p.locator(".merch-requirement").evaluate((el) => {
        const a = el.querySelector("input").getBoundingClientRect(),
          b = el.querySelector("select").getBoundingClientRect()
        return a.top === b.top && a.right <= b.left && b.right <= innerWidth
      }),
    )
    await p.setViewportSize({ width: 1366, height: 900 })
    const newMerch = p.waitForRequest((r) => r.method() === "POST" && r.url().endsWith("/admin/achievements"))
    await commit()
    const merchBody = (await newMerch).postDataJSON()
    assert.equal(merchBody.required, 3)
    assert.equal(merchBody.metric, "tasks_completed")
    assert.equal(merchBody.condition, "Выполнить задания")
    console.log("Merch requirement and stock revision ok")
    await click("Статистика")
    await click("Посещения")
    await c(".panel-row")
    await click("Отметить выход")
    await fill("reason", "Сотрудник завершил рабочий день")
    const exitRequest = p.waitForRequest(
      (r) => r.method() === "PATCH" && r.url().includes("/admin/office-visits/"),
    )
    await commit()
    const exitData = (await exitRequest).postDataJSON()
    assert.ok(Date.parse(exitData.check_out_at))
    assert.deepEqual(Object.keys(exitData).sort(), ["check_out_at", "reason"])
    await p.route("**/api/v1/admin/departments*", (route) =>
      route.fulfill({
        status: 403,
        json: {
          error: { code: "FORBIDDEN", message: "Доступ запрещён" },
        },
      }),
    )
    await go("/admin/departments")
    await p.getByText("Нет доступа к разделу").waitFor()
    assert.equal(await p.locator(".panel-content .panel-row").count(), 0)
    await p.unroute("**/api/v1/admin/departments*")
    await click("Проверить доступ")
    await click("+ Создать")
    await fill("name", "Тестовый отдел")
    await p.selectOption(".dept-people select", "1")
    const member = p.locator(".dept-list label").filter({ hasText: "Смирнова" }).locator("input")
    await member.check()
    const move = p.waitForRequest((r) => r.method() === "PATCH" && r.url().endsWith("/admin/users/1"))
    await commit()
    await click("Тестовый отдел")
    assert.equal((await move).postDataJSON().department_id, 2)
    assert.equal(await p.inputValue(".dept-people select"), "1")
    assert.equal(await member.isChecked(), true)
    await member.uncheck()
    await p.selectOption(".dept-people select", "")
    const unassign = p.waitForRequest((r) => r.method() === "PATCH" && r.url().endsWith("/admin/users/1"))
    await fill("name", "Отдел QA")
    await commit()
    assert.equal((await unassign).postDataJSON().department_id, null)
    await click("Отдел QA")
    assert.equal(await p.inputValue(".dept-people select"), "")
    await member.check()
    await commit()
    await click("Отдел QA")
    assert.ok(await member.isChecked())
    await member.uncheck()
    await commit()
    await click("Отдел QA")
    await p.waitForSelector("dialog footer .dept-delete.btn-red")
    console.log("Department manager and membership ok")
    await click("Удалить")
    await commit()
    await click("Игры")
    await click("+ Создать игру")
    const gameFill = (key, value) => p.fill(".game-form [name=" + key + "]", value)
    await gameFill("title", "Вопрос QA")
    assert.equal(await p.locator("dialog").count(), 0)
    await gameFill("reward_coins", "17")
    await gameFill("q0", "Сколько будет два плюс два?")
    await gameFill("o0_0", "4")
    await gameFill("o0_1", "5")
    await click("＋ Добавить вариант")
    await gameFill("o0_2", "6")
    await c(".game-form [name=right0]")
    const savedTask = p.waitForRequest((r) => r.method() === "POST" && r.url().endsWith("/admin/tasks"))
    await click("Сохранить черновик")
    const created = (await savedTask).postDataJSON()
    assert.equal(created.reward_coins, 17)
    assert.equal(created.questions[0].options.length, 3)
    await click("Вопрос QA")
    assert.equal(await p.inputValue(".game-form [name=reward_coins]"), "17")
    await gameFill("reward_coins", "23")
    await gameFill("q0", "Сколько будет три плюс три?")
    await p.getByLabel("Верный ответ 3").check()
    await p.getByLabel("Удалить вариант 2").click()
    const updatedTask = p.waitForRequest((r) => r.method() === "PATCH" && r.url().includes("/admin/tasks/"))
    await click("Сохранить")
    const updated = (await updatedTask).postDataJSON()
    assert.equal(updated.reward_coins, 23)
    assert.deepEqual(updated.questions[0].options, [
      { text: "4", is_correct: false },
      { text: "6", is_correct: true },
    ])
    const publish = p.waitForRequest((r) => r.method() === "PATCH" && r.url().includes("/admin/tasks/"))
    await p.getByRole("switch", { name: "Активность · Вопрос QA" }).click()
    assert.equal((await publish).postDataJSON().lifecycle, "published")
    assert.equal(await p.locator("dialog").count(), 0)
    const taskWrites = []
    p.on("request", (req) => {
      if (req.url().includes("/admin/tasks") && req.method() !== "GET") taskWrites.push(req)
    })
    await click("Кофейная пауза")
    await gameFill("title", "Проверка изменения")
    await p.route(
      "**/admin/tasks/1",
      (route) =>
        route.fulfill({
          status: 409,
          json: { error: { code: "TASK_IN_USE", message: "Задание уже выдавалось" } },
        }),
      { times: 1 },
    )
    await click("Сохранить")
    await p.getByText(/Копия не создана/).waitFor()
    assert.equal(await p.inputValue(".game-form [name=title]"), "Проверка изменения")
    await click("Сохранить")
    await click("Проверка изменения")
    assert.equal(taskWrites.length, 2)
    for (const request of taskWrites) {
      assert.equal(request.method(), "PATCH")
      assert.ok(request.url().endsWith("/admin/tasks/1"))
      assert.deepEqual(request.postDataJSON(), { title: "Проверка изменения" })
    }
    await click("Отмена")
    await click("Блиц об игре")
    const remove = p.locator(".game-delete")
    for (const width of [320, 1366]) {
      await p.setViewportSize({ width, height: 800 })
      await remove.scrollIntoViewIfNeeded()
      const before = await remove.boundingBox()
      await remove.click()
      assert.equal(await remove.innerText(), "Подтвердить")
      assert.deepEqual(await remove.boundingBox(), before)
      await click("Отмена")
      assert.equal(await remove.innerText(), "Удалить игру")
    }
    assert.equal(taskWrites.length, 2)
    await remove.click()
    await remove.click()
    await p.locator(".game-form").waitFor({ state: "detached" })
    assert.equal(taskWrites.at(-1).method(), "DELETE")
    console.log("In-place editing, conflict handling and deletion ok")
    await click("Офис")
    await c(".panel-row")
    await c(".record-card .panel-row")
    await p.waitForSelector(".dept-delete")
    await p.mouse.click(4, 4, { button: "right" })
    assert.equal(await p.locator("dialog[open]").count(), 2)
    await p.mouse.click(4, 4)
    await p.waitForSelector(".dept-delete", { state: "detached" })
    assert.equal(await p.locator("dialog[open]").count(), 1)
    await click("QR-устройства")
    for (const n of [1, 2]) {
      await click("Создать")
      const secret = p.locator("dialog input[readonly]")
      await secret.waitFor()
      assert.equal(await secret.getAttribute("type"), "password")
      await click("Показать ключ")
      assert.equal(await secret.inputValue(), "test-key-" + n)
      await p.keyboard.press("Escape")
      await secret.waitFor({ state: "detached" })
    }
    await click("QR-устройство № 1")
    assert.equal(await p.locator("dialog input[readonly]").getAttribute("type"), "password")
    let calls = 0
    await p.route("**/devices/qr", async (route) => {
      const headers = route.request().headers()
      assert.equal(headers.authorization, undefined)
      assert.equal(headers["x-device-key"], "test-key-1")
      const now = Date.now()
      await route.fulfill({
        json: {
          qr_code: "GGAR1.1.123.test-" + ++calls,
          server_time: new Date(now),
          refresh_at: new Date(now + 1500),
          expires_at: new Date(now + 3500),
        },
      })
    })
    await click("Вывести QR")
    const canvas = p.locator("dialog canvas")
    const original = await canvas.evaluate((el) => el.toDataURL())
    const displayedCall = calls
    const qrDownload = p.waitForEvent("download")
    await click("Скачать QR в PNG")
    const qrFile = await qrDownload
    const require = createRequire(import.meta.url)
    const reader = require("zxing-wasm/reader")
    reader.prepareZXingModule({
      overrides: { wasmBinary: readFileSync(require.resolve("zxing-wasm/reader/zxing_reader.wasm")) },
    })
    const png = readFileSync(await qrFile.path())
    assert.equal("data:image/png;base64," + png.toString("base64"), original)
    assert.equal((await reader.readBarcodes(png))[0].text, "GGAR1.1.123.test-" + displayedCall)
    await p.waitForFunction((src) => document.querySelector("dialog canvas")?.toDataURL() !== src, original)
    assert.ok(calls > displayedCall)
    await p.keyboard.press("Escape")
    console.log("device QR download and refresh ok")
    await p.keyboard.press("Escape")
    await click("Игровые точки")
    await p.route("**/admin/game-points/*/qr?format=png", (r) =>
      r.fulfill({ contentType: "image/png", body: png }),
    )
    await c(".panel-row")
    await click("Открыть QR")
    const image = p.locator(".point-preview img")
    await image.evaluate((el) => el.decode())
    const pointDownload = p.waitForEvent("download")
    await c(".point-preview a")
    assert.deepEqual(readFileSync(await (await pointDownload).path()), png)
    await c(".point-preview .round-close")
    await p.locator("dialog label").filter({ hasText: "Вопрос QA" }).locator("input[type=checkbox]").check()
    const linked = p.waitForRequest((r) => r.method() === "POST" && r.url().endsWith("/game-points"))
    await commit()
    assert.equal((await linked).postDataJSON().game_point_ids.length, 1)
    await go("/admin/qr-devices")
    await c(".panel-row")
    await click("Удалить устройство")
    await click("Подтвердить")
    await p.locator("dialog").waitFor({ state: "detached" })
    await p.getByText("QR-устройство № 1", { exact: true }).waitFor({ state: "detached" })
    await click("QR-устройство № 2")
    assert.equal(await p.locator("dialog input[readonly]").inputValue(), "test-key-2")
    await p.keyboard.press("Escape")
    await click("Статистика")
    await click("Сводка")
    const download = p.waitForEvent("download")
    await click("Скачать CSV")
    assert.match((await download).suggestedFilename(), /csv$/)
    await click("Общие правила")
    const saveInline = async () => {
      assert.equal(await p.locator("dialog").count(), 0)
      const request = p.waitForRequest((r) => r.method() === "PATCH" && r.url().endsWith("/admin/settings"))
      await click("Сохранить")
      await p.locator(".settings-save [role=status]").waitFor()
      return (await request).postDataJSON()
    }
    await p.fill("[name=daily_game_coin_limit]", "88")
    await p.fill('[name="rewards.question"]', "15")
    await p.getByRole("switch", {name:"Самостоятельная регистрация"}).check()
    const rules = await saveInline()
    assert.equal(rules.daily_game_coin_limit, 88)
    assert.equal(rules.rewards.question, 15)
    assert.equal(rules.self_registration_enabled, true)
    assert.ok(!rules.fortune_wheel)
    await click("Колесо удачи")
    await p.fill("[name=max_spins_per_day]", "6")
    await c(".remove-prize")
    assert.equal(await p.locator(".settings-save button").isDisabled(), true)
    await click("Вернуть")
    await click("+ Добавить награду")
    await p.locator('.prize-card input[maxlength="200"]').last().fill("Тестовая награда")
    await c(".remove-prize")
    const wheel = await saveInline()
    assert.deepEqual(
      wheel.fortune_wheel.prizes.map((r) => r.label),
      ["Тестовая награда"],
    )
    assert.equal(await p.locator(".removed-prize").count(), 0)
    assert.equal(wheel.fortune_wheel.max_spins_per_day, 6)
    assert.ok(!wheel.rewards)
    await click("Общие правила")
    await click("Журнал действий")
    await p.waitForSelector(".panel-row")
    const links = await p
      .locator(".console-grid nav a")
      .evaluateAll((els) => els.map((e) => e.getAttribute("href")))
    for (const href of links) {
      await c('.console-grid a[href="' + href + '"]')
      await p.waitForSelector(
        href.endsWith("wheel") ? ".prize-grid" : href.endsWith("settings") ? ".rule-group" : ".count",
      )
      assert.equal(await p.locator(".panel-content [role=alert]").count(), 0)
      for (const width of [320, 1366]) {
        await p.setViewportSize({ width, height: 800 })
        assert.ok(
          await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1),
          href + " " + width,
        )
      }
    }
    await go("/admin/users")
    const month = new Date().toLocaleDateString("sv-SE").slice(0, 7)
    await p.route("**/users/*/workdays?*", (r) =>
      r.fulfill({ json: [{ work_date: month + "-02", attendance_status: "vacation" }] }),
    )
    await p.route("**/office-visits?*", (r) =>
      r.fulfill({
        json: [
          { visit_id: 1, check_in_at: month + "-01T10:00", check_out_at: month + "-01T12:00" },
          { visit_id: 2, check_in_at: month + "-04T10:00", status: "closed" },
          { visit_id: 3, check_in_at: month + "-04T14:00", status: "open" },
        ],
      }),
    )
    await c(".panel-row")
    await click("Посещения")
    for (const [i, state] of ["present", "absent", "none", "open"].entries())
      await p.waitForSelector(".month button:nth-of-type(" + (i + 1) + ')[data-state="' + state + '"]')
    console.log("Calendar and inline settings ok")
    for (const section of ["shop-items", "milestones", "game-points", "achievements", "users"]) {
      await go("/admin/" + section)
      await p.locator(".panel-row").last().click()
      const trigger = p.locator(".record-danger")
      const method = "DELETE"
      assert.match(await trigger.innerText(), /Удалить/)
      await trigger.click()
      await p.keyboard.press("Escape")
      await trigger.click()
      const sent = p.waitForRequest(r => r.method() === method && r.url().includes("/admin/" + section + "/"))
      await p.locator("dialog dialog footer .btn-red").click()
      const req = await sent
      assert.equal(req.postData(), null)
      await p.waitForSelector("dialog", { state: "detached" })
    }
    console.log("Five record deletion scenarios ok")
    console.log(links.length + " admin sections")
  }
  assert.deepEqual(errors, [])
  console.log("Role tests passed")
} catch (e) {
  console.error(p?.url(), (await p?.innerText("body"))?.slice(-500))
  throw e
} finally {
  await browser?.close()
  await server.close()
}
