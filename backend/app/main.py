import asyncio
import os
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from routes import health, alerts, decisions, dispositions, healing
from contextlib import asynccontextmanager
from utils.exceptions import ExceptionBase
from log import logger
import agent_client
from services import consolidation


@asynccontextmanager
async def lifespan(app: FastAPI):
    await agent_client.startup()
    self_healing_consolidation_task = asyncio.create_task(consolidation.scheduler_loop())
    logger.info("Sift Application is starting...")
    yield
    self_healing_consolidation_task.cancel()
    try:
        await self_healing_consolidation_task
    except asyncio.CancelledError:
        pass
    await agent_client.shutdown()
    logger.info("Sift Application is shutting down...")
    

app = FastAPI(title="Sift API", 
                version="1.0.0",
                openapi_url="",
                root_path="/api/v1",
                lifespan=lifespan)

# allow local dev frontend and the Cloud Run-assigned origin
origins = ["http://localhost:5173"]
if frontend_origin := os.getenv("FRONTEND_ORIGIN"):
    origins.append(frontend_origin)

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(alerts.router)
app.include_router(decisions.router)
app.include_router(dispositions.router)
app.include_router(healing.router)

@app.exception_handler(ExceptionBase)
async def exception_handler(request: Request, exc: ExceptionBase):
    return JSONResponse(
        status_code=exc.status_code,
        content={"message":exc.message},
    )