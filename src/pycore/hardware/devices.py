"""Simple virtual device abstraction and registry."""

from dataclasses import dataclass, field


@dataclass
class Device:
    """A named virtual device with explicit online/offline state."""

    name: str
    kind: str
    online: bool = True
    metadata: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.name.strip() or not self.kind.strip():
            raise ValueError("Device name and kind must be non-empty.")


class DeviceRegistry:
    """Register uniquely named virtual devices for inspection."""

    def __init__(self) -> None:
        self._devices: dict[str, Device] = {}

    def register(self, device: Device) -> None:
        if device.name in self._devices:
            raise ValueError(f"Device is already registered: {device.name}")
        self._devices[device.name] = device

    def get(self, name: str) -> Device:
        try:
            return self._devices[name]
        except KeyError as error:
            raise KeyError(f"Unknown virtual device: {name}") from error

    def inspect(self) -> tuple[Device, ...]:
        return tuple(self._devices.values())
