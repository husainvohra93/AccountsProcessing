"""
Startup script — reads all config from .env and launches the app.
Usage: python run.py
"""

import os
import uvicorn
from dotenv import load_dotenv

load_dotenv()

host  = os.getenv("HOST",  "0.0.0.0")
port  = int(os.getenv("PORT", "8501"))
debug = os.getenv("DEBUG", "false").lower() == "true"

if __name__ == "__main__":
    print(f"\nF VOHRA & CO. — Bank Statement Processor")
    print(f"Starting on http://{host}:{port}\n")
    uvicorn.run(
        "app.main:app",
        host=host,
        port=port,
        reload=debug,
    )
