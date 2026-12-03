"""devops-starter: a small inventory API with a Postgres table and a MinIO bucket.

GET  /                       app name and version
GET  /health                 200 when the database and the bucket both answer, 503 otherwise
GET  /items                  every item
POST /items                  create an item: {"name": "helmet", "quantity": 12}
GET  /items/{id}             one item
POST /items/{id}/photo       upload a photo (multipart form field "file")
GET  /items/{id}/photo       download it
"""

from functools import lru_cache

from fastapi import Depends, FastAPI, HTTPException, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from app.config import load_settings
from app.db import ItemStore
from app.storage import PhotoStore

VERSION = "0.1.0"

app = FastAPI(title="devops-starter", version=VERSION)


@lru_cache
def get_items() -> ItemStore:
    return ItemStore(load_settings().database_url)


@lru_cache
def get_photos() -> PhotoStore:
    s = load_settings()
    return PhotoStore(s.s3_endpoint_url, s.s3_access_key, s.s3_secret_key, s.s3_bucket)


class ItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    quantity: int = Field(ge=0)


class Item(BaseModel):
    id: int
    name: str
    quantity: int
    has_photo: bool


def to_item(row: dict) -> Item:
    return Item(id=row["id"], name=row["name"], quantity=row["quantity"],
                has_photo=row["photo_key"] is not None)


@app.get("/")
def root():
    return {"app": "devops-starter", "version": VERSION}


@app.get("/health")
def health(items: ItemStore = Depends(get_items), photos: PhotoStore = Depends(get_photos)):
    checks = {}
    for name, store in (("database", items), ("storage", photos)):
        try:
            store.ping()
            checks[name] = "ok"
        except Exception as e:  # report any failure; health must never crash
            checks[name] = f"error: {type(e).__name__}"
    ok = all(v == "ok" for v in checks.values())
    return JSONResponse({"status": "ok" if ok else "degraded", **checks},
                        status_code=200 if ok else 503)


@app.get("/items", response_model=list[Item])
def list_items(items: ItemStore = Depends(get_items)):
    return [to_item(r) for r in items.list()]


@app.post("/items", response_model=Item, status_code=201)
def create_item(body: ItemIn, items: ItemStore = Depends(get_items)):
    return to_item(items.create(body.name, body.quantity))


@app.get("/items/{item_id}", response_model=Item)
def get_item(item_id: int, items: ItemStore = Depends(get_items)):
    row = items.get(item_id)
    if row is None:
        raise HTTPException(status_code=404, detail="item not found")
    return to_item(row)


@app.post("/items/{item_id}/photo", response_model=Item)
async def upload_photo(item_id: int, file: UploadFile,
                       items: ItemStore = Depends(get_items),
                       photos: PhotoStore = Depends(get_photos)):
    if items.get(item_id) is None:
        raise HTTPException(status_code=404, detail="item not found")
    key = f"items/{item_id}/{file.filename or 'photo'}"
    photos.put(key, await file.read(), file.content_type or "application/octet-stream")
    items.set_photo(item_id, key)
    return to_item(items.get(item_id))


@app.get("/items/{item_id}/photo")
def download_photo(item_id: int, items: ItemStore = Depends(get_items),
                   photos: PhotoStore = Depends(get_photos)):
    row = items.get(item_id)
    if row is None or row["photo_key"] is None:
        raise HTTPException(status_code=404, detail="photo not found")
    data, content_type = photos.get(row["photo_key"])
    return Response(content=data, media_type=content_type)
