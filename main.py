from fastapi import FastAPI, HTTPException
from database import get_connection

app = FastAPI(title="EMS Backend")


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