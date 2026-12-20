import { useEffect, useRef, useState } from "react"
import { useMutation } from "@tanstack/react-query"
import { api, ApiError, adminChanged, useData, type S } from "../api/client"
import { Pixel, Burst } from "../components/Effects"
import { display, options, words, type Row } from "./model"
function TaskReward({ kind, row }: { kind: string; row: Row }) {
  const { data } = useData<{ daily_game_coin_limit: number; rewards?: Record<string, number> }>(
    "/admin/settings",
  )
  const rates = data?.rewards
  const route = kind === "route",
    blitz = kind === "blitz",
    special = kind === "other"
  const base = route ? rates?.route_step : blitz ? rates?.blitz_per_correct : rates?.question
  const extra = route ? rates?.route_completion_bonus : blitz ? rates?.blitz_all_correct_bonus : 0
  return (
    <label>
      {route
        ? "Коинов за каждую точку"
        : special
          ? "Коинов за всё спецзадание"
          : "Коинов за каждый верный ответ"}{" "}
      *
      <input
        type="number"
        name="reward_coins"
        required
        min={special ? 5 : 0}
        max={special ? 30 : 1000}
        defaultValue={String(row.reward_coins ?? 0)}
      />
      <small>
        {special
          ? "От 5 до 30 за все верные ответы."
          : "При значении 0 действует общая ставка" + (base == null ? "." : " (" + base + ").")}
        {!!extra && (route ? " За весь маршрут ещё +" : " За все верные ответы ещё +") + extra + "."}
        {!!rates?.daily_first_action && " За первое успешное действие дня +" + rates.daily_first_action + "."}
        {data?.daily_game_coin_limit != null && " Лимит за день — " + data.daily_game_coin_limit + "."}
      </small>
    </label>
  )
}
function Scene({ row }: { row: Row }) {
  const sceneData = row.presentation as S["Presentation"] | undefined
  const [object, setObject] = useState<string>(sceneData?.object_id ?? "card"),
    [effect, setEffect] = useState<string>(sceneData?.effect ?? "none"),
    [visible, show] = useState(sceneData?.show_avatar ?? true)

  return (
    <details className="game-card scene-settings">
      <summary>Оформление AR-сцены</summary>
      <div className="game-grid">
        <label>
          Тема
          <input name="theme" maxLength={100} defaultValue={sceneData?.theme} />
        </label>
        <label>
          Объект
          <select name="object_id" value={object} onChange={(e) => setObject(e.target.value)}>
            <option value="coin">Монета</option>
            <option value="card">Карточка</option>
            <option value="marker">Метка</option>
          </select>
        </label>
        <label>
          Эффект
          <select name="effect" value={effect} onChange={(e) => setEffect(e.target.value)}>
            <option value="sparkles">Искры</option>
            <option value="confetti">Конфетти</option>
            <option value="none">Без эффекта</option>
          </select>
        </label>
        <label className="check">
          <input
            type="checkbox"
            name="show_avatar"
            checked={visible}
            onChange={(e) => show(e.target.checked)}
          />
          Показывать аватар
        </label>
        <div className="preview-scene" aria-label="Предпросмотр AR-сцены">
          {visible && <img src="/avatars/1-idle.png" alt="Пример персонажа" />}
          <Pixel kind={object} />
          <Burst key={effect + object} effect={effect} />
        </div>
      </div>
    </details>
  )
}

type Question = { text: string; options: { text: string; is_correct: boolean }[] }
function blank(): Question {
  return {
    text: "",
    options: [
      { text: "", is_correct: false },
      { text: "", is_correct: false },
    ],
  }
}
function QuestionCard({
  question: q,
  index: i,
  change,
  remove,
}: {
  question: Question
  index: number
  change: (v: Question) => void
  remove?: () => void
}) {
  return (
    <section className="game-card question-card">
      <header>
        <h3>Вопрос {i + 1}</h3>
        {remove && (
          <button type="button" className="game-link" onClick={remove}>
            Удалить вопрос
          </button>
        )}
      </header>
      <textarea
        aria-label={"Текст вопроса " + (i + 1)}
        required
        name={"q" + i}
        placeholder="Введите вопрос"
        rows={2}
        value={q.text}
        onChange={(e) => change({ ...q, text: e.target.value })}
      />
      <p>Отметьте один правильный ответ кружком слева.</p>
      {q.options.map((o, j) => (
        <div className={"game-option" + (o.is_correct ? " correct" : "")} key={j}>
          <input
            type="radio"
            name={"right" + i}
            required
            aria-label={"Верный ответ " + (j + 1)}
            checked={o.is_correct}
            onChange={() =>
              change({ ...q, options: q.options.map((a, n) => ({ ...a, is_correct: j === n })) })
            }
          />
          <input
            type="text"
            name={"o" + i + "_" + j}
            aria-label={"Вариант " + (j + 1)}
            placeholder={"Вариант " + (j + 1)}
            required
            value={o.text}
            onChange={(e) =>
              change({
                ...q,
                options: q.options.map((a, n) => (n === j ? { ...a, text: e.target.value } : a)),
              })
            }
          />
          {o.is_correct && <small>✓ Верный</small>}
          {q.options.length > 2 && (
            <button
              type="button"
              aria-label={"Удалить вариант " + (j + 1)}
              onClick={() => change({ ...q, options: q.options.filter((_, n) => n !== j) })}
            >
              ×
            </button>
          )}
        </div>
      ))}
      {q.options.length < 10 && (
        <button
          className="game-link"
          type="button"
          onClick={() => change({ ...q, options: [...q.options, { text: "", is_correct: false }] })}
        >
          ＋ Добавить вариант
        </button>
      )}
    </section>
  )
}

export function GameForm({ row, close }: { row: Row; close: (message?: string) => void }) {
  const [kind, choose] = useState(String(row.task_type ?? "question"))
  const [questions, set] = useState<Question[]>(() => {
    const stored = (row.questions ?? []) as Question[]
    return stored.length
      ? stored.map((q) => ({
          text: q.text ?? "",
          options: (q.options ?? []).map((o) => ({ text: o.text ?? "", is_correct: !!o.is_correct })),
        }))
      : [blank()]
  })
  const [stages, update] = useState(() =>
    Array.from({ length: 3 }, (_, i) => {
      const stage =
        row.task_type === "route" ? (row.presentation as S["Presentation"])?.stages?.[i] : undefined
      return { hint: stage?.hint ?? "", instruction: stage?.instruction ?? "" }
    }),
  )
  const [deleting, confirm] = useState(false)
  const [sceneEdited, markScene] = useState(false)
  const [dirty, mark] = useState(false)
  const [leaving, leave] = useState(false)
  const footer = useRef<HTMLElement>(null)
  useEffect(() => {
    if (leaving) footer.current?.scrollIntoView({ block: "nearest" })
  }, [leaving])
  const root = useRef<HTMLFormElement>(null)
  useEffect(() => {
    root.current?.scrollIntoView({ block: "start" })
  }, [])
  const rule = row.repeat_rule as S["RepeatRuleIn"] | undefined
  const count = kind === "blitz" ? 3 : kind === "other" ? questions.length : kind === "route" ? 0 : 1
  const active = Array.from({ length: count }, (_, i) => questions[i] ?? blank())
  const hiddenQuestions = questions
    .slice(count)
    .some((q) => q.text.trim() || q.options.some((o) => o.text.trim()))
  const hiddenStages = kind !== "route" && stages.some((s) => s.hint.trim() || s.instruction.trim())
  const change = (list: Question[]) => {
    confirm(false)
    leave(false)
    set(list)
    mark(true)
  }
  const path = "/admin/tasks"
  const mutation = useMutation({
    mutationFn: async (f: FormData | null) => {
      if (!f) {
        await api(path + "/" + row.id, "DELETE")
        return "Игра удалена"
      }
      const str = (key: string) => String(f.get(key) ?? "").trim()
      if (!str("title")) throw Error("Укажите название игры.")
      const items = active.map((q, i) => {
        const answers = q.options.map((o) => ({ text: o.text.trim(), is_correct: o.is_correct }))
        if (
          !q.text.trim() ||
          answers.some((o) => !o.text) ||
          answers.filter((o) => o.is_correct).length !== 1
        )
          throw Error("Проверьте текст и правильный ответ в вопросе " + (i + 1) + ".")
        return { text: q.text.trim(), question_type: "single_choice", options: answers }
      })
      const steps =
        kind === "route"
          ? stages.map((s) => ({ hint: s.hint.trim(), instruction: s.instruction.trim() }))
          : []
      if (steps.some((s) => !s.hint || !s.instruction))
        throw Error("Заполните подсказки и инструкции для всех этапов.")
      const body = {
        title: str("title"),
        description: str("description") || null,
        reward_coins: Number(str("reward_coins")),
        task_type: kind,
        questions: items,
        presentation: {
          theme: str("theme") || str("title").slice(0, 100),
          object_id: str("object_id"),
          effect: str("effect"),
          show_avatar: f.has("show_avatar"),
          stages: steps,
        },
        repeat_rule:
          str("cooldown") || str("daily")
            ? {
                cooldown_days: Number(str("cooldown")),
                max_completions_per_day: Number(str("daily")) || null,
              }
            : null,
      }
      const id = row.id
      const patch: Row = {}
      if (id != null) {
        for (const key of ["title", "description", "reward_coins", "task_type"] as const) {
          if (body[key] !== (row[key] ?? null)) patch[key] = body[key]
        }
        const original = ((row.questions as Question[]) ?? []).map((q) => ({
          text: q.text.trim(),
          question_type: "single_choice",
          options: q.options.map((o) => ({ text: o.text.trim(), is_correct: !!o.is_correct })),
        }))
        if (kind !== row.task_type || JSON.stringify(items) !== JSON.stringify(original))
          patch.questions = items
        const initialSteps = (row.presentation as S["Presentation"] | undefined)?.stages ?? []
        const stepsChanged =
          kind === "route" &&
          steps.some(
            (step, i) =>
              step.hint !== initialSteps[i]?.hint || step.instruction !== initialSteps[i]?.instruction,
          )
        if (sceneEdited || stepsChanged || kind !== row.task_type) patch.presentation = body.presentation
        if (
          (rule?.cooldown_days ?? null) !== (body.repeat_rule?.cooldown_days ?? null) ||
          (rule?.max_completions_per_day ?? null) !== (body.repeat_rule?.max_completions_per_day ?? null)
        )
          patch.repeat_rule = body.repeat_rule
        if (!Object.keys(patch).length) return "Изменений нет"
      }
      const result = await api<Row>(
        id != null ? path + "/" + id : path,
        id != null ? "PATCH" : "POST",
        id != null ? patch : { ...body, lifecycle: "draft", is_active: false },
      )
      if (result?.reward_coins != null && result.reward_coins !== body.reward_coins)
        return "Сервер сохранил другую награду. Проверьте сумму в игре."
      return id ? "Игра сохранена" : "Черновик создан. Привяжите игру к точке и включите её."
    },
    onError: () => confirm(false),
    onSuccess: (message) => {
      adminChanged()
      close(message)
    },
  })
  function back() {
    if (deleting) {
      confirm(false)
      return
    }
    if (dirty) leave(true)
    else close()
  }
  return (
    <form
      ref={root}
      className="game-form"
      onChange={(e) => {
        if ((e.target as HTMLElement).closest(".scene-settings")) markScene(true)
        mark(true)
        leave(false)
        confirm(false)
      }}
      onSubmit={(e) => {
        e.preventDefault()
        if (!mutation.isPending && !deleting && !leaving) mutation.mutate(new FormData(e.currentTarget))
      }}
    >
      <fieldset disabled={mutation.isPending}>
        <header>
          <button type="button" className="game-link" onClick={back}>
            ‹ Все игры
          </button>
          <small>{row.id ? display(row.lifecycle) : "Черновик"}</small>
        </header>
        <section className="game-card game-title">
          <h2>{row.id ? "Редактирование игры" : "Новая игра"}</h2>
          <div className="game-grid">
            <label>
              Название игры
              <input
                name="title"
                placeholder="Например, знакомство с офисом"
                required
                maxLength={200}
                defaultValue={String(row.title ?? "")}
              />
            </label>
            <label>
              Формат
              <select name="task_type" value={kind} onChange={(e) => choose(e.target.value)}>
                {words(options.task_type).map((k) => (
                  <option key={k} value={k}>
                    {display(k)}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <p>
            {kind === "question"
              ? "Один вопрос с выбором одного правильного ответа."
              : kind === "blitz"
                ? "Три вопроса подряд. Для каждого отметьте правильный ответ."
                : kind === "route"
                  ? "Три этапа. Выберите точки и их порядок в разделе «Игровые точки»."
                  : "От 1 до 20 вопросов. Награда выдаётся за все верные ответы."}
          </p>
          {(hiddenQuestions || hiddenStages) && (
            <p role="alert">
              После сохранения в игру войдут только видимые {kind === "route" ? "этапы" : "вопросы"}. Чтобы
              вернуть скрытые данные, выберите прежний формат до сохранения.
            </p>
          )}
          <label>
            Описание
            <input
              name="description"
              placeholder="Коротко расскажите, что нужно сделать"
              defaultValue={String(row.description ?? "")}
            />
          </label>
        </section>
        {kind === "route"
          ? stages.map((s, i) => (
              <section className="game-card" key={i}>
                <h3>Этап {i + 1} из 3</h3>
                <label>
                  Подсказка
                  <input
                    required
                    maxLength={300}
                    value={s.hint}
                    placeholder="Где искать следующую точку?"
                    onChange={(e) =>
                      update(stages.map((v, n) => (n === i ? { ...v, hint: e.target.value } : v)))
                    }
                  />
                </label>
                <label>
                  Инструкция
                  <textarea
                    required
                    maxLength={500}
                    value={s.instruction}
                    placeholder="Что сделать на месте?"
                    onChange={(e) =>
                      update(stages.map((v, n) => (n === i ? { ...v, instruction: e.target.value } : v)))
                    }
                  />
                </label>
              </section>
            ))
          : active.map((q, i) => (
              <QuestionCard
                key={i}
                index={i}
                question={q}
                change={(v) => {
                  const list = Array.from(
                    { length: Math.max(count, questions.length) },
                    (_, j) => questions[j] ?? blank(),
                  )
                  list[i] = v
                  change(list)
                }}
                remove={
                  kind === "other" && count > 1
                    ? () => change(questions.filter((_, j) => i !== j))
                    : undefined
                }
              />
            ))}
        {kind === "other" && count < 20 && (
          <button className="btn" type="button" onClick={() => change([...questions, blank()])}>
            ＋ Добавить вопрос
          </button>
        )}
        <section className="game-card">
          <h3>Награда и повторы</h3>
          <TaskReward row={row} kind={kind} />
          <div className="game-grid">
            <label>
              Пауза между играми, дней
              <input
                type="number"
                step="any"
                min="0"
                max="3650"
                name="cooldown"
                placeholder="По общим правилам"
                defaultValue={rule?.cooldown_days}
              />
            </label>
            <label>
              Сколько раз можно пройти за день
              <input
                name="daily"
                type="number"
                min="1"
                defaultValue={rule?.max_completions_per_day ?? ""}
                placeholder="Без ограничения"
              />
            </label>
          </div>
        </section>
        <Scene row={row} />
        {mutation.error && (
          <p role="alert">
            {mutation.error instanceof ApiError && mutation.error.code === "TASK_IN_USE"
              ? mutation.variables === null
                ? "Эту игру уже выдавали сотрудникам. Сервер разрешает только отключить её в списке игр."
                : "Сервер запрещает эти изменения, потому что игру уже выдавали сотрудникам. Правки не сохранены. Копия не создана."
              : mutation.error.message}
          </p>
        )}
        <footer ref={footer}>
          {leaving ? (
            <>
              <b>Выйти без сохранения?</b>
              <button
                type="button"
                className="btn"
                onClick={() => {
                  confirm(false)
                  leave(false)
                }}
              >
                Остаться
              </button>
              <button type="button" className="btn btn-red" onClick={() => close()}>
                Выйти
              </button>
            </>
          ) : (
            <>
              {row.id != null && (
                <button
                  type="button"
                  className="game-link game-delete"
                  aria-pressed={deleting}
                  onClick={() => (deleting ? mutation.mutate(null) : confirm(true))}
                >
                  {deleting ? "Подтвердить" : "Удалить игру"}
                </button>
              )}
              <button type="button" className="btn" onClick={back}>
                Отмена
              </button>
              <button className="btn btn-red" type="submit" disabled={deleting}>
                {mutation.isPending && !deleting
                  ? "Сохранение…"
                  : row.id
                    ? "Сохранить"
                    : "Сохранить черновик"}
              </button>
            </>
          )}
        </footer>
      </fieldset>
    </form>
  )
}
