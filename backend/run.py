import os

import uvicorn

if __name__ == "__main__":
    reload_enabled = os.getenv("RESTYLE_API_RELOAD", "false").lower() == "true"
    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", "8000"))
    uvicorn.run("app.main:app", host=host, port=port, reload=reload_enabled)
