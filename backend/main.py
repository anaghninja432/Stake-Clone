from fastapi import FastAPI, HTTPException,Body
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import uuid
import random
from fastapi.middleware.cors import CORSMiddleware
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from passlib.context import CryptContext
from jose import jwt, JWTError
from datetime import datetime, timedelta
from fastapi.openapi.utils import get_openapi

app = FastAPI()
def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    openapi_schema = get_openapi(
        title="Mines API",
        version="1.0.0",
        description="Stake Mines Clone Backend",
        routes=app.routes,
    )
    openapi_schema["components"]["securitySchemes"] = {
        "BearerAuth": {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT"
        }
    }
    for path in openapi_schema["paths"].values():
        for method in path.values():
            method["security"] = [{"BearerAuth": []}]
    app.openapi_schema = openapi_schema
    return app.openapi_schema

app.openapi = custom_openapi

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

games = {}
users_db = {}

# Password Hashing
SECRET_KEY = "your_secret_key"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login")
# Pydantic Models
class UserIn(BaseModel):
    username: str
    password: str

class UserOut(BaseModel):
    username: str

class Token(BaseModel):
    access_token: str
    token_type: str

class StartGameRequest(BaseModel):
    grid_size: int
    mines: int

class StartGameResponse(BaseModel):
    game_id: str
    grid_size: int
    mines: int
    status: str

class RevealRequest(BaseModel):
    game_id: str
    tile: tuple[int, int]

class RevealResponse(BaseModel):
    status: str
    message: str
    multiplier: float
    revealed_tiles: list[tuple[int, int]]

class CashoutRequest(BaseModel):
    game_id: str

class GridDisplayResponse(BaseModel):
    grid: list[list[str]]
    status: str

def get_password_hash(password):
    return pwd_context.hash(password)

def verify_password(plain, hashed):
    return pwd_context.verify(plain, hashed)

def create_access_token(data: dict, expires_delta: timedelta | None = None):
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=15))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def get_current_user(token: str = Depends(oauth2_scheme)):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        print(payload)
        if username is None or username not in users_db:
            raise HTTPException(status_code=401, detail="Invalid authentication credentials")
        return users_db[username]
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")

# Start Game Endpoint
@app.post('/register',response_model=UserOut)
def register(user: UserIn):
    if user.username in users_db:
        raise HTTPException(status_code=400, detail="Username already exists.")
    users_db[user.username] = {
        "username": user.username,
        "hashed_password": get_password_hash(user.password)  # In a real application, hash the password
    }
    return {"username": user.username}

@app.post('/login', response_model=Token)
def login(user: UserIn):
    db_user = users_db.get(user.username)
    if not db_user or not verify_password(user.password, db_user["hashed_password"]):
        raise HTTPException(status_code=400, detail="Incorrect username or password.")
    
    # 🔥 Add this line:
    users_db[user.username] = db_user

    token = create_access_token(data={"sub": user.username})
    return Token(access_token=token, token_type="bearer")



@app.post("/start_game", response_model=StartGameResponse)
def start_game(request: StartGameRequest):
    grid_size = request.grid_size
    mines = request.mines
    total_cells = grid_size * grid_size

    if mines >= total_cells:
        raise HTTPException(status_code=400, detail="Too many mines.")

    mines_pos = set()
    while len(mines_pos) < mines:
        pos = (random.randint(0, grid_size - 1), random.randint(0, grid_size - 1))
        mines_pos.add(pos)

    game_id = str(uuid.uuid4())
    games[game_id] = {
        "grid_size": grid_size,
        "mines": mines,
        "mines_pos": mines_pos,
        "status": "ongoing",
        "multiplier": 1.0,
        "revealed": set()
    }

    return {
        "game_id": game_id,
        "grid_size": grid_size,
        "mines": mines,
        "status": "ongoing"
    }

# Reveal Tile Endpoint
@app.post("/reveal", response_model=RevealResponse)
def reveal_tile(request: RevealRequest):
    game_id = request.game_id
    tile = tuple(request.tile)

    if game_id not in games:
        raise HTTPException(status_code=404, detail="Game not found.")

    game = games[game_id]

    if game["status"] != "ongoing":
        raise HTTPException(status_code=400, detail="Game is over.")

    if tile in game["revealed"]:
        raise HTTPException(status_code=400, detail="Tile already revealed.")

    if tile in game["mines_pos"]:
        game["status"] = "lost"
        return RevealResponse(
            status="lost",
            message=f"You hit a mine at {tile}. Boom.",
            multiplier=0.0,
            revealed_tiles=list(game["revealed"])
        )

    # Safe click
    game["revealed"].add(tile)
    game["multiplier"] *= 1.2

    total_tiles=game['grid_size'] * game['grid_size']
    safe_tiles=total_tiles-len(game['mines_pos'])-len(game['revealed'])
    if safe_tiles==0:
        game['status']='won'
        return RevealResponse(
            status="won",
            message="Congratulations! You've revealed all safe tiles.",
            multiplier=round(game["multiplier"], 2),
            revealed_tiles=list(game["revealed"])
        )
    

    return RevealResponse(
        status="ongoing",
        message=f"Tile {tile} is safe.",
        multiplier=round(game["multiplier"], 2),
        revealed_tiles=list(game["revealed"])
    )

@app.post('/cashout',response_model=RevealResponse)
def cashout(request:CashoutRequest):
    game_id=request.game_id
    if game_id not in games:
        raise HTTPException(status_code=404, detail="Game not found.")
    game= games[game_id]
    if game["status"] != "ongoing":
        raise HTTPException(status_code=400, detail=f"Cannot Cashout, game is {game['status']}.")
    game["status"] = "cashed_out"

    return RevealResponse(
        status="cashed_out",
        message=f"You cashed out at {game['multiplier']}x.",
        multiplier=round(game["multiplier"], 2),
        revealed_tiles=list(game["revealed"])
    )

@app.get('/grid_display/{game_id}',response_model=GridDisplayResponse)
def grid_display(game_id: str):
    if game_id not in games:
        raise HTTPException(status_code=404, detail="Game not found.")
    
    game = games[game_id]
    size = game['grid_size']
    revealed= game['revealed']
    mines = game['mines_pos']
    status= game['status']

    grid=[]

    for row in range(size):
        grid_row=[]
        for col in range(size):
            pos=(row,col)
            if pos in revealed:
                grid_row.append('S')
            elif status == 'lost' and pos in mines:
                grid_row.append('💣')
            else:
                grid_row.append('?')
        grid.append(grid_row)

    return {
        "grid": grid,
        "status": status
    }
@app.get('/profile')
def profile(current_user: dict = Depends(get_current_user)):
    return {"username": current_user["username"]}

