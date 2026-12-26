from datetime import datetime
from enum import Enum
from typing import List, Optional

import strawberry
from pydantic import BaseModel, Field


@strawberry.enum(
    name="TypeEnum",
    description="An enumeration of the possible Minecraft game types")
class TypeEnum(Enum):
    CURSEFORGE = strawberry.enum_value(
        "CURSEFORGE", description="A Minecraft game running with a CurseForge Modpack")
    FABRIC = strawberry.enum_value(
        "FABRIC", description="A Minecraft game running with the Fabric loader")
    FOLIA = strawberry.enum_value(
        "FOLIA", description="A Minecraft game running with Folia")
    FORGE = strawberry.enum_value(
        "FORGE", description="A Minecraft game running with the Forge loader")
    NEOFORGE = strawberry.enum_value(
        "NEOFORGE", description="A Minecraft game running with the NeoForge loader")
    PAPER = strawberry.enum_value(
        "PAPER", description="A Minecraft game running with Paper")
    PURPUR = strawberry.enum_value(
        "PURPUR", description="A Minecraft game running with Purpur")
    QUILT = strawberry.enum_value(
        "QUILT", description="A Minecraft game running with the Quilt loader")
    SPIGOT = strawberry.enum_value(
        "SPIGOT", description="A Minecraft game running with Spigot")
    VANILLA = strawberry.enum_value(
        "VANILLA", description="A vanilla Minecraft game")


@strawberry.enum(
    name="StatusEnum",
    description="An enumeration of the possible server statuses")
class StatusEnum(Enum):
    AVAILABLE = strawberry.enum_value(
        "AVAILABLE", description="An available server")
    UNAVAILABLE = strawberry.enum_value(
        "UNAVAILABLE", description="An unavailable server")


class EnvironmentModel(BaseModel):
    version: str = Field(default="latest", alias="VERSION")
    type: TypeEnum = Field(alias="TYPE")


class ConfigModel(BaseModel):
    Image: str
    Env: List[str]
    Labels: dict[str, str]


class NetworkSettingsModel(BaseModel):
    Ports: dict


class StateModel(BaseModel):
    StartedAt: datetime
    Status: str


class VolumeModel(BaseModel):
    Name: Optional[str] = '(Unknown)'
    Source: str


class ContainerDetailsModel(BaseModel):
    Created: datetime
    Configuration: ConfigModel = Field(alias="Config")
    Mounts: List[VolumeModel]
    Name: str
    NetworkSettings: NetworkSettingsModel
    State: StateModel
