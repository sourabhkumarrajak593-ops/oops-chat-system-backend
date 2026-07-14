"""OOP Chat System backend built with FastAPI.

Run with: uvicorn main:app --reload
Open API docs at: http://127.0.0.1:8000/docs
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import RLock
from typing import Dict, List
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


# ---------- OOP domain classes ----------
@dataclass
class User:
    id: UUID
    username: str
    created_at: datetime = field(default_factory=now_utc)


@dataclass
class Message:
    id: UUID
    sender_id: UUID
    sender_name: str
    text: str
    sent_at: datetime = field(default_factory=now_utc)


@dataclass
class ChatRoom:
    id: UUID
    name: str
    created_at: datetime = field(default_factory=now_utc)
    members: Dict[UUID, User] = field(default_factory=dict)
    messages: List[Message] = field(default_factory=list)

    def join(self, user: User) -> None:
        if user.id in self.members:
            raise ValueError("User is already in this chat room.")
        self.members[user.id] = user

    def leave(self, user_id: UUID) -> None:
        if user_id not in self.members:
            raise ValueError("User is not a member of this chat room.")
        del self.members[user_id]

    def send_message(self, user_id: UUID, text: str) -> Message:
        sender = self.members.get(user_id)
        if sender is None:
            raise PermissionError("Join the chat room before sending a message.")
        message = Message(id=uuid4(), sender_id=sender.id, sender_name=sender.username, text=text)
        self.messages.append(message)
        return message

    def history(self, limit: int) -> List[Message]:
        return self.messages[-limit:]


# ---------- In-memory repository / service layer ----------
class ChatService:
    """Keeps API concerns separate from the chat business rules.

    Swap this class's dictionaries for PostgreSQL/Redis repositories when deploying.
    """

    def __init__(self) -> None:
        self.users: Dict[UUID, User] = {}
        self.rooms: Dict[UUID, ChatRoom] = {}
        self._lock = RLock()

    def create_user(self, username: str) -> User:
        with self._lock:
            if any(u.username.lower() == username.lower() for u in self.users.values()):
                raise ValueError("This username is already taken.")
            user = User(id=uuid4(), username=username)
            self.users[user.id] = user
            return user

    def create_room(self, name: str) -> ChatRoom:
        with self._lock:
            if any(r.name.lower() == name.lower() for r in self.rooms.values()):
                raise ValueError("A chat room with this name already exists.")
            room = ChatRoom(id=uuid4(), name=name)
            self.rooms[room.id] = room
            return room

    def get_user(self, user_id: UUID) -> User:
        user = self.users.get(user_id)
        if user is None:
            raise KeyError("User not found.")
        return user

    def get_room(self, room_id: UUID) -> ChatRoom:
        room = self.rooms.get(room_id)
        if room is None:
            raise KeyError("Chat room not found.")
        return room


app = FastAPI(title="OOP Chat System API", version="1.0.0", description="A clean OOP-based chat backend.")
chat = ChatService()


# ---------- API models ----------
class CreateUserRequest(BaseModel):
    username: str = Field(min_length=3, max_length=30, pattern=r"^[A-Za-z0-9_]+$")


class CreateRoomRequest(BaseModel):
    name: str = Field(min_length=3, max_length=60)


class SendMessageRequest(BaseModel):
    sender_id: UUID
    text: str = Field(min_length=1, max_length=2000)


class UserResponse(BaseModel):
    id: UUID
    username: str
    created_at: datetime


class MessageResponse(BaseModel):
    id: UUID
    sender_id: UUID
    sender_name: str
    text: str
    sent_at: datetime


class RoomResponse(BaseModel):
    id: UUID
    name: str
    created_at: datetime
    member_count: int


def user_response(user: User) -> UserResponse:
    return UserResponse(id=user.id, username=user.username, created_at=user.created_at)


def room_response(room: ChatRoom) -> RoomResponse:
    return RoomResponse(id=room.id, name=room.name, created_at=room.created_at, member_count=len(room.members))


def message_response(message: Message) -> MessageResponse:
    return MessageResponse(**message.__dict__)


def bad_request(error: Exception) -> None:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/users", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(payload: CreateUserRequest) -> UserResponse:
    try:
        return user_response(chat.create_user(payload.username))
    except ValueError as error:
        bad_request(error)


@app.post("/rooms", response_model=RoomResponse, status_code=status.HTTP_201_CREATED)
def create_room(payload: CreateRoomRequest) -> RoomResponse:
    try:
        return room_response(chat.create_room(payload.name.strip()))
    except ValueError as error:
        bad_request(error)


@app.get("/rooms", response_model=List[RoomResponse])
def list_rooms() -> List[RoomResponse]:
    return [room_response(room) for room in chat.rooms.values()]


@app.post("/rooms/{room_id}/members/{user_id}", response_model=RoomResponse)
def join_room(room_id: UUID, user_id: UUID) -> RoomResponse:
    try:
        room, user = chat.get_room(room_id), chat.get_user(user_id)
        with chat._lock:
            room.join(user)
        return room_response(room)
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        bad_request(error)


@app.delete("/rooms/{room_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def leave_room(room_id: UUID, user_id: UUID) -> None:
    try:
        with chat._lock:
            chat.get_room(room_id).leave(user_id)
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        bad_request(error)


@app.post("/rooms/{room_id}/messages", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
def send_message(room_id: UUID, payload: SendMessageRequest) -> MessageResponse:
    try:
        with chat._lock:
            message = chat.get_room(room_id).send_message(payload.sender_id, payload.text.strip())
        return message_response(message)
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error


@app.get("/rooms/{room_id}/messages", response_model=List[MessageResponse])
def view_history(room_id: UUID, limit: int = 50) -> List[MessageResponse]:
    if not 1 <= limit <= 200:
        raise HTTPException(status_code=400, detail="limit must be between 1 and 200.")
    try:
        return [message_response(message) for message in chat.get_room(room_id).history(limit)]
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
