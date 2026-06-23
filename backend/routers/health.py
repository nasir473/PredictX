from datetime import datetime
from fastapi import APIRouter

router = APIRouter(
    prefix="/health",
    tags=["system"]
)

@router.get("")
def check_health():
    """System health check endpoint.
    
    Returns:
        dict: Standard JSON payload indicating service status and server time.
    """
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }
