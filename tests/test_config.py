import pytest
from pydantic import ValidationError

from static_core.config import Settings


def test_loopback_host_is_default() -> None:
    assert Settings().host == "127.0.0.1"


@pytest.mark.parametrize("host", ["0.0.0.0", "192.168.1.10", "example.com"])
def test_non_loopback_host_is_rejected(host: str) -> None:
    with pytest.raises(ValidationError):
        Settings(host=host)


def test_ollama_url_credentials_are_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(ollama_base_url="http://user:password@localhost:11434")
