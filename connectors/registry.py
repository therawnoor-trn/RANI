from dataclasses import dataclass
from typing import Callable, Any

@dataclass(frozen=True)
class Capability:
    name: str
    description: str
    risk: str
    input_schema: dict[str, Any]

@dataclass(frozen=True)
class Connector:
    key: str
    display_name: str
    capabilities: tuple[Capability, ...]

class ConnectorRegistry:
    def __init__(self) -> None:
        self._connectors: dict[str, Connector] = {}

    def register(self, connector: Connector) -> None:
        if connector.key in self._connectors:
            raise ValueError(f"Connector already registered: {connector.key}")
        self._connectors[connector.key] = connector

    def get(self, key: str) -> Connector:
        try:
            return self._connectors[key]
        except KeyError as exc:
            raise LookupError(f"Unknown connector: {key}") from exc

    def list_connectors(self) -> list[Connector]:
        return sorted(self._connectors.values(), key=lambda item: item.key)

registry = ConnectorRegistry()
registry.register(Connector(
    key="telegram",
    display_name="Telegram",
    capabilities=(
        Capability("messages.read", "Read messages delivered to the connected bot", "read", {}),
        Capability("messages.send", "Send a message through the connected bot", "send",
                   {"type": "object", "required": ["chat_id", "text"],
                    "properties": {"chat_id": {"type": "string"}, "text": {"type": "string"}}}),
    ),
))
registry.register(Connector(
    key="gmail",
    display_name="Gmail",
    capabilities=(
        Capability("messages.read", "Read authorized Gmail messages", "read", {}),
        Capability("messages.draft", "Create a Gmail draft", "draft",
                   {"type": "object", "required": ["to", "subject", "body"],
                    "properties": {"to": {"type": "string"}, "subject": {"type": "string"},
                                   "body": {"type": "string"}}}),
        Capability("messages.send", "Send an email from the connected account", "send",
                   {"type": "object", "required": ["to", "subject", "body"],
                    "properties": {"to": {"type": "string"}, "subject": {"type": "string"},
                                   "body": {"type": "string"}}}),
    ),
))

registry.register(Connector(
    key="whatsapp_business",
    display_name="WhatsApp Business",
    capabilities=(
        Capability("messages.read", "Read messages delivered through the authorized WhatsApp Business webhook", "read", {}),
        Capability("messages.send", "Send an approved WhatsApp Business message", "send",
                   {"type":"object", "required":["to", "text"], "properties":{"to":{"type":"string"}, "text":{"type":"string"}}}),
    ),
))
