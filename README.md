<h1>Citilink-parser API</h1>
<h3>Асинхронный Backend: REST API + WebSocket + Фоновая задача + NATS</h3>
<div><b>Цель работы: </b> Разработать полноценный асинхронный backend-сервис на FastAPI, который будет включать:</div>
<ol>
  <li>REST API для получения и управления данными</li>
  <li>WebSocket-канал для real-time обновлений</li>
  <li>Фоновую задачу, периодически получающую данные с внешнего сервиса (веб сайта) через `httpx`</li>
  <li>Возможность принудительного запуска фоновой задачи</li>
  <li>Интеграцию с брокером сообщений NATS: публикация и подписка на события</li>
  <li>Асинхронную работу с БД (SQLite, через SQLAlchemy)</li>
</ol>
<div>Эндпоинты:</div>
<ul>
  <li>GET /products - получение списка товаров</li>
  <li>GET /products/{product_id} - получение товара по id</li>
  <li>POST /products - создание товара</li>
  <li>PATCH /products/{product_id} - изменение товара по id</li>
  <li>DELETE /products/{product_id} - удаление товара из БД по id</li>
  <li>GET /parser - запуск парсера товаров с сайта Citilink из категории "планшеты"</li>
  <li>POST /run-periodic - запуск фоновой задачи, проверяющей актуальность цены каждые n секунд</li>
  <li>POST /stop-periodic - остановка фоновой задачи</li>
  <li>POST /products/run - принудительный запуск фоновой задачи</li>
</ul>
<h1>Как запустить проект:</h1>
<b>Клонировать репозиторий и перейти в него:</b>

```bash
git clone https://github.com/strupeiq/citilink-parser.git
cd citilink-parser
```
<b>Создать виртуальное окружение и активировать его:</b>
```bash
python -m venv .venv
source venv/Scripts/activate
```
<b>Установить зависимости из файла requirements.txt:</b>
```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```
<b>Запустить в терминале NATS-server:</b>
```bash
. .\app\nats\nats-server.exe
```
<b>Запустить в другом терминале сервис:</b>
```bash
uvicorn main:app
```
<b>В еще одном терминале подписаться на события:</b>
```bash
. .\app\nats\nats.exe sub product_events
```
<b>Для подключения по WebSocket-каналу на локальном сервере использовать:</b>
```bash
ws://0.0.0.0:8000/ws
```
