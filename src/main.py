import uvicorn

from src.config.env import Config

if __name__ == "__main__":
    uvicorn.run(
        "src.app:get_app",
        host=Config.HOST,
        port=Config.PORT,
        reload=Config.RELOAD,
        log_level=Config.LOG_LEVEL.lower(),
        factory=True,
    )
