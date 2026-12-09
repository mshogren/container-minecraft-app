from typing import List
from cachetools import func

import strawberry
from strawberry.types import Info
from typing_extensions import Annotated
from cma.modpack import Modpack, ModpackSchemaType
from cma.server import (AddCurseforgeServerInput, AddVanillaServerInput,
                        ServerResponse, ServerSchemaType)
from cma.version import Version

modpack_helper = Modpack()
version_helper = Version()


@strawberry.type(
    name="Query",
    description="The collection of possible queries")
class Query:
    @strawberry.field(
        name="modpack",
        description="A query for a single modpack")
    def modpack(self,
                modpack_id: Annotated[strawberry.ID, strawberry.argument(
            name="modpackId",
            description="the id of the modpack to retrieve")]) -> ModpackSchemaType:
        return modpack_helper.get_modpack(modpack_id)

    @strawberry.field(
        name="modpacks",
        description="A query for a collection of modpacks")
    @func.ttl_cache  # type: ignore
    def modpacks(self,
                 page: Annotated[int, strawberry.argument(
            name="page",
            description="The number of the results page, starting at 0")]
            = 0,
        search: Annotated[str, strawberry.argument(
            name="search",
            description="Text to search for in the modpack names and descriptions")]
            = "") -> List[ModpackSchemaType]:
        return modpack_helper.get_modpacks(page, search)

    @strawberry.field(
        name="server",
        description="A query for a single Minecraft server")
    def server(self, info: Info,
               server_id: Annotated[strawberry.ID, strawberry.argument(
            name="serverId",
            description="The id of the Minecraft server to retrieve")]) -> ServerSchemaType:
        return info.context.server_helper.get_server(server_id)

    @strawberry.field(
        name="servers",
        description="A query for a collection of Minecraft servers")
    def servers(self, info: Info) -> List[ServerSchemaType]:
        return info.context.server_helper.get_servers()

    @strawberry.field(
        name="versions",
        description="A query for a collection of Mincraft game versions")
    @func.ttl_cache  # type: ignore
    def versions(self) -> List[str]:
        return version_helper.get_versions()


@strawberry.type(
    name="Mutation",
    description="The collection of possible mutations")
class Mutation:
    @strawberry.mutation(
        name="addCurseforgeServer",
        description="The mutation used to add a Minecraft server")
    def add_curseforge_server(self, info: Info,
                              server: Annotated[AddCurseforgeServerInput, strawberry.argument(
            name="server",
            description="The AddCurseforgeServerInput used to add a Minecraft "
                        "server")]) -> ServerResponse:
        return info.context.server_helper.add_curseforge_server(server)

    @strawberry.mutation(
        name="addVanillaServer",
        description="The mutation used to add a Minecraft server")
    def add_vanilla_server(self, info: Info,
                           server: Annotated[AddVanillaServerInput, strawberry.argument(
            name="server",
            description="The AddVanillaServerInput used to add a Minecraft "
                        "server")]) -> ServerResponse:
        return info.context.server_helper.add_vanilla_server(server)

    @strawberry.mutation(
        name="startServer",
        description="The mutation used to start an existing Minecraft server")
    def start_server(self, info: Info, server_id: Annotated[strawberry.ID, strawberry.argument(
            name="serverId",
            description="The id of the Minecraft server to start")]) -> ServerResponse:
        return info.context.server_helper.start_server(server_id)

    @strawberry.mutation(
        name="stopServer",
        description="The mutation used to stop an existing Minecraft server")
    def stop_server(self, info: Info, server_id: Annotated[strawberry.ID, strawberry.argument(
            name="serverId",
            description="The id of the Minecraft server to stop")]) -> ServerResponse:
        return info.context.server_helper.stop_server(server_id)


schema = strawberry.Schema(Query, Mutation)
