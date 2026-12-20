import { useState, useEffect } from "react"
import { useMutation } from "@tanstack/react-query"
import { api, adminChanged, useMe, useData, base } from "../api/client"
import { DeviceQr } from "../pages/OfficeDisplay"
import { Loading } from "../components/Layout"
import { display, type Row } from "./model"
import { records } from "./data"
import { Card } from "./Card"

type Device = { id: number; office_id: number; active: boolean; last_seen?: string }
function slot(user: number, d: Device) {
  return "gg.device:" + base + ":" + user + ":" + d.office_id + ":" + d.id
}
function Details({ device: d, office, close }: { device: Device; office: string; close: () => void }) {
  const user = useMe().data!.id
  const storage = slot(user, d)
  const [secret, set] = useState(() => sessionStorage.getItem(storage) || "")
  const [qr, show] = useState(false),
    [visible, reveal] = useState(false),
    [deleting, confirm] = useState(false)
  const [copied, copy] = useState("")
  const remove = useMutation({
    mutationFn: () => api("/admin/qr-devices/" + d.id, "DELETE"),
    onSuccess: () => {
      sessionStorage.removeItem(storage)
      close()
      adminChanged()
    },
  })
  const restore = useMutation({
    gcTime: 0,
    mutationFn: async (value: string) => {
      const result = await api<{ qr_code: string }>("/devices/qr", "GET", undefined, {
        "X-Device-Key": value,
      })
      if (!result.qr_code.startsWith("GGAR1." + d.id + "."))
        throw Error("Этот ключ относится к другому устройству.")
    },
    onSuccess: (_, value) => {
      sessionStorage.setItem(storage, value)
      set(value)
    },
  })
  const pending = remove.isPending || restore.isPending
  function tab(next: boolean) {
    reveal(false)
    show(next)
    confirm(false)
    copy("")
  }
  return (
    <Card
      title={"QR-устройство № " + d.id}
      close={() => {
        if (!pending) close()
      }}
    >
      <div className="switches">
        <button className="btn" aria-pressed={!qr} onClick={() => tab(false)}>
          Информация
        </button>
        <button className="btn" aria-pressed={qr} onClick={() => tab(true)}>
          Вывести QR
        </button>
      </div>
      {!qr && (
        <div className="row-info">
          <dl>
            <div>
              <dt>Офис</dt>
              <dd>{office}</dd>
            </div>
            <div>
              <dt>Последний запрос</dt>
              <dd>{d.last_seen ? display(d.last_seen) : "Пока не было"}</dd>
            </div>
          </dl>
        </div>
      )}
      {!secret ? (
        <form
          className="device-restore"
          onSubmit={(e) => {
            e.preventDefault()
            restore.mutate(String(new FormData(e.currentTarget).get("key")).trim())
          }}
        >
          <p>
            Сервер выдаёт ключ один раз. Введите сохранённый ключ этого устройства, чтобы подключить его в
            этой вкладке.
          </p>
          <label>
            Ключ устройства
            <input name="key" type="password" autoComplete="off" required />
          </label>
          <div className="controls">
            <button className="btn btn-red" disabled={pending}>
              Подключить
            </button>
          </div>
          {restore.error && <p role="alert">{restore.error.message}</p>}
        </form>
      ) : qr ? (
        <DeviceQr initialKey={secret} deviceId={d.id} />
      ) : (
        <>
          <label>
            Ключ устройства
            <input readOnly type={visible ? "text" : "password"} autoComplete="off" value={secret} />
          </label>
          <div className="controls">
            <button className="btn" onClick={() => reveal(!visible)}>
              {visible ? "Скрыть ключ" : "Показать ключ"}
            </button>
            <button
              className="btn"
              onClick={async () => {
                try {
                  await navigator.clipboard.writeText(secret)
                  copy("Ключ скопирован")
                } catch {
                  copy("Откройте ключ и скопируйте вручную")
                }
              }}
            >
              Скопировать
            </button>
            <small aria-live="polite">{copied}</small>
          </div>
          <p>
            Сохраните ключ в надёжном месте. В этой вкладке он доступен до выхода из аккаунта или закрытия
            вкладки.
          </p>
        </>
      )}
      {!qr && (
        <>
          <footer>
            {deleting && <p>Ключ перестанет работать. Удалить устройство?</p>}
            <button
              className="btn btn-red"
              disabled={pending}
              onClick={() => (deleting ? remove.mutate() : confirm(true))}
            >
              {deleting ? "Подтвердить" : "Удалить устройство"}
            </button>
            {deleting && (
              <button className="btn" onClick={() => confirm(false)}>
                Отмена
              </button>
            )}
          </footer>
          {remove.error && <p role="alert">{remove.error.message}</p>}
        </>
      )}
    </Card>
  )
}

export function Devices({ officeId }: { officeId?: number }) {
  const user = useMe().data!.id
  const offices = useData<Row[]>("/admin/offices")
  const [pick, choose] = useState<number>()
  const list = records(offices.data)
  const office = officeId ?? pick ?? Number(list[0]?.id)
  const query = useData<Device[]>("/admin/qr-devices")
  const [selected, open] = useState<Device>()
  const name = (id: number) => String(list.find((o) => o.id === id)?.name ?? "Офис № " + id)
  const devices = (query.data ?? []).filter((d) => d.active && d.office_id === office)
  useEffect(() => {
    for (const d of query.data ?? []) if (!d.active) sessionStorage.removeItem(slot(user, d))
  }, [query.data, user])
  const create = useMutation({
    gcTime: 0,
    mutationFn: () =>
      api<{ id: number; device_key: string }>("/admin/offices/" + office + "/devices", "POST"),
    onSuccess: ({ id, device_key }) => {
      const d = { id, office_id: office, active: true }
      sessionStorage.setItem(slot(user, d), device_key)
      open(d)
      adminChanged()
    },
  })
  const current = selected && (query.data?.find((d) => d.id === selected.id) ?? selected)
  return (
    <section className="panel-content">
      <header>
        <h2>QR-устройства</h2>
        <button
          className="btn btn-red"
          disabled={!office || create.isPending}
          onClick={() => create.mutate()}
        >
          {create.isPending ? "Создание…" : "Создать"}
        </button>
      </header>
      {!officeId && (
        <>
          <Loading query={offices} />
          <label>
            Офис
            <select
              value={office || ""}
              disabled={create.isPending}
              onChange={(e) => choose(+e.target.value)}
            >
              {list.map((o) => (
                <option key={String(o.id)} value={String(o.id)}>
                  {String(o.name)}
                </option>
              ))}
            </select>
          </label>
        </>
      )}
      <Loading query={query} />
      {create.error && <p role="alert">{create.error.message}</p>}
      {query.data && <div className="count">Устройств · {devices.length}</div>}
      <div className="panel-list">
        {devices.map((d) => (
          <article key={d.id}>
            <button className="panel-row" aria-haspopup="dialog" onClick={() => open(d)}>
              <span>
                <b>QR-устройство № {d.id}</b>
                <small>{name(d.office_id)}</small>
              </span>
              <span>
                <small>Последний запрос</small>
                <b>{d.last_seen ? display(d.last_seen) : "Пока не было"}</b>
              </span>
              <strong>›</strong>
            </button>
          </article>
        ))}
      </div>
      {current?.active && (
        <Details
          key={current.id}
          device={current}
          office={name(current.office_id)}
          close={() => open(undefined)}
        />
      )}
    </section>
  )
}
