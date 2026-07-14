# OOP Chat System Backend

A beginner-friendly but clean FastAPI project using these OOP classes:

- `User`
- `Message`
- `ChatRoom`
- `ChatService` (service/repository layer)

## Run locally

```powershell
cd C:\Users\SOURABH\Documents\Codex\2026-07-14\b\outputs\oop_chat_backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn main:app --reload
```

Open `http://127.0.0.1:8000/docs` for an interactive, user-friendly API screen.

## Main API flow

1. `POST /users` – create users.
2. `POST /rooms` – create a chat room.
3. `POST /rooms/{room_id}/members/{user_id}` – join a user.
4. `POST /rooms/{room_id}/messages` – send a message.
5. `GET /rooms/{room_id}/messages` – view chat history.
6. `DELETE /rooms/{room_id}/members/{user_id}` – leave a room.

Example message body:

```json
{
  "sender_id": "PUT-USER-ID-HERE",
  "text": "Hello everyone!"
}
```

## Important deployment note

This submission stores data in memory, so it resets on restart. For a real market launch, add PostgreSQL, JWT authentication, password hashing, WebSockets, rate limiting, logging, tests, and Docker deployment. The OOP domain layer is already separated so persistence can be added without changing the API design.
