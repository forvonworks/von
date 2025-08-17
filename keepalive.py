# keepalive.py
# Why: Render Web Services must listen on $PORT. This tiny FastAPI app keeps the port open while your bot runs via long polling.
from fastapi import FastAPI

app = FastAPI()

@app.get("/")
def root():
    return {"status": "ok", "service": "telegram-bot"}
