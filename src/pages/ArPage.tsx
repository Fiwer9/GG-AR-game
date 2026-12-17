import { useState } from "react"
import { Link } from "react-router-dom"
import {
  blitzQuestions,
  regularQuestion,
  routeStops,
  specialQuestion,
  type QuizQuestion,
} from "../data/mock"
import { IconCheck, IconQr } from "../icons"
import { useAppState } from "../context"

type ArMode = "question" | "blitz" | "special" | "route"

const titles: Record<ArMode, string> = {
  question: "Обычный вопрос",
  blitz: "Блиц",
  special: "Особый вопрос",
  route: "Маршрут по офису",
}

export function ArPage({ mode }: { mode: ArMode }) {
  return (
    <div className="page ar-page">
      <div className="ar-switch">
        {(
          [
            ["question", "/ar-question"],
            ["blitz", "/ar-blitz"],
            ["special", "/ar-special"],
            ["route", "/ar-route"],
          ] as const
        ).map(([id, to]) => (
          <Link key={id} to={to} className={id === mode ? "segment active" : "segment"}>
            {titles[id]}
          </Link>
        ))}
      </div>
      <div className="ar-phone">
        {mode === "route" ? <RouteGame /> : <Quiz key={mode} mode={mode} />}
      </div>
    </div>
  )
}

function Quiz({ mode }: { mode: Exclude<ArMode, "route"> }) {
  const questions = mode === "blitz" ? blitzQuestions : mode === "special" ? [specialQuestion] : [regularQuestion]
  const { addCoins, office } = useAppState()
  const [step, setStep] = useState(0)
  const [picked, setPicked] = useState<number | null>(null)
  const [score, setScore] = useState(0)
  const [done, setDone] = useState(false)
  const [seconds, setSeconds] = useState(mode === "blitz" ? 20 : 45)
  const [opened, setOpened] = useState(false)
  const question = questions[Math.min(step, questions.length - 1)]

  function tick() {
    setSeconds((current) => (current > 0 ? current - 1 : 0))
  }

  function choose(index: number) {
    if (picked !== null || done) return
    setPicked(index)
    const correct = index === question.correct
    if (correct) {
      setScore((value) => value + question.reward)
      addCoins(question.reward)
    }
  }

  function next() {
    if (step + 1 >= questions.length) {
      setDone(true)
      return
    }
    setStep((value) => value + 1)
    setPicked(null)
    setSeconds(mode === "blitz" ? 20 : 45)
  }

  if (!opened) {
    const intro =
      mode === "blitz"
        ? { title: "Блиц", text: "Ответь на 3 вопроса. На каждый даётся немного времени.", action: "Начать блиц" }
        : mode === "special"
          ? { title: "Особый вопрос", text: "Одна задача с повышенной наградой.", action: "Начать" }
          : { title: "Сканируйте QR-код", text: "Наведите камеру на QR-код у стеллажа.", action: "Сканировать тестовый QR" }
    return (
      <section className="ar-sheet">
        <header className="ar-head">
          <Link to="/" aria-label="Назад">
            ‹
          </Link>
          <span>AR · {mode === "question" ? "Сканер" : titles[mode]}</span>
        </header>
        <div className="qr-frame" aria-hidden="true">
          <span />
        </div>
        <h1>{intro.title}</h1>
        <p>{intro.text}</p>
        {office !== "in" ? <p className="wheel-alert">Вне офиса это демо: камеры нет, награда фиктивная.</p> : null}
        <button className="btn btn-red" type="button" onClick={() => setOpened(true)}>
          {intro.action}
        </button>
      </section>
    )
  }

  return (
    <section className="card ar-card">
      <header className="ar-head">
        <div>
          <p>AR</p>
          <h1>{titles[mode]}</h1>
        </div>
        <button className="timer" type="button" onClick={tick}>
          00:{String(seconds).padStart(2, "0")}
        </button>
      </header>
      {done ? (
        <div className="ar-result">
          <h2>Готово</h2>
          <p>
            Начислено {score} Альфа-коинов. Камера и проверка QR появятся вместе с бэкендом.
          </p>
          <Link className="btn btn-red" to="/">
            На главную
          </Link>
        </div>
      ) : (
        <QuestionBody question={question} picked={picked} onChoose={choose} onNext={next} />
      )}
      <p className="scan-hint">
        <IconQr /> Сканируйте QR-код на наклейке точки, когда будете на месте.
      </p>
    </section>
  )
}

function QuestionBody({
  question,
  picked,
  onChoose,
  onNext,
}: {
  question: QuizQuestion
  picked: number | null
  onChoose: (index: number) => void
  onNext: () => void
}) {
  return (
    <div>
      <h2>{question.prompt}</h2>
      <div className="answers">
        {question.answers.map((answer, index) => {
          const state = picked === null ? "" : index === question.correct ? "right" : index === picked ? "wrong" : ""
          return (
            <button key={answer} className={`answer ${state}`} type="button" onClick={() => onChoose(index)}>
              {answer}
            </button>
          )
        })}
      </div>
      {picked !== null ? (
        <button className="btn btn-red" type="button" onClick={onNext}>
          Дальше
        </button>
      ) : null}
    </div>
  )
}

function RouteGame() {
  const { addCoins } = useAppState()
  const [started, setStarted] = useState(false)
  const [done, setDone] = useState<string[]>([])
  const [rewarded, setRewarded] = useState(false)
  const finished = done.length === routeStops.length

  function toggle(id: string, reward: number) {
    if (!started || done.includes(id)) return
    setDone((current) => [...current, id])
    addCoins(reward)
  }

  if (!started) {
    return (
      <section className="ar-sheet">
        <header className="ar-head">
          <Link to="/" aria-label="Назад">
            ‹
          </Link>
          <span>0 из {routeStops.length}</span>
        </header>
        <div className="route-art" aria-hidden="true">
          <b>А</b>
          <i />
          <i />
        </div>
        <h1>Маршрут по офису</h1>
        <p>Найди три точки по подсказкам.</p>
        <button className="btn btn-red" type="button" onClick={() => setStarted(true)}>
          Начать маршрут
        </button>
      </section>
    )
  }

  return (
    <section className="card ar-card">
      <header className="ar-head">
        <div>
          <p>AR</p>
          <h1>Маршрут по офису</h1>
        </div>
        <span>
          {done.length} из {routeStops.length}
        </span>
      </header>
      <p>Отметка сейчас фиктивная: на месте её заменит сканирование QR.</p>
      <ol className="route-list">
        {routeStops.map((stop, index) => {
          const complete = done.includes(stop.id)
          const open = started && (index === 0 || done.includes(routeStops[index - 1].id))
          return (
            <li key={stop.id} className={complete ? "done" : ""}>
              <span>{complete ? <IconCheck /> : index + 1}</span>
              <div>
                <strong>{stop.title}</strong>
                <p>
                  {stop.place} · +{stop.reward}
                </p>
              </div>
              <button className="btn btn-red" type="button" disabled={!open || complete} onClick={() => toggle(stop.id, stop.reward)}>
                {complete ? "Готово" : "Я на месте"}
              </button>
            </li>
          )
        })}
      </ol>
      {finished ? (
        <button
          className="btn btn-green"
          type="button"
          disabled={rewarded}
          onClick={() => {
            addCoins(10)
            setRewarded(true)
          }}
        >
          {rewarded ? "Бонус за маршрут получен" : "Забрать бонус +10"}
        </button>
      ) : null}
      <Link className="text-link" to="/">
        Вернуться на главную
      </Link>
    </section>
  )
}
