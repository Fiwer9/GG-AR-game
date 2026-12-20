import { useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { api } from "../api/client"
import type { Row } from "./model"
import { records } from "./data"
import { Loading } from "../components/Layout"

async function directory({ signal }: { signal: AbortSignal }) {
  const people: Row[] = []
  while (true) {
    const result = await api<Row | Row[]>(
      "/admin/users?limit=50&offset=" + people.length,
      "GET",
      undefined,
      {},
      signal,
    )
    const page = records(result)
    people.push(...page)
    if (!page.length || Array.isArray(result) || people.length >= Number(result.total ?? people.length)) break
  }
  return people
}
function name(r: Row) {
  return String(r.full_name || [r.last_name, r.first_name, r.patronymic].filter(Boolean).join(" ") || r.email)
}
function department(r: Row) {
  return r.department_id ?? (r.department as Row)?.id
}
export function Department({ row }: { row?: Row }) {
  const query = useQuery({
    queryKey: ["admin-department-directory"],
    queryFn: directory,
    refetchOnWindowFocus: false,
    staleTime: 0,
    gcTime: 0,
  })
  const [term, search] = useState("")
  const [changes, set] = useState<Record<string, boolean>>({})
  if (!query.data)
    return (
      <div className="dept-people">
        <Loading query={query} />
        <input type="hidden" name="directory-unavailable" />
      </div>
    )
  const users = query.data
  const current = row?.manager_id
  const member = (r: Row) => row?.id != null && department(r) === row.id
  const chosen = (r: Row) => changes[String(r.id)] ?? member(r)
  const visible = users
    .filter((r) => (name(r) + " " + r.email).toLowerCase().includes(term.toLowerCase().trim()))
    .sort((a, b) => Number(member(b)) - Number(member(a)) || name(a).localeCompare(name(b), "ru"))
  return (
    <div className="dept-people">
      <label>
        Руководитель
        <select name="manager_id" defaultValue={String(current ?? "")}>
          <option value="">Без руководителя</option>
          {current != null && !users.some((u) => u.id === current) && (
            <option value={String(current)}>
              {String((row?.manager as Row)?.full_name ?? "Текущий руководитель")}
            </option>
          )}
          {users
            .filter((u) => u.id === current || u.is_active !== false)
            .map((u) => (
              <option
                key={String(u.id)}
                value={String(u.id)}
                disabled={
                  u.id !== current &&
                  Array.isArray(u.managed_department_ids) &&
                  u.managed_department_ids.some((id) => id !== row?.id)
                }
              >
                {name(u)}
              </option>
            ))}
        </select>
      </label>
      <label>
        Сотрудники · выбрано {users.filter(chosen).length}
        <input
          type="search"
          value={term}
          placeholder="Поиск по имени или почте"
          onChange={(e) => search(e.target.value)}
        />
      </label>
      <small>
        Выбор сотрудника из другого отдела переведёт его сюда. Если снять отметку, сотрудник останется без
        подразделения.
      </small>
      <div className="dept-list">
        {!visible.length && <p>Сотрудники не найдены</p>}
        {visible.map((u) => (
          <label key={String(u.id)} className="check">
            <input
              type="checkbox"
              checked={chosen(u)}
              onChange={(e) => set({ ...changes, [String(u.id)]: e.target.checked })}
            />
            <span>
              {name(u)}
              <small>
                {String(u.email)} ·{" "}
                {member(u)
                  ? "В этом отделе"
                  : String((u.department as Row)?.name ?? (department(u) ? "Другой отдел" : "Без отдела"))}
              </small>
            </span>
          </label>
        ))}
      </div>
      {users
        .filter((u) => chosen(u) !== member(u))
        .map((u) => (
          <input
            key={String(u.id)}
            type="hidden"
            name={chosen(u) ? "addMember" : "removeMember"}
            value={String(u.id)}
          />
        ))}
    </div>
  )
}
