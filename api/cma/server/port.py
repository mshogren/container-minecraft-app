from typing import Optional

import strawberry

from ..messages import describe


def parse_host_ports(host_ports) -> Optional[int]:
    if isinstance(host_ports, list):
        return next(
            (x.get("HostPort") for x in host_ports
             if not x.get("HostPort") is None),
            None)
    return None


@ strawberry.type(description=describe("schema.Port.description"))
class Port:
    # pylint: disable=too-few-public-methods
    host_port: Optional[int] = strawberry.field(
        description=describe("schema.Port.hostPort.description"))
    port: str = strawberry.field(
        description=describe("schema.Port.port.description"))

    def __init__(self, port: str, host_ports):
        self.port = port
        self.host_port = parse_host_ports(host_ports)
