import type { CSSProperties } from "react"

export function Burst({ effect = "sparkles" }: { effect?: string }) {
  if (effect === "none") return null
  return (
    <div aria-hidden="true" className={"burst " + (effect === "confetti" ? "confetti" : "sparkles")}>
      {Array.from({ length: 20 }, (_, i) => (
        <i
          key={i}
          style={
            {
              "--angle": i * 18 + "deg",
              "--delay": (i % 4) * 70 + "ms",
              "--reach": 70 + (i % 5) * 15 + "px",
              "--tint": ["#ffca28", "#ff493d", "#71efbb", "#fff", "#ac98ff"][i % 5],
            } as CSSProperties
          }
        />
      ))}
    </div>
  )
}
const objects = {
  coin: [
    "..yyyyy..",
    ".ywwyyyo.",
    "ywyydyyyo",
    "ywydydyyo",
    "yyydddyyo",
    "yyydydyyo",
    "oyyyyyyyo",
    ".oyyyyyo.",
    "..ooooo..",
  ],
  marker: [
    "..rrrrr..",
    ".rrrrrrr.",
    "rrrwwwrrr",
    "rrrwwwrrr",
    "rrrwwwrrr",
    ".rrrrrrr.",
    "..rrrrr..",
    "...rrr...",
    "....r....",
  ],
  card: [
    ".........",
    "bbbbbbbbb",
    "bwwwwwwwb",
    "bwbbbbwwb",
    "bwwwwwwwb",
    "bwbbwwwwb",
    "bwwwwwwwb",
    "bbbbbbbbb",
    ".........",
  ],
  coffee: [
    "..w.w....",
    "...w.w...",
    ".........",
    "wwwwwww..",
    "wddddwww.",
    "wrrrrwww.",
    "wrrrrw...",
    ".wwww....",
    "oooooooo.",
  ],
  book: [
    ".........",
    "wwww.wwww",
    "wbbwbwbbw",
    "wwwwbwwww",
    "wbbwbwbbw",
    "wwwwbwwww",
    "bbbbbbbbb",
    "....b....",
    ".........",
  ],
  phones: [
    "..bbbbb..",
    ".bb...bb.",
    "bb.....bb",
    "b.......b",
    "brr...rrb",
    "brr...rrb",
    "brr...rrb",
    ".rr...rr.",
    ".........",
  ],
}
const colors: Record<string, string> = {
  b: "#7771f9",
  r: "#fa392b",
  o: "#ed8711",
  w: "#ffffff",
  y: "#ffca32",
  d: "#8f4412",
}
export function Pixel({ kind }: { kind: string }) {
  const rows = Object.hasOwn(objects, kind) ? objects[kind as keyof typeof objects] : objects.coin
  return (
    <svg className="pixel" viewBox="0 0 9 9" shapeRendering="crispEdges" aria-hidden="true">
      {rows.map((row, y) =>
        [...row].map(
          (c, x) => c !== "." && <rect key={x + 9 * y} x={x} y={y} width="1" height="1" fill={colors[c]} />,
        ),
      )}
    </svg>
  )
}
