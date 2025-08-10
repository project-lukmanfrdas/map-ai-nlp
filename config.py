import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    # OpenWebUI Configuration
    OPENWEBUI_API_URL: str = os.getenv("OPENWEBUI_API_URL", "http://localhost:3000/api/chat/completions")
    OPENWEBUI_API_KEY: str = os.getenv("OPENWEBUI_API_KEY", "")
    
    # Application Settings
    DEBUG: bool = os.getenv("DEBUG", "true").lower() == "true"
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))
    
    # External APIs
    NOMINATIM_URL: str = os.getenv("NOMINATIM_URL", "https://nominatim.openstreetmap.org/search")
    
    # Timeouts
    REQUEST_TIMEOUT: int = int(os.getenv("REQUEST_TIMEOUT", "30"))
    AI_REQUEST_TIMEOUT: int = int(os.getenv("AI_REQUEST_TIMEOUT", "120"))

    def __init__(self):
        if not self.OPENWEBUI_API_KEY:
            print("WARNING: OPENWEBUI_API_KEY not set!")

settings = Settings()
