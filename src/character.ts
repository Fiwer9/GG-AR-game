import type { S } from "./api/client"
export type Look = S["Avatar"]
export type Pose = "idle" | "search" | "correct" | "wrong"
// Экспорт отсортирован по типу, затем по лицу и комплекту одежды.
export function portrait(look: Look, pose: Pose = "idle") {
  const index = (look.character === "female" ? 4 : 0) + (look.face - 1) * 2 + look.outfit
  return "/avatars/" + index + "-" + pose + ".png"
}
export function preloadPoses(look: Look) {
  for (const pose of ["idle", "search", "correct", "wrong"] as const) {
    const image = new Image()
    image.src = portrait(look, pose)
  }
}
