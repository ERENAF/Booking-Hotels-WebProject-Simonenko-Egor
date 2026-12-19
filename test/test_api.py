import base64


def auth_headers():
    credentials = base64.b64encode(
        b"admin:test-password"
    ).decode("ascii")

    return {
        "Authorization": f"Basic {credentials}"
    }


def test_create_room(client):
    response = client.post(
        "/api/rooms",
        json={
            "room_number": "101",
            "room_type": "double",
            "price_per_night": 4500
        },
        headers=auth_headers()
    )

    assert response.status_code == 201
    assert response.get_json()["room_number"] == "101"
    assert "id" in response.get_json()


def test_room_not_found(client):
    response = client.get(
        "/api/rooms/999999",
        headers=auth_headers()
    )

    assert response.status_code == 404


def test_create_room_without_auth(client):
    response = client.post(
        "/api/rooms",
        json={
            "room_number": "102",
            "room_type": "single",
            "price_per_night": 2000
        }
    )

    assert response.status_code == 401
