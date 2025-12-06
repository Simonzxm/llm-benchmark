from pydantic import BaseModel
from typing import List, Optional

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    username: Optional[str] = None

class UserBase(BaseModel):
    username: str

class UserCreate(UserBase):
    password: str

class User(UserBase):
    id: int
    class Config:
        from_attributes = True

class ModelBase(BaseModel):
    name: str

class ModelCreate(ModelBase):
    pass

class Model(ModelBase):
    id: int
    provider_id: int
    class Config:
        from_attributes = True

class ProviderBase(BaseModel):
    name: str
    base_url: str
    api_key: str

class ProviderCreate(ProviderBase):
    pass

class Provider(ProviderBase):
    id: int
    user_id: int
    models: List[Model] = []
    class Config:
        from_attributes = True

class ChatRequest(BaseModel):
    message: str
    model_ids: List[int]
