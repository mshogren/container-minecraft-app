from __future__ import annotations

from datetime import datetime
from typing import Annotated, List, Union

import strawberry

from .image import Image
from .model import StatusEnum, TypeEnum
from .port import Port
from .volume import Volume


@strawberry.type(
    name="Server",
    description="A Minecraft server container")
class ServerSchemaType:
    # pylint: disable=too-few-public-methods
    created: datetime = strawberry.field(
        name="created",
        description="The date/time the server container was created")
    game_version: str = strawberry.field(
        name="gameVersion",
        description="The Minecraft game version that the server container is running")
    id: strawberry.ID = strawberry.field(
        name="id",
        description="The id of the server container")
    image: Image = strawberry.field(
        name="image",
        description="The image used by the server container")
    name: str = strawberry.field(
        name="name",
        description="The name of the server container")
    owner: str = strawberry.field(
        name="owner",
        description="The owner of the server container")
    ports: List[Port] = strawberry.field(
        name="ports",
        description="A collections of ports published by the server container")
    started: datetime = strawberry.field(
        name="started",
        description="The date/time the server container was last started")
    status: StatusEnum = strawberry.field(
        name="status",
        description="The status of the server container")
    type: TypeEnum = strawberry.field(
        name="type",
        description="The type of Minecraft game the the server container is running")
    volumes: List[Volume] = strawberry.field(
        name="volumes",
        description="A collection of volumes bound to the server container")


@strawberry.input(
    name="AddVanillaServerInput",
    description="A type that encapsulates the information required by the addVanillaServer "
                "mutation")
class AddVanillaServerInput:
    # pylint: disable=too-few-public-methods
    name: str = strawberry.field(
        name="name",
        description="The name of the Minecraft Server to be added")
    version: str = strawberry.field(
        name="version",
        description="The version of the Minecraft Server to be added")


@strawberry.input(
    name="AddCurseforgeServerInput",
    description="A type that encapsulates the information required by the addCurseforgeServer "
                "mutation")
class AddCurseforgeServerInput:
    # pylint: disable=too-few-public-methods
    modpack_id: str = strawberry.field(
        name="modpackId",
        description="The modpack id")
    name: str = strawberry.field(
        name="name",
        description="The name of the Minecraft Server to be added")


@strawberry.type(
    name="ServerSuccess",
    description="A type that encapsulates the information returned by successful Server mutation")
class ServerSuccess:
    # pylint: disable=too-few-public-methods
    server: ServerSchemaType = strawberry.field(
        name="server",
        description="The details of the Minecraft server added by the Server mutation")


@strawberry.type(
    name="ServerError",
    description="A type that encapsulates error information returned by the Server mutation")
class ServerError:
    # pylint: disable=too-few-public-methods
    error: str = strawberry.field(
        name="error",
        description="An error return by the Server mutation")


ServerResponse = Annotated[Union[ServerSuccess, ServerError], strawberry.union(
    name="ServerResponse",
    description="A union type used for returning the result of the Server mutation")]
