self.addEventListener("push", (event) => {
  const notice = event.data?.json()
  if (!notice) return
  event.waitUntil(
    self.registration.showNotification("AR Game", {
      body: notice.kind === "entry" ? "Отметьте вход в офис" : "Отметьте выход из офиса",
      tag: "gg-" + notice.id,
    }),
  )
})
self.addEventListener("notificationclick", (event) => {
  event.notification.close()
  event.waitUntil(self.clients.openWindow("/notifications"))
})
