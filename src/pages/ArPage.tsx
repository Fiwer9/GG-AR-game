import { prose } from "../typography"
import { useState, useEffect, useRef } from "react"
import { Link, useLocation, useNavigate, useParams, useSearchParams } from "react-router-dom"
import { useMutation } from "@tanstack/react-query"
import { ApiError, api, pay, cache, useData, useMe, date, type S } from "../api/client"
import { Camera } from "../components/Camera"
import { Character } from "../components/Character"
import { Burst, Pixel } from "../components/Effects"
import { preloadPoses, type Look, type Pose } from "../character"
import { Loading } from "../components/Layout"
import { IconQr, IconCoin } from "../icons"

type Visit = { event: string; occurred_at: string; replayed: boolean; visit: S["OfficeVisitResponse"] }
type Assignment = S["AssignmentView"]
type Result = S["SubmitAnswerResponse"]
type Step = S["RouteStepResult"]
type Presentation = {
  theme?: string
  object_id?: string
  show_avatar?: boolean
  effect?: string
  stages?: { hint?: string; instruction?: string }[]
}
const modes: Record<string, string> = {
  question: "Вопрос",
  blitz: "Блиц",
  route: "Маршрут",
  other: "Особое задание",
}
const assignmentPath = (id: number) => "/game/assignments/" + id
function updateGame(a: Assignment) {
  const path = assignmentPath(a.id)
  cache.setQueryData([path], a)
  void cache.invalidateQueries({ predicate: (q) => q.queryKey[0] !== path })
}
function reward(value: { coins_awarded: number; bonus_awarded: number }) {
  return value.coins_awarded + value.bonus_awarded
}
function ObjectIcon({ kind, name }: { kind?: string; name: string }) {
  const item =
    kind ||
    (/кофе/i.test(name) ? "coffee" : /библиот/i.test(name) ? "book" : /отдых/i.test(name) ? "phones" : "coin")
  return <Pixel kind={item} />
}
function Frame({ title, back = "/" }: { title: string; back?: string }) {
  return (
    <header className="scene-top">
      <span>{title}</span>
      <Link to={back} aria-label="Закрыть">
        ×
      </Link>
    </header>
  )
}
class RouteCodeError extends Error {}
function scanErrorTitle(error: Error) {
  if (error instanceof RouteCodeError) return "Код распознан · этап не засчитан"
  if (error instanceof ApiError && ["INVALID_ROUTE_STEP", "INVALID_QR_CODE"].includes(error.code))
    return "Код распознан, но не подходит"
  return "Не удалось отметить точку"
}

export function ScanPage() {
  const { pointId } = useParams(),
    [search] = useSearchParams(),
    route = Number(search.get("route")),
    go = useNavigate()
  const reticle = useRef<HTMLDivElement>(null)
  const [hint, showHint] = useState(false)
  const scan = useMutation({
    mutationFn: async (qr_code: string) => {
      if (qr_code.startsWith("GGAR1.") && (route || pointId))
        throw new RouteCodeError("Это код посещения офиса. Наведите камеру на код игровой точки.")
      if (!route && qr_code.startsWith("GGAR1.")) return api<Visit>("/visits/scan", "POST", { qr_code })
      const res = await api<S["ScanResponse"]>(
        route ? "/game-routes/" + route + "/scan" : "/game-points/scan",
        "POST",
        { qr_code },
      )
      if (
        pointId &&
        !res.route_step &&
        res.assignment?.game_point &&
        String(res.assignment.game_point.id) !== pointId
      ) {
        void cache.invalidateQueries()
        throw Error("Отсканирована другая точка. Её задание доступно на главной.")
      }
      if (route && !res.route_step?.accepted) {
        if (res.assignment) updateGame(res.assignment)
        if (res.route_step?.already_completed)
          throw new RouteCodeError("Вы уже отметили эту точку. Отсканируйте код следующего этапа.")
        throw new RouteCodeError("Нужна другая точка маршрута. Проверьте название этапа.")
      }
      if (!res.assignment) {
        void cache.invalidateQueries({ queryKey: ["/game-points"] })
        throw Error("Сейчас для вас нет задания на этой точке. Попробуйте другую точку или вернитесь позже.")
      }
      return res
    },
    onSuccess: (r) => {
      if ("visit" in r) {
        void cache.invalidateQueries()
        return
      }
      if (!r.assignment) return
      updateGame(r.assignment)
      go("/ar/" + r.assignment.id, { replace: true, state: { step: r.route_step } })
    },
  })
  const searching = scan.isIdle
  useEffect(() => {
    if (!searching) return
    const timer = setTimeout(() => showHint(true), 7500)
    return () => clearTimeout(timer)
  }, [searching])
  function reset() {
    showHint(false)
    scan.reset()
  }
  const visit = scan.data && "visit" in scan.data ? scan.data : null
  const back = route ? "/ar/" + route : "/"
  return (
    <section className="camera scene scanner">
      <Frame title={route ? "Следующая точка" : "Сканирование QR"} back={back} />
      {(searching || !!route) && <Camera scan={searching ? scan.mutate : undefined} reticle={reticle} />}
      {searching && (
        <>
          <div className="reticle" ref={reticle}>
            <i />
          </div>
        </>
      )}
      <div className="scene-sheet" aria-live="polite">
        {searching ? (
          <>
            <h1>Наведите камеру на QR-код</h1>
            <p>
              {hint
                ? "Поместите один код целиком в рамку. Оставьте немного места по краям."
                : route
                  ? "Поместите код следующей точки в рамку."
                  : "Подойдёт код офиса или игровой точки."}
            </p>
          </>
        ) : scan.isPending ? (
          <h1>Проверяем код…</h1>
        ) : scan.error ? (
          <>
            <h1>{scanErrorTitle(scan.error)}</h1>
            <p role="alert">{scan.error.message}</p>
            <button className="btn btn-red" onClick={reset}>
              Сканировать снова
            </button>
          </>
        ) : visit ? (
          <>
            <h1>
              {visit.event === "entry" ? "Вход" : "Выход"}{" "}
              {visit.replayed ? "уже отмечен" : "зарегистрирован"}
            </h1>
            <p>
              {visit.visit.office.name} · {date(visit.occurred_at, visit.visit.office.timezone)}
            </p>
            <Link className="btn btn-red" to="/">
              На главную
            </Link>
          </>
        ) : null}
      </div>
    </section>
  )
}

function Reward({
  value,
  answer = false,
}: {
  answer?: boolean
  value: Pick<Result, "coins_awarded" | "bonus_awarded">
}) {
  return (
    <div className="scene-reward">
      <IconCoin />
      <strong>+{value.coins_awarded}</strong> {answer ? "за ответ" : "за задание"}
      {value.bonus_awarded > 0 && (
        <>
          <small>+{value.bonus_awarded} за первое успешное действие дня</small>
          <small>Всего начислено: {reward(value)} Альфа-коинов</small>
        </>
      )}
    </div>
  )
}
function Summary({ a }: { a: Assignment }) {
  const result = a.result
  const total = result ? reward(result) : 0
  return (
    <>
      <h1>
        {result?.status === "failed" || a.status === "failed" ? "Задание не выполнено" : "Задание завершено"}
      </h1>
      {!!a.questions?.length && (
        <p>
          Верных ответов: {a.questions.filter((q) => q.is_correct).length} из {a.questions.length}
        </p>
      )}
      {a.route && (
        <p>
          Пройдено точек: {a.route.completed_steps} из {a.route.total_steps}
        </p>
      )}
      {result && total > 0 ? <Reward value={result} /> : <p>Награда не начислена</p>}
      <Link className="btn btn-red" to="/">
        На главную
      </Link>
      <Link className="scene-link" to="/activity">
        История операций
      </Link>
    </>
  )
}

export function ArPage() {
  const id = Number(useParams().id),
    url = assignmentPath(id)
  const me = useMe().data!
  const look = me.ar_avatar as Look
  const location = useLocation()
  const [step, clearStep] = useState<Step | null>(location.state?.step ?? null)
  const query = useData<Assignment>(url)
  const [started, start] = useState(false),
    [active, live] = useState(false),
    [selection, select] = useState<{ id: number; option: number }>()
  const [feedback, show] = useState<{ question: S["QuestionView"]; result: Result; selected: number }>()
  const [found, find] = useState(false)
  const [expired, expire] = useState(false)
  const a = query.data
  useEffect(() => {
    preloadPoses(look)
  }, [look])
  useEffect(() => {
    if (!a?.expires_at || a.status === "completed") return
    const delay = Date.parse(a.expires_at) - Date.now()
    const timer = setTimeout(
      () => {
        expire(true)
        void cache.invalidateQueries({ queryKey: [url] })
      },
      Math.max(0, delay),
    )
    return () => clearTimeout(timer)
  }, [a?.expires_at, a?.status, url])
  const answer = useMutation({
    mutationFn: ({ question, selected }: { question: S["QuestionView"]; selected: number }) =>
      pay<Result>(
        me.id,
        url + "/answers",
        { question_id: question.id, option_id: selected },
        ":" + (question.attempts_remaining ?? 2),
      ),
    onSuccess: (result, { question, selected }) => {
      updateGame(result.assignment)
      show({ question, result, selected })
    },
    onError: async (_err, { question }) => {
      const refreshed = await query.refetch()
      if (
        refreshed.data?.questions?.some(
          (x) =>
            x.id === question.id &&
            (x.selected_option_id != null ||
              (x.attempts_remaining ?? 2) < (question.attempts_remaining ?? 2)),
        )
      ) {
        select(undefined)
        answer.reset()
      }
    },
  })
  if (!a)
    return (
      <div className="page">
        <Loading query={query} />
        <Link to="/">На главную</Link>
      </div>
    )
  const done = a.status === "completed" || a.status === "failed",
    ended = !done && (expired || a.status === "expired")
  const config = (a.task.presentation ?? {}) as Presentation
  const questions = a.questions ?? [],
    q = feedback?.question ?? questions.find((x) => x.selected_option_id == null)
  const choice = q && selection?.id === q.id ? selection.option : undefined
  function choose(option?: number) {
    select(q && option != null ? { id: q.id, option } : undefined)
  }
  const route = a.route,
    next = route?.next_point,
    info = config.stages?.[route?.completed_steps ?? 0]
  const point = a.game_point?.name || a.task.title
  const success = feedback
    ? feedback.result.is_correct
    : done
      ? a.result?.status !== "failed" && a.status !== "failed"
      : !!step?.accepted
  const pose: Pose = ended
    ? "wrong"
    : feedback || done
      ? success
        ? "correct"
        : "wrong"
      : route && started
        ? "search"
        : step?.accepted
          ? "correct"
          : "idle"
  const needsCamera = !ended
  const intro = !started && !done && !ended
  const unlocked = active
  const retry =
    feedback &&
    !done &&
    !feedback.result.is_correct &&
    (feedback.result.attempts_remaining ?? 1) > 0 &&
    questions.some((item) => item.id === feedback.question.id && item.selected_option_id == null)
  const canPlay = started && !done && needsCamera && unlocked
  const showObject = canPlay && !feedback && (!route || !found)
  function begin() {
    start(true)
    clearStep(null)
  }
  return (
    <section className={"camera scene " + (needsCamera ? "live-scene" : "studio-scene")}>
      {needsCamera && <Camera onActive={live} />}
      <Frame title={modes[a.task.type] || "Задание"} />
      <div className={"scene-stage" + (found ? " collected" : "")}>
        {config.show_avatar !== false && <Character look={look} pose={pose} />}
        {showObject &&
          (route ? (
            <button className="find-object" aria-label="Найти объект" onClick={() => find(true)}>
              <ObjectIcon kind={config.object_id || "marker"} name={point} />
            </button>
          ) : (
            <div className="scene-object">
              <ObjectIcon kind={config.object_id} name={point} />
            </div>
          ))}
        {success && !intro && <Burst effect={config.effect} />}
      </div>
      <div
        className="scene-sheet"
        key={ended ? "expired" : feedback ? "review" : done ? "result" : intro ? "intro" : (q?.id ?? "route")}
      >
        <Loading query={query} />
        {ended ? (
          <>
            <h1>Время задания истекло</h1>
            <p>Проверьте доступные точки на главной.</p>
            <Link to="/" className="btn btn-red">
              На главную
            </Link>
          </>
        ) : feedback ? (
          <section aria-live="polite" className="answer-review">
            <h1 className={success ? "success" : "failure"}>
              {success ? "✓ Верно!" : retry ? "Неверно, попробуйте ещё раз" : "× Неверно"}
            </h1>
            {feedback.question.options
              .filter(
                (o) => o.id === feedback.selected || (!retry && o.id === feedback.result.correct_option_id),
              )
              .map((o) => (
                <div
                  key={o.id}
                  className={"response " + (o.id === feedback.result.correct_option_id ? "correct" : "wrong")}
                >
                  {o.id === feedback.result.correct_option_id ? "✓ " : "× "}
                  {prose(o.text)}
                </div>
              ))}
            {retry ? (
              <p>Осталась одна попытка. За правильный ответ вы получите коины.</p>
            ) : feedback.result.already_submitted ? (
              <p>Ответ уже был принят</p>
            ) : reward(feedback.result) > 0 ? (
              <Reward answer value={feedback.result} />
            ) : (
              <p>Без начисления коинов</p>
            )}
            {feedback.result.daily_limit_reached && <p>Достигнут дневной лимит начислений</p>}
            <button
              className="btn btn-red"
              onClick={() => {
                choose(undefined)
                show(undefined)
                answer.reset()
              }}
            >
              {retry ? "Попробовать ещё раз" : done ? "Итоги задания" : "Следующий вопрос"}
            </button>
          </section>
        ) : done ? (
          <Summary a={a} />
        ) : intro ? (
          <>
            <small>{config.theme || point}</small>
            <h1>{prose(a.task.title)}</h1>
            <p>{prose(a.task.description) || "Для прохождения понадобится камера."}</p>
            {step && (
              <p role="status">
                {step.already_completed ? "Эта точка уже отмечена" : "Точка отмечена"} ·{" "}
                {route?.completed_steps} из {route?.total_steps}
                {step.coins_awarded > 0 && " · +" + step.coins_awarded + " за точку"}
                {step.bonus_awarded > 0 && " · +" + step.bonus_awarded + " бонус дня"}
              </p>
            )}
            {questions.some((x) => x.selected_option_id != null) && (
              <p>
                Сохранено ответов: {questions.filter((x) => x.selected_option_id != null).length} из{" "}
                {questions.length}
              </p>
            )}
            <button className="btn btn-red" onClick={() => begin()}>
              {a.status === "in_progress" ? "Продолжить" : "Начать с камерой"}
            </button>
          </>
        ) : !unlocked && !route ? (
          <h1>Подключаем камеру…</h1>
        ) : route && next ? (
          <>
            <small>
              Этап {route.completed_steps + 1} из {route.total_steps}
            </small>
            <ol className="route-steps">
              {route.points.map((p, i) => (
                <li
                  key={i}
                  aria-current={i === route.completed_steps ? "step" : undefined}
                  className={p.completed ? "finished" : ""}
                >
                  <b>{p.completed ? "✓" : i + 1}</b>
                  {p.name || "Точка " + (i + 1)}
                </li>
              ))}
            </ol>
            <h1>{prose(next.name)}</h1>
            <p>{[next.floor, next.zone_name].filter(Boolean).join(" · ")}</p>
            <Link className="btn btn-red" to={"/scan?route=" + a.id}>
              <IconQr /> Сканировать этап
            </Link>
            {found && (
              <p role="status">
                {[info?.hint, info?.instruction].filter(Boolean).join(" ") ||
                  "Подойдите к точке и отсканируйте её QR-код."}
              </p>
            )}
            <button className="btn btn-ghost" aria-expanded={found} onClick={() => find(!found)}>
              {found ? "Скрыть подсказку" : "Показать подсказку"}
            </button>
          </>
        ) : q ? (
          <>
            <small>
              Вопрос {questions.indexOf(q) + 1} из {questions.length}
              {q.attempts_remaining === 1 && " · Последняя попытка"}
            </small>
            <progress value={questions.indexOf(q) + 1} max={questions.length} />
            <h1>{prose(q.text)}</h1>
            <div className="scene-options">
              {q.options.map((o, i) => (
                <button
                  type="button"
                  className="response"
                  key={o.id}
                  disabled={answer.isPending}
                  aria-pressed={choice === o.id}
                  onClick={() => choose(o.id)}
                >
                  <b>{"АБВГДЕ"[i] ?? i + 1}</b>
                  {prose(o.text)}
                </button>
              ))}
            </div>
            {answer.error && <p role="alert">{answer.error.message}</p>}
            <button
              className="btn btn-red"
              disabled={choice == null || answer.isPending || query.isFetching || !!query.error}
              onClick={() => choice != null && answer.mutate({ question: q, selected: choice })}
            >
              {answer.isPending ? "Проверяем…" : answer.error ? "Повторить отправку" : "Ответить"}
            </button>
          </>
        ) : (
          <>
            <h1>Задание недоступно</h1>
            <button className="btn btn-ghost" onClick={() => void query.refetch()}>
              Проверить снова
            </button>
          </>
        )}
      </div>
    </section>
  )
}
