import { useState } from "react"

import { formatCoins, wheelAttemptsTotal, wheelCost, wheelHistory, wheelPrizes, type WheelPrize } from "../data/mock"
import { IconCoin, IconWheel } from "../icons"
import { useAppState } from "../context"
import { SectionHead, ShopTabs } from "./ShopPage"

type WheelMode = "play" | "after" | "broke" | "away"

function pickPrize() {
  const roll = Math.random() * 100
  let cursor = 0
  for (const prize of wheelPrizes) {
    cursor += prize.chance
    if (roll <= cursor) return prize
  }
  return wheelPrizes[0]
}

export function WheelPage({ mode }: { mode: WheelMode }) {
  const { balance, office, attemptsLeft, spinsUsed, spendAttempt, refundSpin, addCoins } = useAppState()
  const forcedAway = mode === "away" || office !== "in"
  const forcedBroke = mode === "broke"
  const previewShift = mode === "after" ? 1 : 0
  const shownBalance = forcedBroke ? Math.min(balance, 30) : Math.max(0, balance - previewShift * wheelCost)
  const shownAttempts = Math.max(0, attemptsLeft - previewShift)
  const shownCost = wheelCost + (spinsUsed + previewShift) * 30
  const [rotation, setRotation] = useState(0)
  const [spinning, setSpinning] = useState(false)
  const [result, setResult] = useState<WheelPrize | null>(null)
  const [claimed, setClaimed] = useState(mode === "after")
  const [notice, setNotice] = useState("")
  const [paidCost, setPaidCost] = useState(0)

  const canSpin = (mode === "play" || mode === "after") && (!result || claimed) && !forcedAway && !spinning && shownAttempts > 0 && shownBalance >= shownCost

  function spin() {
    if (!canSpin) {
      if (forcedAway) setNotice("Колесо доступно только в офисе.")
      else if (forcedBroke || balance < shownCost) setNotice("Не хватает Альфа-коинов на попытку.")
      else if (shownAttempts <= 0) setNotice("На сегодня попытки закончились.")
      else setNotice("Это экран состояния. Крутить можно на вкладке «Крутить».")
      return
    }
    const prize = pickPrize()
    const mid = prize.start + prize.span / 2
    const target = (360 - mid) % 360
    setSpinning(true)
    setNotice("")
    setResult(null)
    setClaimed(false)
    const costNow = shownCost
    setPaidCost(costNow)
    spendAttempt()
    addCoins(-costNow)
    setRotation((current) => {
      const currentMod = ((current % 360) + 360) % 360
      let delta = target - currentMod
      if (delta <= 0) delta += 360
      return current + delta + 360 * 6
    })
    window.setTimeout(() => {
      setSpinning(false)
      setResult(prize)
    }, 4200)
  }

  function claim() {
    if (!result || claimed) return
    if (result.kind === "retry") {
      addCoins(paidCost)
      refundSpin()
    } else if (result.coins > 0) addCoins(result.coins)
    setClaimed(true)
  }

  return (
    <div className="page">
      <SectionHead displayBalance={shownBalance} away={forcedAway} title="Магазин" subtitle="Обменивайте Альфа-коины на награды" />
      <ShopTabs current="wheel" />
      <div className="wheel-layout">
        <section className="card wheel-stage">
          <div className="wheel-wrap" style={{ opacity: forcedAway || shownBalance < shownCost ? 0.4 : 1 }}>
            <img className="wheel-disc" src="/wheel/disc.svg" alt="" style={{ transform: `rotate(${rotation}deg)` }} />
            <svg className="wheel-pointer" viewBox="0 0 900 900" aria-hidden="true">
              <path d="M419.5 28.5 L480.5 28.5 L453.3 90 L446.7 90 Z" fill="#141b2d" />
              <circle cx="450" cy="50.5" r="9" fill="#ffffff" />
              <rect x="446.7" y="88" width="6.6" height="276" fill="#141b2d" />
            </svg>
          </div>
        </section>
        <aside className="wheel-info">
        <section className="card wheel-panel">
          <p>Ваш баланс</p>
          <strong className="wheel-balance">
            <IconCoin /> {formatCoins(shownBalance)}
          </strong>
          <ul className="wheel-facts">
            <li>
              <span>Стоимость следующей попытки</span>
              <b><IconCoin /> {formatCoins(shownCost)}</b>
            </li>
            <li>
              <span>Осталось попыток сегодня</span>
              <b>
                {shownAttempts} из {wheelAttemptsTotal}
              </b>
            </li>
          </ul>
          <div className="attempts">{Array.from({ length: wheelAttemptsTotal }, (_, i) => <span key={i} className={i < shownAttempts ? "left" : ""} />)}</div>
          <p className="wheel-tip">Стоимость растёт с каждой попыткой. Обновление в начале недели.</p>
          <button disabled={!canSpin} className={canSpin ? "btn btn-red wheel-spin" : "btn btn-muted wheel-spin"} type="button" onClick={spin}>
            <IconWheel /> Крутить за {shownCost}
          </button>
          {notice ? <p className="form-error">{notice}</p> : null}
          {result ? (
            <div className="wheel-result">
              <strong>{result.kind === "retry" ? "Выпал повтор" : `Выпало: ${result.label}`}</strong>
              <p>
                {result.kind === "retry"
                  ? claimed
                    ? "Попытка и коины за спин возвращены."
                    : "Повтор возвращает стоимость попытки и одну попытку."
                  : claimed
                    ? "Приз уже на балансе."
                    : "Заберите приз, он добавится к балансу."}
              </p>
              <button className="btn btn-red" type="button" onClick={claim} disabled={claimed}>
                {claimed ? "Приз получен" : result.kind === "retry" ? "Вернуть попытку" : "Забрать"}
              </button>
            </div>
          ) : null}
        </section>
        {forcedAway ? <p className="wheel-alert away">Колесо доступно только в офисе. Отметьте посещение в офисе, чтобы получить доступ.</p>
          : shownBalance < shownCost ? <p className="wheel-alert">Недостаточно Альфа-коинов. Выполните задания, чтобы пополнить баланс.</p> : null}
        <section className="card wheel-details">
          <h2>Примерные шансы</h2>
          <ul className="chance-list">
            {wheelPrizes.map((prize) => (
              <li key={prize.id}>
                <span>{prize.label}</span>
                <b>{prize.chance}%</b>
              </li>
            ))}
          </ul>
          <p>Мелкий приз — цифровой предмет или небольшой мерч.</p>
          <h2>Последние выигрыши</h2>
          <ul className="chance-list">
            {wheelHistory.map((row) => (
              <li key={row.id}>
                <span>
                  {row.when}
                </span>
                <b>{row.prize}</b>
              </li>
            ))}
          </ul>
        </section>
        </aside>
      </div>
    </div>
  )
}
