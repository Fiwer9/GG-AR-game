import { records } from "./data"
import { useState } from "react"
import { useData, feature } from "../api/client"
import { Loading } from "../components/Layout"
import { display, fieldName, iso, type Row } from "./model"
import type { Action } from "./Editor"

const states = {
  present: "Был в офисе",
  absent: "Отсутствие с причиной",
  none: "Нет отметки",
  open: "Нет выхода",
}
export function Calendar({ user, edit }: { user: Row; edit: (a: Action) => void }) {
  const [date, select] = useState(iso)
  const first = new Date(date.slice(0, 7) + "-01T12:00")
  const year = first.getFullYear(),
    month = first.getMonth()
  const count = new Date(year, month + 1, 0).getDate()
  const day = (i: number) => new Date(year, month, i, 12).toLocaleDateString("sv-SE")
  const range = "date_from=" + day(1) + "&date_to=" + day(count)
  const base = "/admin/users/" + user.id
  const days = useData<Row | Row[]>(base + "/workdays?" + range)
  const visits = useData<Row | Row[]>("/admin/office-visits?user_id=" + user.id + "&" + range)
  const work = records(days.data),
    logs = records(visits.data).filter((r) => r.user_id == null || r.user_id === user.id)
  const logDay = (r: Row) => new Date(String(r.check_in_at)).toLocaleDateString("sv-SE")
  function stateFor(d: string): keyof typeof states {
    const record = work.find((r) => r.work_date === d)
    const visits = logs.filter((r) => logDay(r) === d)
    if (
      visits.some(
        (r) =>
          r.status === "open" ||
          r.status === "missing_exit" ||
          (!r.check_out_at && r.status !== "closed" && r.check_in_at),
      )
    )
      return "open"
    if (visits.length || record?.attendance_status === "present") return "present"
    if (
      String(record?.absence_reason ?? "").trim() ||
      ["absent", "remote", "vacation", "sick_leave"].includes(String(record?.attendance_status))
    )
      return "absent"
    return "none"
  }
  const selected = work.find((r) => r.work_date === date)
  const subject = date.split("-").reverse().join(".") + " · " + user.last_name + " " + user.first_name
  const change = (status?: string) =>
    edit({
      title: "Рабочий день",
      method: "PUT",
      path: base + "/workdays",
      fields: "work_date! is_workday planned_start planned_end attendance_status! absence_reason reason!",
      subject,
      workday: true,
      row: {
        work_date: date,
        is_workday: true,
        attendance_status: "unknown",
        ...selected,
        ...(status
          ? {
              attendance_status: status,
              is_workday: true,
              absence_reason: status === "absent" ? "Прогул" : "",
            }
          : {}),
      },
    })
  const add = (now: boolean) =>
    edit({
      title: now ? "Отметить вход" : "Добавить посещение",
      method: "POST",
      path: "/admin/office-visits",
      fields: now ? "office_id! reason!" : "office_id! check_in_at! check_out_at! reason!",
      subject,
      row: {
        user_id: user.id,
        office_id: user.office_id,
        check_in_at: date + "T09:00",
        check_out_at: date + "T18:00",
      },
      visit: now ? "entry" : "history",
    })
  return (
    <div className="calendar">
      <header>
        <button className="btn" aria-label="Предыдущий месяц" onClick={() => select(day(0))}>
          ‹
        </button>
        <b>{first.toLocaleString("ru", { month: "long", year: "numeric" })}</b>
        <button className="btn" aria-label="Следующий месяц" onClick={() => select(day(count + 1))}>
          ›
        </button>
      </header>
      <Loading query={days} />
      <Loading query={visits} />
      <div className="month">
        {"Пн Вт Ср Чт Пт Сб Вс".split(" ").map((d) => (
          <small key={d}>{d}</small>
        ))}
        {Array.from({ length: count }, (_, index) => {
          const d = day(index + 1),
            state = stateFor(d)
          return (
            <button
              key={d}
              title={states[state]}
              aria-label={d + " · " + states[state]}
              style={{ gridColumnStart: index ? undefined : ((first.getDay() + 6) % 7) + 1 }}
              data-state={state}
              aria-pressed={date === d}
              onClick={() => select(d)}
            >
              {index + 1}
            </button>
          )
        })}
      </div>
      <div className="calendar-key">
        {Object.entries(states).map(([k, label]) => (
          <small key={k}>
            <i data-state={k} />
            {label}
          </small>
        ))}
      </div>
      <h3>
        {date.split("-").reverse().join(".")} · {states[stateFor(date)]}
      </h3>
      {stateFor(date) === "absent" &&
      selected?.attendance_status &&
      selected.attendance_status !== "unknown" ? (
        <small>{display(selected.attendance_status)}</small>
      ) : null}
      {selected?.absence_reason ? <p>{String(selected.absence_reason)}</p> : null}
      {logs
        .filter((r) => logDay(r) === date)
        .map((r) => {
          const path = "/admin/office-visits/" + (r.visit_id ?? r.id)
          return (
            <div className="controls" key={path}>
              <button
                className="btn"
                onClick={() =>
                  edit({
                    title: "Изменить посещение",
                    subject,
                    path,
                    method: "PATCH",
                    fields: "check_in_at! check_out_at reason!",
                    row: r,
                  })
                }
              >
                {display(r.check_in_at)} — {r.check_out_at ? display(r.check_out_at) : "Нет выхода"}
              </button>
              {r.status === "open" && !r.check_out_at && (
                <button
                  className="btn btn-red"
                  onClick={() =>
                    edit({
                      title: "Отметить выход",
                      subject,
                      path,
                      method: "PATCH",
                      fields: "reason!",
                      visit: "exit",
                    })
                  }
                >
                  Отметить выход
                </button>
              )}
            </div>
          )
        })}
      <div className="controls">
        {feature("manualEntry") && date === iso() && (
          <button className="btn btn-red" onClick={() => add(true)}>
            Отметить вход
          </button>
        )}
        <button className="btn btn-red" onClick={() => add(false)}>
          Добавить посещение
        </button>
        <button className="btn" onClick={() => change("present")}>
          Присутствие
        </button>
        <button className="btn" onClick={() => change("absent")}>
          Прогул
        </button>
        <button className="btn" onClick={() => change()}>
          Изменить день
        </button>
        <button
          className="btn"
          onClick={() =>
            edit({
              title: "Отсутствие за период",
              subject,
              method: "POST",
              path: base + "/absences",
              fields: "date_from! date_to! attendance_status! absence_reason! is_workday",
              row: { date_from: date, date_to: date, attendance_status: "vacation", is_workday: false },
            })
          }
        >
          Отсутствие за период
        </button>
        {selected && (
          <button
            className="btn"
            onClick={() =>
              edit({
                title: "Убрать день",
                subject,
                method: "DELETE",
                path: base + "/workdays/{work_date}",
                fields: "work_date!",
                row: { work_date: date },
              })
            }
          >
            Убрать день
          </button>
        )}
      </div>
      <p>
        Время указано по часам устройства. Для завершённого посещения укажите вход и выход. Отметка дня меняет
        только календарь.
      </p>
    </div>
  )
}

export function Charts({ rows }: { rows: Row[] }) {
  const ordered = [...rows].sort((a, b) => String(a.date ?? a.day).localeCompare(String(b.date ?? b.day)))
  const keys = Object.keys(rows[0]).filter(
    (k) => !/(^id$|_id$|date|^day$)/.test(k) && rows.some((r) => typeof r[k] === "number"),
  )
  return (
    <div className="charts">
      {keys.map((k) => {
        const nums = ordered.map((r) => Number(r[k]) || 0),
          max = Math.max(1, ...nums)
        const avg = /percent|dau|avg/.test(k)
        const label = (r: Row) =>
          String(r.date ?? r.day ?? "")
            .slice(5, 10)
            .split("-")
            .reverse()
            .join(".")
        return (
          <section key={k}>
            <small>
              {fieldName(k)} · {avg ? "в среднем" : "всего"}
            </small>
            <h2>
              {(nums.reduce((a, b) => a + b, 0) / (avg ? nums.length : 1)).toLocaleString("ru", {
                maximumFractionDigits: 1,
              })}
            </h2>
            <div className="bars">
              {nums.map((n, i) => (
                <i
                  key={i}
                  style={{ height: Math.max(2, (n / max) * 100) + "%" }}
                  title={label(ordered[i]) + " · " + n}
                />
              ))}
            </div>
            <header>
              <small>{label(ordered[0])}</small>
              <small>{label(ordered.at(-1)!)}</small>
            </header>
          </section>
        )
      })}
    </div>
  )
}
