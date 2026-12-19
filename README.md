# Booking Hotels

Тема №8: **Бронирование отелей**. Бронирование отелей для туристов.

| | |
| --- | --- |
| Главная сущность | Номер: номер комнаты, тип, цена за ночь /api/rooms |
| Связанная сущность (1:N) | Бронь: гость, дата заезда, дата выезда /api/rooms/{id}/bookings |
| Фишка | Брони одного номера не могут пересекаться по датам |
| Стек | Python, Flask, SQLAlchemy, Alembic, SQLite, HTML, CSS, JavaScript |

## Как запустить

```bash
git clone https://github.com/ERENAF/Booking-Hotels-WebProject-Simonenko-Egor.git
cd Booking-Hotels-WebProject-Simonenko-Egor

python -m venv venv

source venv/bin/activate
# .\venv\Scripts\Activate.ps1    # Windows PowerShell

pip install -r requirements.txt

cp .env.example .env
# copy .env.example .env          # Windows cmd
# Copy-Item .env.example .env     # Windows PowerShell
```

Настроить переменные окружения в `.env`, указать секретные ключи
`JWT_SECRET` и `SESSION_SECRET`.

```bash
flask --app run db upgrade

python run.py

```

Сервис работает на `http://localhost:8000`.
Веб-интерфейс доступен по адресу `http://localhost:8000/`,
Swagger UI — `http://localhost:8000/docs`.

Запросы для демонстрации лежат в `requests.http`.

## Эндпоинты

| Метод | Путь | Что делает | Ответ |
| --- | --- | --- | --- |
| GET | `/health` | Проверка, что сервис жив | 200 |
| GET | `/api/rooms/stats` | Загрузка номеров по месяцам | 200 |
| POST | `/api/rooms` | Создать номер | 201; 400; 401; 403 |
| GET | `/api/rooms` | Список номеров | 200; 400 |
| GET | `/api/rooms/{id}` | Получить номер | 200; 404 |
| PATCH | `/api/rooms/{id}` | Изменить номер | 200; 400; 401; 403; 404 |
| DELETE | `/api/rooms/{id}` | Удалить номер | 204; 401; 403; 404 |
| POST | `/api/rooms/{id}/bookings` | Создать бронь | 201; 400; 401; 403; 404; 409 |
| GET | `/api/rooms/{id}/bookings` | Список броней номера | 200; 404 |
| GET | `/api/bookings/{id}` | Получить бронь | 200; 404 |
| PATCH | `/api/bookings/{id}` | Изменить бронь | 200; 400; 401; 403; 404; 409 |
| DELETE | `/api/bookings/{id}` | Удалить бронь | 204; 401; 403; 404 |
| POST | `/auth/register` | Регистрация пользователя | 201; 400; 409 |
| GET | `/auth/me` | Текущий пользователь | 200; 401 |
| POST | `/auth/login` | Получить JWT-токен | 200; 400; 401; 429 |
| POST | `/auth/session` | Вход через cookie | 200; 400; 401; 403; 429 |
| GET | `/auth/session` | Получить текущую сессию | 200; 401 |
| DELETE | `/auth/session` | Выход из аккаунта | 204; 401; 403 |

Чтение записей доступно всем. Создание, изменение и удаление
доступны авторизованным пользователям в соответствии с их правами.

## ER-диаграмма

```mermaid
erDiagram
    users ||--o{ rooms : "владеет"
    users ||--o{ bookings : "владеет"
    rooms ||--o{ bookings : "имеет"

    users {
        int id PK
        varchar username UK
        varchar password_hash
        varchar role
    }

    rooms {
        int id PK
        varchar room_number
        varchar room_type
        float price_per_night
        int owner_id FK
    }

    bookings {
        int id PK
        int room_id FK
        varchar guest_name
        date check_in
        date check_out
        int owner_id FK
    }
```

## Индекс и EXPLAIN

Частый запрос — список броней комнаты:
`SELECT * FROM bookings WHERE room_id = ?`.

На `bookings.room_id` создан индекс (в модели `index=True`,
в миграции — `op.create_index`).

```
$ EXPLAIN QUERY PLAN SELECT * FROM bookings WHERE room_id = 5;
SEARCH bookings USING INDEX ix_bookings_room_id (room_id=?)
```

`SEARCH ... USING INDEX` означает, что SQLite использует индекс
`ix_bookings_room_id`, а не полное сканирование таблицы
(`SCAN bookings`).

## Интерфейс

Веб-интерфейс позволяет просматривать, создавать, редактировать
и удалять номера, а также работать с бронированиями.

Авторизация реализована через cookie с HttpOnly и SameSite=Lax.
Реализованы CSRF-защита, безопасный вывод данных через textContent,
заголовки CSP и X-Content-Type-Options: nosniff.

![Интерфейс](docs/image.png)
