from fastapi import Depends, FastAPI, HTTPException
from database import get_connection
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from database import get_connection

app = FastAPI(title="EMS Backend")
# Place below app = FastAPI(...) and above your routes
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def health_check():
    return {"status": "running"}


@app.get("/roles")
def list_roles():
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id, name FROM roles ORDER BY id;")
                rows = cur.fetchall()
        return {"roles": rows}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
from fastapi import Depends, FastAPI, HTTPException, status
from pydantic import BaseModel, EmailStr
from auth import (
    create_access_token,
    get_current_user,
    hash_password,
    require_roles,
    verify_password,
)
from database import get_connection

app = FastAPI(title="EMS Backend")


# --- Existing routes (keep above) ---
@app.get("/")
def health_check():
    return {"status": "running"}


@app.get("/roles")
def list_roles():
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id, name FROM roles ORDER BY id;")
                rows = cur.fetchall()
        return {"roles": rows}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# --- New auth & protected routes (add below) ---
class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    role_name: str = "employee"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


@app.post("/register", status_code=status.HTTP_201_CREATED)
def register_user(data: RegisterRequest):
    hashed_pw = hash_password(data.password)
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, name FROM roles WHERE name = %s;",
                    (data.role_name,),
                )
                role = cur.fetchone()
                if not role:
                    raise HTTPException(status_code=400, detail="Invalid role_name")

                cur.execute(
                    "SELECT id FROM users WHERE email = %s;",
                    (data.email,),
                )
                if cur.fetchone():
                    raise HTTPException(status_code=409, detail="Email already registered")

                cur.execute(
                    """
                    INSERT INTO users (email, password_hash, role_id)
                    VALUES (%s, %s, %s)
                    RETURNING id, email, role_id;
                    """,
                    (data.email, hashed_pw, role["id"]),
                )
                created_user = cur.fetchone()
        return {
            "id": created_user["id"],
            "email": created_user["email"],
            "role": role["name"],
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/login")
def login_user(data: LoginRequest):
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT u.id, u.email, u.password_hash, r.name AS role
                    FROM users u
                    JOIN roles r ON u.role_id = r.id
                    WHERE u.email = %s;
                    """,
                    (data.email,),
                )
                user = cur.fetchone()

        if not user or not verify_password(data.password, user["password_hash"]):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password",
            )

        token = create_access_token(
            user_id=user["id"],
            email=user["email"],
            role=user["role"],
        )
        return {
            "access_token": token,
            "token_type": "bearer",
            "role": user["role"],
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/me")
def get_me(current_user: dict = Depends(get_current_user)):
    return {"user": current_user}


@app.get("/admin-check")
def admin_check(current_user: dict = Depends(require_roles("admin", "hr"))):
    return {"message": "Admin/HR access granted", "user": current_user}
