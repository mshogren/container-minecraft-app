import strawberry

from .model import VolumeModel


@strawberry.type(
    name="Volume",
    description="A type that encapsulates the information about a volume bound to a Minecraft "
                "server container")
class Volume:
    # pylint: disable=too-few-public-methods
    name: str = strawberry.field(
        name="name",
        description="The name of the volume")
    source: str = strawberry.field(
        name="source",
        description="The path of the volume on the host")

    def __init__(self, volume: VolumeModel):
        self.name = volume.Name
        self.source = volume.Source
