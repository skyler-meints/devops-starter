"""API tests. They replace Postgres and MinIO with in-memory fakes, so they run anywhere,
including a CI runner with no services: `uv run pytest`."""

import pytest
from fastapi.testclient import TestClient

from app.main import app, get_items, get_photos


class FakeItems:
    def __init__(self):
        self.rows: dict[int, dict] = {}
        self.down = False

    def ping(self):
        if self.down:
            raise ConnectionError("database unreachable")

    def list(self):
        return list(self.rows.values())

    def get(self, item_id):
        return self.rows.get(item_id)

    def create(self, name, quantity):
        row = {"id": len(self.rows) + 1, "name": name, "quantity": quantity, "photo_key": None}
        self.rows[row["id"]] = row
        return row

    def set_photo(self, item_id, key):
        self.rows[item_id]["photo_key"] = key


class FakePhotos:
    def __init__(self):
        self.objects: dict[str, tuple[bytes, str]] = {}

    def ping(self):
        pass

    def put(self, key, data, content_type):
        self.objects[key] = (data, content_type)

    def get(self, key):
        return self.objects[key]


@pytest.fixture
def fakes():
    items, photos = FakeItems(), FakePhotos()
    app.dependency_overrides[get_items] = lambda: items
    app.dependency_overrides[get_photos] = lambda: photos
    yield items, photos
    app.dependency_overrides.clear()


@pytest.fixture
def client(fakes):
    return TestClient(app)


def test_root_names_the_app(client):
    assert client.get("/").json()["app"] == "devops-starter"


def test_health_ok(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "ok", "storage": "ok"}


def test_health_degraded_when_database_down(client, fakes):
    fakes[0].down = True
    r = client.get("/health")
    assert r.status_code == 503
    assert r.json()["status"] == "degraded"
    assert r.json()["database"].startswith("error")


def test_create_and_list_items(client):
    r = client.post("/items", json={"name": "helmet", "quantity": 12})
    assert r.status_code == 201
    assert r.json() == {"id": 1, "name": "helmet", "quantity": 12, "has_photo": False}
    assert [i["name"] for i in client.get("/items").json()] == ["helmet"]


def test_negative_quantity_rejected(client):
    assert client.post("/items", json={"name": "tube", "quantity": -1}).status_code == 422


def test_missing_item_is_404(client):
    assert client.get("/items/99").status_code == 404


def test_photo_round_trip(client):
    client.post("/items", json={"name": "lock", "quantity": 3})
    up = client.post("/items/1/photo", files={"file": ("lock.png", b"PNGDATA", "image/png")})
    assert up.status_code == 200
    assert up.json()["has_photo"] is True
    down = client.get("/items/1/photo")
    assert down.content == b"PNGDATA"
    assert down.headers["content-type"] == "image/png"
