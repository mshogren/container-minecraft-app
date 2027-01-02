from typing import Optional

from pydantic import model_validator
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

    @model_validator(mode="after")
    def authority_requires_client_id(self):
        if self.authority and not self.client_id:
            raise ValueError("client_id is required when authority is set")
        return self
