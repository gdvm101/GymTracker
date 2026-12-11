# GymTracker

GymTracker — личный дневник силовых тренировок. Клиент на React, API на FastAPI, данные в PostgreSQL. Версия 0.3.0.

## Возможности

- Регистрация по e-mail, вход и выход, собственный профиль, личный кабинет и проверка связи с API.
- Справочник упражнений. Создание, просмотр и изменение программы с подходами, повторениями и порядком упражнений.

## Как запустить

В Linux или WSL нужны Python 3.12 с venv, PostgreSQL 16, GNU Make, Node.js 22.12 или новее и npm. Команды выполняются из корня репозитория.

1. Создайте роль PostgreSQL и две отдельные базы. На локальном сервере под Linux можно выполнить `sudo -u postgres createuser --pwprompt gymtracker`, затем `sudo -u postgres createdb -O gymtracker gymtracker` и `sudo -u postgres createdb -O gymtracker gymtracker_test`.
2. Выполните `make setup`. В `backend/.env` укажите адрес и пароль своей рабочей базы в `DATABASE_URL`, отдельной тестовой базы в `TEST_DATABASE_URL`. Оставьте `FEATURES=` и `AI_ENABLED=false`.
3. Выполните `make migrate` и `make seed`. При повторном запуске справочник сохраняет существующие записи.
4. В двух терминалах выполните `make backend` и `make frontend`. Откройте http://localhost:5173. Создайте аккаунт и войдите. Для действующего локального профиля подставьте его собственные данные подключения перед миграцией.

## Проверки

`make test` запускает pytest для сервера и Vitest для клиента. Для браузерных сценариев один раз выполните `backend/.venv/bin/python -m playwright install chromium firefox`, затем `make test-browser`. Сценарии запускают временную копию приложения и изолированные схемы в тестовой базе. Команда `make build` собирает клиент в `frontend/dist/`.

Создайте программу «Тренировка груди», добавьте «Жим гантелей», укажите 3 подхода по 10 повторений, сохраните и откройте программу снова.

[Требования](docs/02_Requirements.md) · [Архитектура](docs/01_Architecture.md) · [План проверок](docs/03_Test_Plan.md)
