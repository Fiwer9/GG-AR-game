import { useState } from "react"
import { useMutation } from "@tanstack/react-query"
import { api, adminChanged, cache, useMe } from "../api/client"
import type { Row } from "./model"
import { Card } from "./Card"

const nouns: Record<string, string> = {
  users: "аккаунт сотрудника",
  "game-points": "игровую точку",
  "shop-items": "товар",
  achievements: "мерч",
  milestones: "стрик дней",
}

export function RemoveRecord({
  section,
  row,
  done,
}: {
  section: string
  row: Row
  done: (message: string) => void
}) {
  const me = useMe().data
  const [confirm, show] = useState(false)
  const account = section === "users"
  const name =
    row.name ||
    row.full_name ||
    [row.last_name, row.first_name, row.patronymic].filter(Boolean).join(" ") ||
    row.email
  const path = "/admin/" + section + "/" + row.id
  const change = useMutation({
    mutationFn: () => api(path, "DELETE"),
    onSuccess() {
      done("Запись удалена")
      cache.removeQueries({ queryKey: [path], exact: true })
      adminChanged()
    },
  })
  if (
    !nouns[section] ||
    row.id == null ||
    (account && (!me || String(me.id) === String(row.id)))
  )
    return null
  function cancel() {
    if (change.isPending) return
    change.reset()
    show(false)
  }
  return (
    <>
      <button className="btn record-danger" type="button" onClick={() => show(true)}>
        Удалить
        {account ? " аккаунт" : ""}
      </button>
      {confirm && (
        <Card title={"Удалить " + nouns[section] + "?"} close={cancel}>
          <p>
            <b>{String(name)}</b>
            {account && row.email && name !== row.email ? " · " + row.email : ""}
          </p>
          <p>
            Отменить удаление через панель нельзя.
          </p>
          {change.error && <p role="alert">{change.error.message}</p>}
          <footer>
            <button type="button" className="btn" disabled={change.isPending} onClick={cancel}>
              Отмена
            </button>
            <button
              type="button"
              className="btn btn-red"
              disabled={change.isPending}
              onClick={() => change.mutate()}
            >
              {change.isPending ? "Подождите…" : "Удалить"}
            </button>
          </footer>
        </Card>
      )}
    </>
  )
}
