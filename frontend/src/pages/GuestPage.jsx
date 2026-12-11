import { Link } from "react-router-dom";

export default function GuestPage() {
  return <main className="container guest-main">
    <div className="hero">
      <section className="intro">
        <p className="subtitle">Простой дневник силовых тренировок</p>
        <h1>Ваши тренировки.<br /><span>Ваш прогресс.</span></h1>
        <p className="lead">Создавайте программы, сохраняйте подходы и повторения, следите за рабочим весом и историей занятий.</p>
        <div className="button-row">
          <Link className="button" to="/register">Создать аккаунт</Link>
          <Link className="button secondary" to="/login">У меня есть аккаунт</Link>
        </div>
      </section>
      <section className="how">
        <h2>Как это работает</h2>
        <ol><li>Составьте программу</li><li>Запишите тренировку</li><li>Откройте историю</li><li>Оцените прогресс</li></ol>
      </section>
    </div>
    <div className="feature-strip">
      <div><h2>Программы</h2><p>Упражнения и план подходов</p></div>
      <div><h2>Тренировки</h2><p>Рабочий вес и повторения</p></div>
      <div><h2>Статистика</h2><p>Динамика результатов</p></div>
    </div>
  </main>;
}
