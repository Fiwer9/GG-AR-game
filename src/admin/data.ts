import { api } from "../api/client"
import type { Row } from "./model"
export function records(data?: Row | Row[]): Row[] {
  if (!data) return []
  if (Array.isArray(data)) return data
  for (const k of ["items", "days", "visits", "workdays", "daily"]) if (Array.isArray(data[k])) return data[k]
  return [data]
}

export function gameChanges(f: FormData) {
  const changes: ((id: number) => Promise<unknown>)[] = []
  const linked = f.getAll("linked"),
    games = f.getAll("game")
  for (const id of new Set([...linked, ...games])) {
    const url = "/admin/tasks/" + id + "/game-points"
    if (!games.includes(id)) changes.push((point) => api(url + "/" + point, "DELETE"))
    else if (!linked.includes(id)) changes.push((point) => api(url, "POST", { game_point_ids: [point] }))
  }
  for (const [key, value] of f) {
    if (!key.startsWith("order")) continue
    const id = key.slice(5),
      chosen = f.getAll("route").includes(id)
    if (!chosen && !String(value).split(",").includes("here")) continue
    const steps = f.getAll("step" + id).map(String)
    if (steps.join(",") === value && chosen) continue
    if (steps.includes("") || new Set(steps).size !== 3 || steps.includes("here") !== chosen)
      throw Error(
        "Для маршрута выберите три разные точки. Чтобы снять отметку, замените текущую точку другой.",
      )
    changes.push((point) =>
      api("/admin/tasks/" + id + "/route-points", "PUT", {
        game_point_ids: steps.map((s) => (s === "here" ? point : Number(s))),
      }),
    )
  }
  return changes
}

export function membershipChanges(f: FormData) {
  if (f.has("directory-unavailable")) throw Error("Дождитесь загрузки списка сотрудников.")
  return ["addMember", "removeMember"].flatMap((key) =>
    f.getAll(key).map(
      (id) => (departmentId: number) =>
        api("/admin/users/" + id, "PATCH", {
          department_id: key === "addMember" ? departmentId : null,
          reason: key === "addMember" ? "Назначение в подразделение" : "Исключение из подразделения",
        }),
    ),
  )
}
