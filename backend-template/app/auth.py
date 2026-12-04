import time
import bcrypt
import jwt

from collections import defaultdict,deque
from functools import wraps
from threading import Lock

from flask import Blueprint,request,g,current_app,jsonify

from sqlalchemy import select,update
from sqlalchemy.exc import IntegrityError

from . import db
from .models import User, Room, Booking

auth_bp = Blueprint(
    "auth",
    __name__,
    url_prefix="/auth"
)

MAX_ATTEMPTS = 5
ATTEMPT_WINDOW = 60

failed_attempts = defaultdict(deque)
attempt_lock = Lock()


#Логика Паролей

def hash_password(password):
    return bcrypt.hashpw(password.encode("utf-8"),bcrypt.gensalt()).decode("utf-8")

def verify_password(password,password_hash):
    if not isinstance(password,str):
        return False

    encoded = password.encode("utf-8")

    if len(encoded)>72:
        return False

    return bcrypt.checkpw(
        encoded,
        password_hash.encode("utf-8")
    )

DUMMY_HASH = hash_password("dummy-password")

#Поиск пользователя
def find_user(username):
    stmt = select(User).where(
        User.username == username
    )

    return db.session.execute(
        stmt
    ).scalar_one_or_none()

#Ошибки
def unauthorized():
    response = jsonify({"error":"Invalid credentials"})

    response.headers["WWW-Authenticate"] = (
        'Basic realm="Booking Hotels API"'
    )

    response.headers.add(
        "WWW-Autenticate",
        "Bearer"
    )
    return response, 401

def forbidden():
    return {"error":"Forbidden"},403

def too_many_attempts():
    return {"error":"Too many attempts"},429

#ограничение попыток входа
def attempt_key():
    return request.remote_addr or "unknown"

def authenticate(username,password):
    key = attempt_key()
    with attempt_lock:
        now = time.monotonic()
        attempts = failed_attempts[key]

        #Удаляем попытки старше минуты
        while attempts and now - attempts[0] >= ATTEMPT_WINDOW:
            attempts.popleft()

        if len(attempts) >= MAX_ATTEMPTS:
            return None, 429

        user = find_user(username)
        password_hash = (user.password_hash if user is not None else DUMMY_HASH)

        valid = verify_password(password,password_hash)

        if user is None or not valid:
            attempts.append(time.monotonic())
            return None, 401

        return user, None

#JWT

def create_token(user):
    now = int(time.time())

    payload = {
        "sub": str(user.id),
        "iat": now,
        "exp": now + current_app.config["JWT_TTL"]
    }

    return jwt.encode(
        payload,
        current_app.config["JWT_SECRET"],
        algorithm="HS256"
    )

def authenticate_token(token):
    try:
        payload = jwt.decode(
            token,
            current_app.config["JWT_SECRET"],
            algorithms=["HS256"],
            options={
                "require": ["sub", "iat", "exp"]
            }
        )

        return db.session.get(
            User,
            int(payload["sub"])
        )

    except (
        jwt.InvalidTokenError,
        ValueError,
        TypeError
    ):
        return None

def auth_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        auth = request.authorization

        if auth is None:
            return unauthorized()

        # Basic Auth
        if auth.type.lower() == "basic":

            user, error = authenticate(
                auth.username,
                auth.password
            )

            if error == 429:
                return too_many_attempts()

            if error == 401:
                return unauthorized()

        # JWT
        elif auth.type.lower() == "bearer":

            user = authenticate_token(auth.token)

            if user is None:
                return unauthorized()

        else:
            return unauthorized()

        g.current_user = user

        return function(*args, **kwargs)

    return wrapper

#проверка владельца

def can_modify(resource):
    user = g.current_user

    return (
        user.role == "admin"
        or resource.owner_id == user.id
    )

def owner_required(model, id_field):

    def decorator(function):

        @wraps(function)
        @auth_required
        def wrapper(*args, **kwargs):

            resource_id = kwargs[id_field]

            resource = db.session.get(
                model,
                resource_id
            )

            if resource is None:
                return {
                    "error": (
                        f"{model.__name__.lower()} not found"
                    ),
                    "field": None
                }, 404

            if not can_modify(resource):
                return forbidden()

            g.current_resource = resource

            return function(*args, **kwargs)

        return wrapper

    return decorator


#Регистрация

@auth_bp.post("/register")
def register():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return {"error": "Invalid JSON"}, 400

    username = data.get("username")
    password = data.get("password")

    if (
        not isinstance(username, str)
        or not username.strip()
    ):
        return {
            "error": "Invalid username",
            "field": "username"
        }, 400

    username = username.strip()

    if len(username) > 100 or ":" in username:
        return {
            "error": "Invalid username",
            "field": "username"
        }, 400

    if (
        not isinstance(password, str)
        or not password
        or len(password.encode("utf-8")) > 72
    ):
        return {
            "error": "Invalid password",
            "field": "password"
        }, 400

    #Повторный логин запрещён.
    if find_user(username) is not None:
        return {
            "error": "Username already exists"
        }, 409

    #Роль назначает только сервер.
    user = User(
        username=username,
        password_hash=hash_password(password),
        role="user"
    )

    db.session.add(user)

    try:
        db.session.commit()

    except IntegrityError:
        db.session.rollback()

        return {
            "error": "Username already exists"
        }, 409

    return user.to_dict(), 201


#Вход

@auth_bp.post("/login")
def login():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return {"error": "Invalid JSON"}, 400

    username = data.get("username")
    password = data.get("password")

    if (
        not isinstance(username, str)
        or not isinstance(password, str)
    ):
        return {"error": "Invalid credentials"}, 400

    user, error = authenticate(
        username,
        password
    )

    if error == 429:
        return too_many_attempts()

    if error == 401:
        return unauthorized()

    return {
        "access_token": create_token(user)
    }, 200


#Текущий пользователь

@auth_bp.get("/me")
@auth_required
def get_me():

    return g.current_user.to_dict(), 200


#Создание администратора

def seed_admin():

    username = current_app.config["ADMIN_USERNAME"]
    password = current_app.config["ADMIN_PASSWORD"]

    if not password or len(password.encode("utf-8")) > 72:
        raise RuntimeError("Invalid ADMIN_PASSWORD")

    admin = find_user(username)

    if admin is None:

        admin = User(
            username=username,
            password_hash=hash_password(password),
            role="admin"
        )

        db.session.add(admin)
        db.session.flush()

    elif admin.role != "admin":
        raise RuntimeError(
            "Admin username is already occupied"
        )

    # Назначаем владельца старым записям из лабы 2.

    db.session.execute(
        update(Room)
        .where(Room.owner_id.is_(None))
        .values(owner_id=admin.id)
    )

    db.session.execute(
        update(Booking)
        .where(Booking.owner_id.is_(None))
        .values(owner_id=admin.id)
    )

    db.session.commit()
