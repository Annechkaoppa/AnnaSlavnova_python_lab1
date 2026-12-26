# Лабораторная работа «Три бизнеса, один релиз»

## Вариант 1. «Последняя коробка»

REST API для резервирования настольных игр с самовывозом в магазине «Третий ход».

Приложение позволяет:

- создавать резервы на доступные товары;
- отменять активные резервы и возвращать товар в остаток;
- просматривать текущие доступные остатки и список активных резервов;
- проверять существование артикула, корректность количества и уникальность ID;
- предотвращать резервирование товара сверх доступного остатка.

---

## Требования

Для работы проекта требуется **Python 3.12**.

Начальная конфигурация находится в файле `examples/config.json`:

```json
{
  "stock": {
    "A": 5
  }
}
```

---

## Установка и запуск

### Windows (CMD)

1. Клонировать репозиторий:
   ```cmd
   git clone https://github.com/<ваш-логин>/python_project.git
   cd python_project
   ```

2. Создать виртуальное окружение:
   ```cmd
   python -m venv .venv
   ```

3. Активировать виртуальное окружение:
   ```cmd
   .venv\Scripts\activate.bat
   ```

4. Установить зависимости:
   ```cmd
   pip install -r requirements-dev.txt
   ```

5. Запустить приложение:
   ```cmd
   python -m uvicorn app:app
   ```

### Linux / macOS

1. Клонировать репозиторий:
   ```bash
   git clone https://github.com/<ваш-логин>/python_project.git
   cd python_project
   ```

2. Создать виртуальное окружение:
   ```bash
   python3 -m venv .venv
   ```

3. Активировать виртуальное окружение:
   ```bash
   source .venv/bin/activate
   ```

4. Установить зависимости:
   ```bash
   pip install -r requirements-dev.txt
   ```

5. Запустить приложение:
   ```bash
   python -m uvicorn app:app
   ```

После запуска API доступно по адресу: `http://127.0.0.1:8000`  
Интерактивная документация Swagger: `http://127.0.0.1:8000/docs`

---

## Альтернативный файл конфигурации

По умолчанию приложение читает `examples/config.json`.  
Для использования другого файла можно задать переменную окружения `APP_CONFIG`.

**Windows (CMD):**
```cmd
set APP_CONFIG=examples\custom_config.json
python -m uvicorn app:app
```

**Linux / macOS:**
```bash
APP_CONFIG=examples/custom_config.json python -m uvicorn app:app
```

В альтернативном файле должен находиться JSON с начальными остатками товаров по артикулам.

---

## HTTP API

### 1. Создание резерва

**Запрос:**
```http
POST /reservations
Content-Type: application/json

{
  "id": "r1",
  "sku": "A",
  "quantity": 5
}
```

**Ответ (`201 Created`):**
```json
{
  "id": "r1"
}
```

### 2. Просмотр остатков и активных резервов

**Запрос:**
```http
GET /state
```

**Ответ (`200 OK`):**
```json
{
  "available": {
    "A": 0
  },
  "active_ids": [
    "r1"
  ]
}
```
ID активных резервов возвращаются в отсортированном порядке.

### 3. Отмена резерва

**Запрос:**
```http
DELETE /reservations/r1
```

**Ответ (`204 No Content`):**  
Тело ответа отсутствует.

### 4. Пример ошибки

Если доступного остатка не хватает для выполнения резерва, сервис возвращает статус `409 Conflict`:
```json
{
  "detail": "insufficient_stock"
}
```

---

## Полный контрольный сценарий

Сценарий проверяет блокировку при нехватке остатка, освобождение товара при отмене и сохранение состояния при отказе. Все запросы выполняются последовательно на одном запущенном сервере.

### Шаг 1. Зарезервировать все 5 единиц товара `A` под ID `r1`
```http
POST /reservations
Content-Type: application/json

{
  "id": "r1",
  "sku": "A",
  "quantity": 5
}
```
**Ожидается:** `201 Created`, тело ответа `{"id": "r1"}`.

### Шаг 2. Попробовать зарезервировать ещё 1 единицу товара `A` под ID `r2`
```http
POST /reservations
Content-Type: application/json

{
  "id": "r2",
  "sku": "A",
  "quantity": 1
}
```
**Ожидается:** `409 Conflict`
```json
{
  "detail": "insufficient_stock"
}
```
**Состояние после отказа (`GET /state`):**
```json
{
  "available": {
    "A": 0
  },
  "active_ids": [
    "r1"
  ]
}
```

### Шаг 3. Отменить резерв `r1`
```http
DELETE /reservations/r1
```
**Ожидается:** `204 No Content`, пустое тело ответа.

### Шаг 4. Повторить запрос на резерв 1 единицы под ID `r2`
```http
POST /reservations
Content-Type: application/json

{
  "id": "r2",
  "sku": "A",
  "quantity": 1
}
```
**Ожидается:** `201 Created`, тело ответа `{"id": "r2"}`.

### Шаг 5. Проверить итоговое состояние
```http
GET /state
```
**Ожидаемый ответ (`200 OK`):**
```json
{
  "available": {
    "A": 4
  },
  "active_ids": [
    "r2"
  ]
}
```

---

## Запуск тестов

Из корня репозитория:
```bash
python -m pytest -q
```

Проверка кода линтером Ruff:
```bash
ruff check .
```

---

## GitHub Actions

GitHub Actions автоматически запускает тесты и проверку Ruff при `push` и `pull_request`.

В истории проверок представлены неудачный запуск и успешный запуск после исправления в рамках одного Pull Request:
- [Неудачный запуск](<https://github.com/Annechkaoppa/AnnaSlavnova_python_lab1/actions/runs/51953687509>)
- [Успешный запуск после исправления](<https://github.com/Annechkaoppa/AnnaSlavnova_python_lab1/actions/runs/51951968679>)
