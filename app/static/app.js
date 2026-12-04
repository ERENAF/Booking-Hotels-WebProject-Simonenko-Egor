
"use strict";

// ==========================================
// СОСТОЯНИЕ ПРИЛОЖЕНИЯ
// ==========================================

let currentUser = null;
let csrfToken = null;

let rooms = [];
let editingRoomId = null;
let selectedRoomId = null;

const $ = (id) => document.getElementById(id);

const loginForm = $("login-form");
const roomForm = $("room-form");
const bookingForm = $("booking-form");


// ==========================================
// СООБЩЕНИЯ
// ==========================================

function showMessage(message, type = "error") {
    const element = $("message");

    element.textContent = message;
    element.className = type;
    element.hidden = false;
}

function clearMessage() {
    $("message").hidden = true;
}

function handleError(error) {
    showMessage(error.message);
}


// ==========================================
// ЗАПРОСЫ К API
// ==========================================

async function api(path, method = "GET", data = null) {

    const headers = {
        "Accept": "application/json"
    };

    const options = {
        method: method,
        headers: headers,
        credentials: "same-origin"
    };

    if (data !== null) {
        headers["Content-Type"] = "application/json";
        options.body = JSON.stringify(data);
    }

    if (
        csrfToken &&
        !["GET", "HEAD", "OPTIONS"].includes(method)
    ) {
        headers["X-CSRF-Token"] = csrfToken;
    }

    let response;

    try {
        response = await fetch(path, options);
    } catch {
        throw new Error(
            "Не удалось подключиться к серверу."
        );
    }

    let result = null;

    if (response.status !== 204) {

        const contentType =
            response.headers.get("Content-Type") || "";

        if (contentType.includes("application/json")) {
            result = await response.json();
        }
    }

    if (!response.ok) {

        const messages = {
            400: "Проверьте введённые данные.",
            401: "Необходимо войти или проверить пароль.",
            403: "Недостаточно прав для выполнения операции.",
            404: "Запись не найдена или уже удалена.",
            409: "Запись уже существует или даты пересекаются.",
            429: "Слишком много попыток. Попробуйте через минуту.",
            500: "Внутренняя ошибка сервера."
        };

        let message = messages[response.status]
            || `Ошибка HTTP ${response.status}`;

        if (result?.error) {
            message += ` (${result.error})`;
        }

        // CSRF и права доступа имеют общий статус 403,
        // но показываем разные сообщения.
        if (result?.error === "CSRF validation failed") {
            message = "Ошибка безопасности запроса. Обновите страницу.";
        }

        const error = new Error(message);

        error.status = response.status;

        // Сессия могла истечь.
        if (response.status === 401 && currentUser) {
            currentUser = null;
            csrfToken = null;
            updateAuthUI();
            renderRooms(rooms);

            $("room-details").hidden = true;
            selectedRoomId = null;
        }

        throw error;
    }

    return result;
}


// ==========================================
// БЕЗОПАСНОЕ СОЗДАНИЕ DOM-ЭЛЕМЕНТОВ
// ==========================================

function createElement(tag, text = "", className = "") {

    const element = document.createElement(tag);

    element.textContent = String(text);

    if (className) {
        element.className = className;
    }

    return element;
}

function createButton(text, handler, className = "") {

    const button = createElement(
        "button",
        text,
        className
    );

    button.type = "button";

    button.addEventListener("click", async () => {
        clearMessage();

        try {
            await handler();
        } catch (error) {
            handleError(error);
        }
    });

    return button;
}


// ==========================================
// АВТОРИЗАЦИЯ
// ==========================================

function canModify(resource) {

    if (!currentUser) {
        return false;
    }

    return (
        currentUser.role === "admin" ||
        resource.owner_id === currentUser.id
    );
}

function updateAuthUI() {

    const loggedIn = currentUser !== null;

    $("auth-section").hidden = loggedIn;
    $("editor-section").hidden = !loggedIn;
    $("logout-button").hidden = !loggedIn;
    bookingForm.hidden = !loggedIn;

    $("current-user").textContent = loggedIn
        ? currentUser.username
        : "Гость";

    $("access-level").textContent = loggedIn
        ? currentUser.role === "admin"
            ? "Администратор"
            : "Пользователь"
        : "Гость";

    if (!loggedIn) {
        resetEditor();
    }
}

async function restoreSession() {

    try {

        const result = await api("/auth/session");

        currentUser = result.user;
        csrfToken = result.csrf_token;

    } catch (error) {

        currentUser = null;
        csrfToken = null;

        if (error.status !== 401) {
            handleError(error);
        }
    }

    updateAuthUI();
}

async function login(username, password) {

    const result = await api(
        "/auth/session",
        "POST",
        { username, password }
    );

    currentUser = result.user;
    csrfToken = result.csrf_token;

    loginForm.reset();

    updateAuthUI();

    await loadRooms();

    if (selectedRoomId !== null) {
        await loadRoomDetails(selectedRoomId);
    }

    showMessage(
        "Вы успешно вошли в аккаунт.",
        "success"
    );
}

loginForm.addEventListener("submit", async (event) => {

    event.preventDefault();

    clearMessage();

    const data = new FormData(loginForm);

    try {

        await login(
            data.get("username"),
            data.get("password")
        );

    } catch (error) {
        handleError(error);
    }
});

$("register-button").addEventListener("click", async () => {

    clearMessage();

    if (!loginForm.reportValidity()) {
        return;
    }

    const data = new FormData(loginForm);

    const credentials = {
        username: data.get("username"),
        password: data.get("password")
    };

    try {

        await api(
            "/auth/register",
            "POST",
            credentials
        );

        await login(
            credentials.username,
            credentials.password
        );

        showMessage(
            "Аккаунт успешно создан.",
            "success"
        );

    } catch (error) {
        handleError(error);
    }
});

$("logout-button").addEventListener("click", async () => {

    try {

        await api("/auth/session", "DELETE");

        currentUser = null;
        csrfToken = null;

        updateAuthUI();

        $("room-details").hidden = true;
        selectedRoomId = null;

        await loadRooms();

        showMessage(
            "Вы вышли из аккаунта.",
            "success"
        );

    } catch (error) {
        handleError(error);
    }
});


// ==========================================
// ЗАГРУЗКА КОМНАТ
// ==========================================

async function loadRooms() {

    const query = new URLSearchParams();

    query.set("limit", "100");

    const search = $("search-input").value.trim();
    const roomType = $("type-filter").value;

    if (search) {
        query.set("q", search);
    }

    if (roomType) {
        query.set("room_type", roomType);
    }

    rooms = await api(
        `/api/rooms?${query.toString()}`
    );

    renderRooms(rooms);
}

function renderRooms(items) {

    const container = $("rooms-list");

    // Удаляем предыдущие элементы без innerHTML.
    container.replaceChildren();

    $("rooms-count").textContent = items.length;

    $("my-rooms-count").textContent = currentUser
        ? items.filter(
            room => room.owner_id === currentUser.id
          ).length
        : 0;

    if (items.length === 0) {

        container.append(
            createElement(
                "p",
                "Номера не найдены.",
                "empty"
            )
        );

        return;
    }

    for (const room of items) {

        const card = createElement(
            "article",
            "",
            "room-card"
        );

        const top = createElement(
            "div",
            "",
            "room-top"
        );

        const info = createElement("div");

        const name = createElement(
            "div",
            `Номер ${room.room_number}`,
            "room-name"
        );

        const type = createElement(
            "div",
            room.room_type,
            "room-meta"
        );

        const owner = createElement(
            "div",
            `Владелец: ${room.owner_id ?? "не назначен"}`,
            "room-meta"
        );

        info.append(name, type, owner);

        const priceInfo = createElement("div");

        const price = createElement(
            "div",
            `${Number(room.price_per_night).toLocaleString("ru-RU")} ₽`,
            "room-price"
        );

        priceInfo.append(
            price,
            createElement("div", "за ночь", "room-meta")
        );

        top.append(info, priceInfo);

        const actions = createElement(
            "div",
            "",
            "room-actions"
        );

        actions.append(
            createButton(
                "Бронирования",
                () => openRoom(room.id),
                "secondary"
            )
        );

        if (canModify(room)) {

            actions.append(
                createButton(
                    "Редактировать",
                    () => startEdit(room),
                    "secondary"
                ),

                createButton(
                    "Удалить",
                    () => deleteRoom(room.id),
                    "danger"
                )
            );
        }

        card.append(top, actions);

        container.append(card);
    }
}


// ==========================================
// СОЗДАНИЕ И РЕДАКТИРОВАНИЕ
// ==========================================

function resetEditor() {

    editingRoomId = null;

    roomForm.reset();

    $("editor-title").textContent = "Добавить номер";
    $("cancel-edit").hidden = true;
}

function startEdit(room) {

    editingRoomId = room.id;

    roomForm.elements.room_number.value =
        room.room_number;

    roomForm.elements.room_type.value =
        room.room_type;

    roomForm.elements.price_per_night.value =
        room.price_per_night;

    $("editor-title").textContent =
        `Редактирование номера ${room.room_number}`;

    $("cancel-edit").hidden = false;

    $("editor-section").scrollIntoView({
        behavior: "smooth"
    });
}

roomForm.addEventListener("submit", async (event) => {

    event.preventDefault();

    clearMessage();

    const formData = new FormData(roomForm);

    const data = {
        room_number: formData.get("room_number"),
        room_type: formData.get("room_type"),
        price_per_night: Number(
            formData.get("price_per_night")
        )
    };

    try {

        if (editingRoomId === null) {

            await api(
                "/api/rooms",
                "POST",
                data
            );

            showMessage(
                "Номер успешно создан.",
                "success"
            );

        } else {

            await api(
                `/api/rooms/${editingRoomId}`,
                "PATCH",
                data
            );

            showMessage(
                "Изменения сохранены.",
                "success"
            );
        }

        resetEditor();

        await loadRooms();

        if (selectedRoomId !== null) {
            await loadRoomDetails(selectedRoomId);
        }

    } catch (error) {
        handleError(error);
    }
});

$("cancel-edit").addEventListener(
    "click",
    resetEditor
);


// ==========================================
// УДАЛЕНИЕ КОМНАТЫ
// ==========================================

async function deleteRoom(id) {

    if (!confirm("Удалить этот номер?")) {
        return;
    }

    await api(`/api/rooms/${id}`, "DELETE");

    if (selectedRoomId === id) {

        $("room-details").hidden = true;
        selectedRoomId = null;
    }

    if (editingRoomId === id) {
        resetEditor();
    }

    await loadRooms();

    showMessage(
        "Номер успешно удалён.",
        "success"
    );
}


// ==========================================
// БРОНИРОВАНИЯ
// ==========================================

async function openRoom(id) {

    await loadRoomDetails(id);

    $("room-details").scrollIntoView({
        behavior: "smooth"
    });
}

async function loadRoomDetails(id) {

    const room = await api(`/api/rooms/${id}`);

    const bookings = await api(
        `/api/rooms/${id}/bookings`
    );

    selectedRoomId = id;

    $("room-details").hidden = false;

    $("details-title").textContent =
        `Номер ${room.room_number} — бронирования`;

    bookingForm.hidden = currentUser === null;

    const container = $("bookings-list");

    container.replaceChildren();

    if (bookings.length === 0) {

        container.append(
            createElement(
                "p",
                "Бронирований пока нет.",
                "muted"
            )
        );
    }

    for (const booking of bookings) {

        const card = createElement(
            "article",
            "",
            "booking-card"
        );

        card.append(
            createElement(
                "strong",
                booking.guest_name
            ),

            createElement(
                "div",
                `${booking.check_in} — ${booking.check_out}`,
                "room-meta"
            ),

            createElement(
                "div",
                `Владелец: ${booking.owner_id}`,
                "room-meta"
            )
        );

        if (canModify(booking)) {

            card.append(
                createButton(
                    "Удалить бронирование",
                    () => deleteBooking(booking.id),
                    "danger"
                )
            );
        }

        container.append(card);
    }
}

bookingForm.addEventListener("submit", async (event) => {

    event.preventDefault();

    clearMessage();

    if (selectedRoomId === null) {
        return;
    }

    const formData = new FormData(bookingForm);

    const data = {
        guest_name: formData.get("guest_name"),
        check_in: formData.get("check_in"),
        check_out: formData.get("check_out")
    };

    if (data.check_out <= data.check_in) {

        showMessage(
            "Дата выезда должна быть позже даты заезда."
        );

        return;
    }

    try {

        await api(
            `/api/rooms/${selectedRoomId}/bookings`,
            "POST",
            data
        );

        bookingForm.reset();

        await loadRoomDetails(selectedRoomId);

        showMessage(
            "Бронирование успешно создано.",
            "success"
        );

    } catch (error) {
        handleError(error);
    }
});

async function deleteBooking(id) {

    if (!confirm("Удалить бронирование?")) {
        return;
    }

    await api(
        `/api/bookings/${id}`,
        "DELETE"
    );

    await loadRoomDetails(selectedRoomId);

    showMessage(
        "Бронирование удалено.",
        "success"
    );
}

$("close-details").addEventListener("click", () => {

    $("room-details").hidden = true;

    selectedRoomId = null;

    bookingForm.reset();
});


// ==========================================
// ПОИСК И ОБНОВЛЕНИЕ
// ==========================================

async function refreshRooms() {

    clearMessage();

    try {
        await loadRooms();
    } catch (error) {
        handleError(error);
    }
}

$("refresh-button").addEventListener(
    "click",
    refreshRooms
);

$("search-button").addEventListener(
    "click",
    refreshRooms
);

$("type-filter").addEventListener(
    "change",
    refreshRooms
);

$("search-input").addEventListener("keydown", (event) => {

    if (event.key === "Enter") {
        refreshRooms();
    }
});


// ==========================================
// ЗАПУСК
// ==========================================

async function init() {

    await restoreSession();

    try {
        await loadRooms();
    } catch (error) {
        handleError(error);
    }
}

init();
