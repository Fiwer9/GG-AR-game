import { useState, type FormEvent } from "react"
import { Link, useNavigate } from "react-router-dom"

export function AuthPage({ mode }: { mode: "register" | "login" }) {
  const navigate = useNavigate()
  const [email, setEmail] = useState("")
  const [name, setName] = useState("")
  const [password, setPassword] = useState("")
  const [show, setShow] = useState(false)
  const [error, setError] = useState("")

  function submit(event: FormEvent) {
    event.preventDefault()
    if (!email.includes("@") || !email.split("@")[1]?.includes(".")) {
      setError("Введите почту в формате name@example.com.")
      return
    }
    if (mode === "register" && name.trim().length < 5) {
      setError("Укажите имя и фамилию.")
      return
    }
    if (password.length < 6) {
      setError("Пароль должен быть не короче 6 символов.")
      return
    }
    setError("")
    navigate(mode === "register" ? "/create-avatar" : "/")
  }

  return (
    <main className="auth-screen">
      <form className="auth-card" onSubmit={submit}>
        <div className="brand auth-brand">
          <span className="brand-mark">A</span>
          <span>AR Game</span>
        </div>
        <h1>{mode === "register" ? "Регистрация" : "Вход"}</h1>
        <p>{mode === "register" ? "Создайте аккаунт, чтобы играть и получать призы." : "Войдите, чтобы играть и получать призы."}</p>
        <label>
          Почта
          <input
            type="email"
            placeholder="name@example.com"
            value={email}
            autoComplete="username"
            onChange={(event) => setEmail(event.target.value)}
          />
        </label>
        {mode === "register" ? (
          <label>
            ФИО
            <input
              placeholder="Иванов Иван Иванович"
              value={name}
              autoComplete="name"
              onChange={(event) => setName(event.target.value)}
            />
          </label>
        ) : null}
        <label>
          Пароль
          <span className="password-row">
            <input
              type={show ? "text" : "password"}
              placeholder="Введите пароль"
              value={password}
              autoComplete={mode === "register" ? "new-password" : "current-password"}
              onChange={(event) => setPassword(event.target.value)}
            />
            <button type="button" onClick={() => setShow((value) => !value)}>
              {show ? "Скрыть" : "Показать"}
            </button>
          </span>
        </label>
        {error ? <p className="form-error">{error}</p> : null}
        <button className="btn btn-red auth-submit" type="submit">
          {mode === "register" ? "Зарегистрироваться" : "Войти"}
        </button>
        {mode === "register" ? (
          <p className="auth-switch">
            Уже есть аккаунт? <Link to="/auth-2">Войти</Link>
          </p>
        ) : (
          <p className="auth-switch">
            Нет аккаунта? <Link to="/auth">Зарегистрироваться</Link>
          </p>
        )}
      </form>
    </main>
  )
}
