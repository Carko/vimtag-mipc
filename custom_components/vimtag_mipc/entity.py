"""Base comune per le entità della telecamera."""

from __future__ import annotations

import copy
from typing import Any

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .client import VimtagError
from .const import DOMAIN
from .coordinator import VimtagCoordinator


class VimtagEntity(CoordinatorEntity[VimtagCoordinator]):
    """Entità legata al dispositivo telecamera."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: VimtagCoordinator, key: str) -> None:
        super().__init__(coordinator)
        device_id = coordinator.client.device_id.lower()
        self._attr_translation_key = key
        self._attr_unique_id = f"{device_id}_{key}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, device_id)})

    def section(self, name: str) -> dict:
        return (self.coordinator.data or {}).get(name) or {}

    async def async_read_current(self, section: str, *path: str | int) -> Any:
        """Impostazioni attuali lette adesso dalla telecamera, da rimandare modificate.

        La telecamera azzera i campi che non riceve: si scrive solo partendo da
        ciò che è stato letto. Se la lettura non riesce non si scrive niente.
        """
        try:
            value: Any = await self.coordinator.async_read_section(section)
        except VimtagError as err:
            raise self._read_failed(section) from err
        for key in path:
            try:
                value = value[key]
            except (KeyError, IndexError, TypeError):
                raise self._read_failed(section) from None
        if not value:
            raise self._read_failed(section)
        return copy.deepcopy(value)

    @staticmethod
    def _read_failed(section: str) -> HomeAssistantError:
        return HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="read_failed",
            translation_placeholders={"section": section},
        )

    async def async_write(self, msg_type: str, body: dict[str, Any]) -> None:
        """Invia una modifica e rilegge lo stato."""
        try:
            await self.coordinator.client.async_request(msg_type, body)
        except VimtagError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="write_failed",
                translation_placeholders={"error": str(err)},
            ) from err
        await self.coordinator.async_refresh()

