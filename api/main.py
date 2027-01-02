from functools import cached_property
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from strawberry.fastapi import BaseContext, GraphQLRouter
from starlette.requests import HTTPConnection

from cma.auth import AuthError, get_payload, get_token
from cma.schema import schema
from cma.server.docker_server import DockerServer
from cma.server.kube_server import KubernetesServer
from cma.settings import Settings


APP_PATH = Path("../app").resolve()


class CustomContext(BaseContext):
    # pylint: disable=too-few-public-methods
    def __init__(self, user: Optional[dict] = None):
        super().__init__()
        self.user = user

    @cached_property
    def server_helper(self):
        is_kubernetes = bool(Settings().kubernetes_service_host)
        return KubernetesServer(
            self.user) if is_kubernetes else DockerServer(
            self.user)


def custom_context_dependency(request: HTTPConnection) -> CustomContext:
    settings = Settings()
    if not settings.authority:
        return CustomContext()
    try:
        token = get_token(request.headers.get("Authorization"))
        user = get_payload(token, settings.authority, settings.client_id)
    except AuthError as error:
        raise HTTPException(status_code=error.status_code,
                            detail=error.error) from error
    return CustomContext(user)


async def get_context(custom_context=Depends(custom_context_dependency)):
    return custom_context


graphql_app = GraphQLRouter(schema, context_getter=get_context)

app = FastAPI()

ORIGIN = Settings().allowed_origin
if ORIGIN:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[ORIGIN],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

app.include_router(graphql_app, prefix="/graphql")


class RuntimeConfig(BaseModel):
    """The settings the browser needs, and nothing else."""

    authority: str
    client_id: str
    client_secret: Optional[str] = None


@app.get('/config.js', include_in_schema=False)
def config() -> JSONResponse:
    """Runtime configuration for the frontend.

    Built as a JSON response rather than by string concatenation: the previous
    version would have produced invalid JSON for any value containing a quote,
    and quietly appended a trailing space to client_secret.
    """
    settings = Settings()
    return JSONResponse(
        RuntimeConfig(
            authority=settings.authority,
            client_id=settings.client_id,
            client_secret=settings.client_secret,
        ).model_dump(exclude_none=True))


@app.get('/{resource:path}', include_in_schema=False)
def static(resource: str):
    file_name = "index.html" if "." not in resource else resource
    # resolve() collapses ".." and symlinks, so a request such as
    # /..%2f..%2f..%2fetc%2fpasswd cannot escape the app directory
    path = (APP_PATH / file_name).resolve()
    if not path.is_relative_to(APP_PATH) or not path.is_file():
        raise HTTPException(status_code=404)
    return FileResponse(path=path)


app.mount("/", StaticFiles(directory=str(APP_PATH), html=True), name="app")
