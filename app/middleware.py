import time
from fastapi import Request
from fastapi.middleware.cors import CORSMiddleware


def setup_middleware(app):
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"]
    )

    @app.middleware("http")
    async def log_requwsts(request: Request, call_next):
        start_time = time.time()
        response = await call_next(request)
        process_time = time.time() - start_time
        response.headers["X-Process-Time"] = str(process_time)
        print(
            f"Request to {request.url.path} processed in {process_time:.4f} seconds")
        return response
