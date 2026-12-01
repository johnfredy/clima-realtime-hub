
docker compose up --build

docker compose exec backend python manage.py makemigrations
docker compose exec backend python manage.py migrate

#LLM
docker compose up -d --build backend

docker compose exec backend python manage.py makemigrations
docker compose exec backend python manage.py migrate

Prueba POST http://localhost:8000/api/chat/ask/ en Postman

docker compose up -d backend