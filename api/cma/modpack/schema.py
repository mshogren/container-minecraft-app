from typing import List, Optional

import strawberry


@strawberry.type(
    name="Modpack",
    description="A modpack to be installed in a Minecraft server")
class ModpackSchemaType:
    # pylint: disable=too-few-public-methods
    categories: List[str] = strawberry.field(
        name="categories",
        description="A collection of categories that this modpack is tagged with")
    default_file_id: str = strawberry.field(
        name="defaultFileId",
        description="The id of the default file for this modpack to be installed by a Minecraft "
                    "client user")
    download_count: int = strawberry.field(
        name="downloadCount",
        description="The number of times this modpack has been downloaded")
    id: strawberry.ID = strawberry.field(
        name="id",
        description="The modpack id")
    name: str = strawberry.field(
        name="name",
        description="The name of the modpack")
    summary: str = strawberry.field(
        name="summary",
        description="A summary description of the modpack")
    thumbnail_url: Optional[str] = strawberry.field(
        name="thumbnailUrl",
        description="The URL of an image thumbnail representing the modpack")
    version: Optional[str] = strawberry.field(
        name="version",
        description="The Minecraft game version this modpack is intended to be used with")
    website_url: str = strawberry.field(
        name="websiteUrl",
        description="The URL containing the full information about this modpack")
