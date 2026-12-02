from typing import Any

from docker import DockerClient


def original_shape(client: DockerClient, credentials: dict[str, Any] | None) -> None:
    if credentials is not None:
        client.login(
            username=credentials.get("username"),
            password=credentials.get("password"),
            registry=credentials.get("registry_url"),
            reauth=credentials.get("reauth", True),
        )


def controls(client: DockerClient) -> None:
    client.login(username="alice")
    client.login(username=None)
