import strawberry


@strawberry.type(name="Image",
                 description="The container image used by a Minecraft server")
class Image:
    # pylint: disable=too-few-public-methods
    name: str = strawberry.field(
        name="name",
        description="The name of the container image")
    tag: str = strawberry.field(
        name="tag",
        description="The tag of the container image")

    def __init__(self, image: str):
        parts = image.split(":")
        self.name = parts[0]
        self.tag = (parts[1]
                    if len(parts) > 1 and len(parts[1]) > 0 else "latest")
