from fastapi import FastAPI, Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from typing import List
import httpx
import asyncio
import time
from . import models, schemas, database, auth

models.Base.metadata.create_all(bind=database.engine)

app = FastAPI()

app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")

# --- Auth Endpoints ---

@app.post("/token", response_model=schemas.Token)
async def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(database.get_db)):
    user = db.query(models.User).filter(models.User.username == form_data.username).first()
    if not user or not auth.verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = auth.create_access_token(data={"sub": user.username})
    return {"access_token": access_token, "token_type": "bearer"}

@app.post("/users/", response_model=schemas.User)
def create_user(user: schemas.UserCreate, db: Session = Depends(database.get_db)):
    db_user = db.query(models.User).filter(models.User.username == user.username).first()
    if db_user:
        raise HTTPException(status_code=400, detail="Username already registered")
    hashed_password = auth.get_password_hash(user.password)
    db_user = models.User(username=user.username, hashed_password=hashed_password)
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

@app.get("/users/me", response_model=schemas.User)
async def read_users_me(current_user: models.User = Depends(auth.get_current_user)):
    return current_user

# --- Provider & Model Endpoints ---

@app.get("/providers/", response_model=List[schemas.Provider])
def read_providers(db: Session = Depends(database.get_db), current_user: models.User = Depends(auth.get_current_user)):
    return current_user.providers

@app.post("/providers/", response_model=schemas.Provider)
def create_provider(provider: schemas.ProviderCreate, db: Session = Depends(database.get_db), current_user: models.User = Depends(auth.get_current_user)):
    db_provider = models.Provider(**provider.dict(), user_id=current_user.id)
    db.add(db_provider)
    db.commit()
    db.refresh(db_provider)
    return db_provider

@app.post("/providers/{provider_id}/models/", response_model=schemas.Model)
def create_model(provider_id: int, model: schemas.ModelCreate, db: Session = Depends(database.get_db), current_user: models.User = Depends(auth.get_current_user)):
    provider = db.query(models.Provider).filter(models.Provider.id == provider_id, models.Provider.user_id == current_user.id).first()
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")
    db_model = models.Model(**model.dict(), provider_id=provider_id)
    db.add(db_model)
    db.commit()
    db.refresh(db_model)
    return db_model

@app.delete("/providers/{provider_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_provider(provider_id: int, db: Session = Depends(database.get_db), current_user: models.User = Depends(auth.get_current_user)):
    provider = db.query(models.Provider).filter(models.Provider.id == provider_id, models.Provider.user_id == current_user.id).first()
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")
    db.delete(provider)
    db.commit()
    return None

@app.delete("/models/{model_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_model(model_id: int, db: Session = Depends(database.get_db), current_user: models.User = Depends(auth.get_current_user)):
    model = db.query(models.Model).join(models.Provider).filter(models.Model.id == model_id, models.Provider.user_id == current_user.id).first()
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    db.delete(model)
    db.commit()
    return None

# --- Chat / Benchmark Endpoint ---

async def call_openai_compatible(client: httpx.AsyncClient, provider: models.Provider, model_name: str, message: str):
    start_time = time.time()
    url = f"{provider.base_url.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {provider.api_key}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": model_name,
        "messages": [{"role": "user", "content": message}]
    }
    try:
        response = await client.post(url, json=payload, headers=headers, timeout=60.0)
        response.raise_for_status()
        data = response.json()
        content = data['choices'][0]['message']['content']
        duration = time.time() - start_time
        return {
            "provider": provider.name,
            "model": model_name,
            "response": content,
            "duration": round(duration, 3),
            "status": "success"
        }
    except Exception as e:
        duration = time.time() - start_time
        return {
            "provider": provider.name,
            "model": model_name,
            "response": str(e),
            "duration": round(duration, 3),
            "status": "error"
        }

@app.post("/chat/")
async def chat_benchmark(request: schemas.ChatRequest, db: Session = Depends(database.get_db), current_user: models.User = Depends(auth.get_current_user)):
    # Fetch models and their providers
    tasks = []
    async with httpx.AsyncClient() as client:
        for model_id in request.model_ids:
            model = db.query(models.Model).filter(models.Model.id == model_id).first()
            if model and model.provider.user_id == current_user.id:
                tasks.append(call_openai_compatible(client, model.provider, model.name, request.message))
        
        results = await asyncio.gather(*tasks)
    return results

# --- Frontend Routes ---

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})

@app.get("/register", response_class=HTMLResponse)
async def register_page(request: Request):
    return templates.TemplateResponse("register.html", {"request": request})
