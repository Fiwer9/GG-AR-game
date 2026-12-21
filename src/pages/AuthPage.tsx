import { useState, type FormEvent } from "react"
import { Link, useLocation, useNavigate } from "react-router-dom"
import { api, save, type S } from "../api/client"
export function AuthPage({ change }: { change: boolean }) {
  const { pathname, search } = useLocation(),
    navigate = useNavigate()
  const register = !change && pathname === "/register"
  const forgot = !change && pathname === "/forgot-password",
    reset = !change && pathname === "/reset-password"
  const [pending, setPending] = useState(false),
    [error, setError] = useState(""),
    [show, toggle] = useState(false)
  const title = change
    ? "Смените временный пароль"
    : forgot
      ? "Восстановление доступа"
      : reset
        ? "Новый пароль"
        : register
          ? "Регистрация"
          : "Вход"
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (pending) return
    const body = Object.fromEntries(new FormData(e.currentTarget))
    if (register) {
      for (const key of ["first_name", "last_name", "email"]) body[key] = String(body[key]).trim()
      if (!body.first_name || !body.last_name) return setError("Укажите имя и фамилию.")
    }
    setPending(true)
    setError("")
    try {
      if (forgot) {
        await api("/auth/forgot-password", "POST", body)
        navigate("/reset-password", { replace: true })
        return
      }
      if (reset) {
        await api("/auth/reset-password", "POST", body)
        navigate("/auth", { replace: true })
        return
      }
      const token = await api<S["TokenResponse"]>(
        change ? "/auth/change-password" : register ? "/auth/register" : "/auth/login",
        "POST",
        body,
      )
      save(token)
      navigate("/", { replace: true })
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setPending(false)
    }
  }
  return (
    <main className="auth-screen">
      <form className="auth-card" onSubmit={submit}>
        <div className="brand">
          <img width="36" src="/design/brand.png" alt="" />
          AR Game
        </div>
        <h1>{title}</h1>
        {change && <p>Установите постоянный пароль для входа.</p>}
        {reset && <p>Введите код из письма и новый пароль.</p>}
        {register && (
          <>
            <label>
              Имя
              <input name="first_name" required maxLength={100} autoComplete="given-name" />
            </label>
            <label>
              Фамилия
              <input name="last_name" required maxLength={100} autoComplete="family-name" />
            </label>
          </>
        )}
        {!change && !reset && (
          <label>
            Почта
            <input required name="email" type="email" autoComplete="username" />
          </label>
        )}
        {reset && (
          <label>
            Код из письма
            <input name="token" required defaultValue={new URLSearchParams(search).get("token") || ""} />
          </label>
        )}
        {!forgot && !reset && (
          <div className="password-field">
            <label htmlFor="login-password">
              {change ? "Временный пароль" : register ? "Пароль, от 8 символов" : "Пароль"}
            </label>
            <div className="password-row">
              <input
                id="login-password"
                required
                type={show ? "text" : "password"}
                name={change ? "current_password" : "password"}
                minLength={register ? 8 : undefined}
                maxLength={register ? 128 : undefined}
                autoComplete={register ? "new-password" : "current-password"}
              />
              <button
                type="button"
                aria-label={show ? "Скрыть пароль" : "Показать пароль"}
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => toggle(!show)}
              >
                <svg
                  aria-hidden="true"
                  width="22"
                  height="22"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.9"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z" />
                  <circle cx="12" cy="12" r="3" />
                  {show && <path d="M3 3l18 18" />}
                </svg>
              </button>
            </div>
          </div>
        )}
        {(change || reset) && (
          <label>
            Новый пароль, от 8 символов
            <input
              name="new_password"
              type="password"
              autoComplete="new-password"
              required
              minLength={8}
              maxLength={128}
            />
          </label>
        )}
        {error && (
          <p role="alert" className="form-error">
            {error}
          </p>
        )}
        <button disabled={pending} className="btn btn-red auth-submit">
          {pending
            ? "Подождите…"
            : forgot
              ? "Получить код"
              : change || reset
                ? "Сохранить"
                : register
                  ? "Зарегистрироваться"
                  : "Войти"}
        </button>
        <p className="auth-switch">
          {change ? (
            <button type="button" className="btn" onClick={() => save(null)}>
              Выйти
            </button>
          ) : forgot || reset || register ? (
            <Link to="/auth">Вернуться ко входу</Link>
          ) : (
            <>
              <Link to="/register" className="btn register-link">
                Регистрация
              </Link>
              <Link to="/forgot-password">Забыли пароль?</Link>
            </>
          )}
        </p>
      </form>
    </main>
  )
}
