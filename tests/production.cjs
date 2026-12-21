const { chromium } = require("playwright-core"),
  assert = require("node:assert/strict")
;(async () => {
  const server = await (
      await import("vite")
    ).preview({ configFile: false, preview: { host: "localhost", port: 0 } }),
    browser = await chromium.launch({
      channel: "chrome",
      headless: true,
      args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"],
    })
  try {
    const p = await browser.newPage({ viewport: { width: 375, height: 812 } })
    p.setDefaultTimeout(4000)
    const errors = []
    p.on("pageerror", (e) => errors.push(e.message))
    const origin = server.resolvedUrls.local[0]
    await p.route("**/*", (r) => (r.request().url().startsWith(origin) ? r.continue() : r.abort()))
    await p.route("https://**", (r) => r.abort())
    await p.goto(origin)
    async function login() {
      await p.fill("[name=email]", "fixture@example.org")
      await p.fill("[name=password]", "not-a-password")
      await p.click("form button[type=submit],form button.auth-submit")
    }
    await p.route("**/api/v1/**", (r) => r.abort())
    await login()
    await p.waitForSelector("[role=alert]")
    console.log("offline ok")
    let avatar = null,
      paid = false,
      keys = [],
      expired = false,
      done = false
    const token = {
      access_token: "test",
      expires_in: 3600,
      token_type: "bearer",
      must_change_password: false,
      needs_avatar: !avatar,
    }
    await p.route("**/api/v1/**", async (r) => {
      const req = r.request(),
        path = new URL(req.url()).pathname.slice(7),
        body = req.postDataJSON(),
        send = (json, status = 200) => r.fulfill({ json, status })
      if (path === "/auth/login") return send({ ...token, must_change_password: true })
      if (path === "/devices/qr") {
        if (req.headers().authorization || req.headers()["x-device-key"] !== "display-test")
          errors.push("device auth")
        return send({
          qr_code: "GGAR1.test",
          server_time: new Date().toISOString(),
          refresh_at: new Date(Date.now() + 20000).toISOString(),
          expires_at: new Date(Date.now() + 30000).toISOString(),
        })
      }
      if (path === "/visits/scan") {
        if (body.qr_code !== "GGAR1.test") errors.push("wrong qr")
        return send({
          event: "entry",
          visit: { office: { timezone: "Asia/Yekaterinburg" } },
          occurred_at: new Date().toISOString(),
        })
      }
      if (req.headers().authorization !== "Bearer test") errors.push("missing token " + path)
      if (expired) return send({ error: { message: "expired" } }, 401)
      if (path === "/auth/change-password") return send(token)
      if (path === "/me")
        return send({
          id: 9,
          full_name: "Тест Проверка",
          first_name: "Тест",
          last_name: "Проверка",
          role: "manager",
          wallet: { balance: paid ? 90 : 100 },
          ar_avatar: avatar,
        })
      if (path === "/me/ar-avatar") {
        avatar = { ...avatar, ...body }
        return send(avatar)
      }
      if (path === "/me/office-visits") return send({ items: [], total: 0 })
      if (path === "/game/today")
        return send({
          date: "2026-12-19",
          assignments: [],
          game_coins_earned_today: 0,
          daily_limit_remaining: 50,
        })
      if (path === "/game-points") return send([])
      if (path === "/shop/items")
        return send([
          {
            id: 1,
            name: "Фон «Космос»",
            image_url: "/missing.png",
            price: 10,
            is_active: true,
            is_owned: paid,
            can_purchase: !paid,
          },
        ])
      if (path === "/shop/purchases") {
        keys.push(req.headers()["idempotency-key"])
        if (keys.length === 1) return r.abort()
        paid = true
        return send({ balance: 90 })
      }
      if (path === "/fortune-wheel/state")
        return send({
          balance: 90,
          can_spin: true,
          prizes: [28, 17, 9, 2, 44].map((weight, i) => ({
            id: String(i + 1),
            label: "Приз",
            weight,
            section: i + 1,
          })),
          next_spin_price: 10,
        })
      if (path === "/fortune-wheel/spins")
        return send({ prize: { id: "4", section: 4, label: "Приз" }, price_paid: 10, balance: 80 })
      if (path === "/game/assignments/7")
        return send({
          id: 7,
          status: done ? "completed" : "assigned",
          task: { title: "Игра" },
          questions: [{ id: 1, text: "Вопрос", options: [{ id: 11, text: "Ответ" }] }],
        })
      if (path.endsWith("/answers")) {
        done = true
        return send({
          is_correct: true,
          correct_option_id: 11,
          coins_awarded: 17,
          bonus_awarded: 5,
          assignment: {
            id: 7,
            status: "completed",
            task: { title: "Игра" },
            questions: [{ id: 1, is_correct: true, selected_option_id: 11, options: [] }],
            result: { status: "completed", coins_awarded: 17, bonus_awarded: 5 },
          },
        })
      }
      if (path === "/me/goal") return send(null)
      if (path === "/me/reminders") return send({ enabled: false, start: "09:00", end: "18:00" })
      if (path === "/me/notifications" || path === "/me/inventory") return send([])
      if (path === "/manager/employees") return send({ items: [], total: 0 })
      if (path === "/me/statistics")
        return send(
          Object.fromEntries(
            "coins_earned_total tasks_completed office_visits participation_days office_time_seconds fortune_wheel_spins fortune_wheel_coins_spent fortune_wheel_coins_won penalty_coins refunded_coins"
              .split(" ")
              .map((k) => [k, 0]),
          ),
        )
      errors.push(path)
      return send({}, 404)
    })
    await login()
    await p.fill("[name=current_password]", "temp-password")
    await p.fill("[name=new_password]", "new-password")
    await p.click(".auth-submit")
    await p.click(".avatar-next")
    await p.waitForSelector(".profile-page")
    await p.goto(origin)
    await p.reload()
    await p.waitForSelector(".hero")
    console.log("auth + forced change + avatar + reload ok")
    for (const url of ["profile", "notifications", "team", "shop"]) {
      await p.goto(origin + url)
      await p.waitForSelector("h1")
      await p.waitForTimeout(100)
      console.log(url, await p.evaluate(() => document.body.scrollWidth - innerWidth))
    }
    await p.locator('.product-art[src="/shop/orbit.png"]').evaluate((img) => img.decode())
    await p.click(".product-card button")
    await p.click(".modal .btn-red")
    await p.waitForSelector(".modal [role=alert]")
    await p.click(".modal .btn-red")
    await p.waitForSelector("text=Покупка оформлена")
    assert(keys[0] && keys[0] === keys[1])
    console.log("idempotency ok")
    await p.goto(origin + "shop-wheel")
    await p.click(".wheel-spin")
    await p.waitForSelector(".wheel-result", { timeout: 6000 })
    const fourth = p.locator(".wheel-disc span").nth(3)
    assert.equal(await fourth.innerText(), "4")
    const mark = await fourth.boundingBox()
    const pointer = await p.locator(".wheel-pointer circle").boundingBox()
    const disc = await p.locator(".wheel-disc").boundingBox()
    const offset = Math.abs(mark.x + mark.width / 2 - pointer.x - pointer.width / 2)
    assert(offset < disc.width * 0.032 && mark.y > pointer.y && mark.y < disc.y + disc.height / 2)
    const rotation = () => p.locator(".wheel-disc").evaluate(el => parseFloat(el.style.transform.slice(7)))
    const first = await rotation()
    await p.click(".wheel-result button")
    assert.equal(await rotation(), first)
    await p.click(".wheel-spin")
    await p.waitForSelector(".wheel-result", { timeout: 6000 })
    const second = await rotation()
    for (const degrees of [first, second]) {
      const stop = (360 - degrees % 360) % 360
      assert(stop > 360 * 0.54 && stop < 360 * 0.56)
    }
    assert(second > first + 1080)
    console.log("spin ok")
    await p.goto(origin + "ar/7")
    await p.click(".scene-sheet button")
    await p.click(".response")
    await p.getByText("Ответить", { exact: true }).click()
    await p.getByText("Итоги задания").click()
    await p.waitForSelector("text=Задание завершено")
    assert.equal(await p.locator(".scene-reward strong").innerText(), "+17")
    assert.match(await p.locator(".scene-reward").innerText(), /Всего начислено: 22/)
    console.log("camera + answer + reward ok")
    await p.goto(origin + "office-display")
    await p.fill("input[name=key]", "display-test")
    await p.click("form button")
    const qr = await p.locator(".device-qr canvas").evaluate((el) => el.toDataURL())
    assert.equal(await p.locator(".office-display button").count(), 1)
    assert.equal(await p.locator(".device-qr small").count(), 0)
    await p.getByRole("button", { name: "Закрыть QR-код" }).click()
    assert.equal(await p.inputValue("input[name=key]"), "")
    assert.equal(await p.locator(".device-qr").count(), 0)
    await p.addInitScript((png) => {
      navigator.mediaDevices.getUserMedia = async () => {
        const canvas = document.createElement("canvas")
        canvas.width = canvas.height = 420
        const ctx = canvas.getContext("2d")
        const image = new Image()
        image.src = png
        await image.decode()
        setInterval(() => ctx.drawImage(image, 0, 0, 420, 420), 100)
        return canvas.captureStream(10)
      }
    }, qr)
    await p.goto(origin + "scan")
    await p.waitForSelector("text=Вход зарегистрирован", { timeout: 5000 })
    console.log("device QR + scanner ok")
    expired = true
    await p.reload()
    await p.waitForSelector(".auth-submit")
    console.log("401 ok")
    assert.deepEqual(errors, [])
  } finally {
    await browser.close()
    server.httpServer.close()
  }
})().catch((e) => {
  console.error(e)
  process.exit(1)
})
