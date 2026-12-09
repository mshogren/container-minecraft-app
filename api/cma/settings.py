from typing import Optional

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # pylint: disable=too-few-public-methods
    default_image: str = "itzg/minecraft-server"
    allowed_origin: Optional[str] = None
    curseforge_api_key: str = ""
    kubernetes_service_host: Optional[str] = None
    kubernetes_namespace: str = "default"
    authority: str = ""
    client_id: str = ""
    client_secret: Optional[str] = None
