import { useGoal, type Item } from "../useGoal"
import { Link } from "react-router-dom"

import { coins, feature, useData, useMe } from "../api/client"
import { Loading } from "./Layout"
export function Goal() {
  const { goal, change, error, pending } = useGoal()
  return (
    <section className="card goal">
      <header className="card-head split">
        <h2>Моя цель</h2>
        <Link to={goal?.startsWith("reward:") ? "/achievements" : "/shop"}>
          {goal ? "Изменить" : "Выбрать"} ›
        </Link>
      </header>
      {goal ? (
        <>
          <Target id={goal} />
          <button className="clear-goal" disabled={pending} onClick={() => change(null)}>
            Убрать цель
          </button>
        </>
      ) : (
        <p>Выберите награду в магазине, чтобы следить за накоплениями.</p>
      )}
      {error && <p role="alert">Не удалось обновить цель</p>}
    </section>
  )
}
function Target({ id }: { id: string }) {
  const query = useData<Item[]>(
    feature("merch") && id.startsWith("reward:") ? "/shop/achievements" : "/shop/items",
  )
  const balance = useMe().data!.wallet.balance
  const item = query.data?.find((i) => i.id === Number(id.split(":")[1]) && i.is_active)
  if (!query.data) return <Loading query={query} />
  if (!item) return <p>Награда больше не доступна. Выберите другую цель.</p>
  return (
    <>
      {item.image_url && <img src={item.image_url} alt="" />}
      <strong>{item.name}</strong>
      <p>
        {coins(balance)} / {coins(item.price)} коинов
      </p>
      <progress aria-label="Накоплено" max={Math.max(item.price, 1)} value={Math.min(balance, item.price)} />
      <p>
        {item.is_owned
          ? "Награда получена"
          : balance < item.price
            ? "Осталось накопить " + coins(item.price - balance) + " коинов"
            : item.can_purchase
              ? "Можно купить!"
              : "Коины накоплены. Проверьте условия открытия."}
      </p>
    </>
  )
}
