"""Regolazioni numeriche: sensibilità movimento, audio, immagine."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.number import NumberEntity, NumberEntityDescription, NumberMode
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import VimtagConfigEntry
from .client import VimtagError
from .const import DOMAIN
from .entity import VimtagEntity


def _alert_conf(data: dict[str, Any]) -> dict[str, Any]:
    return (data.get("alert_dev") or {}).get("conf") or {}


def _img_conf(data: dict[str, Any]) -> dict[str, Any]:
    return (data.get("img") or {}).get("conf") or {}


def _mic_conf(data: dict[str, Any]) -> dict[str, Any]:
    confs = (data.get("mic") or {}).get("conf") or []
    return confs[0] if confs else {}


# Ogni scrittura parte dalla configurazione letta in quel momento dalla
# telecamera (che azzera i campi non inviati) e cambia solo il valore scelto.


async def _set_alert(entity: VimtagEntity, field: str, value: int) -> tuple[str, dict]:
    conf = await entity.async_read_current("alert_dev", "conf")
    conf[field] = value
    return "ccm_alert_dev_set", {"conf": conf}


async def _set_img(entity: VimtagEntity, field: str, value: int) -> tuple[str, dict]:
    conf = await entity.async_read_current("img", "conf")
    conf[field] = value
    return "ccm_img_set", {"token": "vs0", "conf": conf}


async def _set_speaker(entity: VimtagEntity, field: str, value: int) -> tuple[str, dict]:
    conf = await entity.async_read_current("speaker", "conf")
    conf[field] = value
    return "ccm_speaker_set", {"conf": conf, "force_persistence": 1}


async def _set_mic(entity: VimtagEntity, field: str, value: int) -> tuple[str, dict]:
    conf = await entity.async_read_current("mic", "conf", 0)
    conf[field] = value
    return "ccm_mic_set", {"conf": conf, "force_persistence": 1}


@dataclass(frozen=True, kw_only=True)
class VimtagNumberDescription(NumberEntityDescription):
    field: str
    read: Callable[[dict[str, Any]], Any]
    write: Callable[[VimtagEntity, str, int], Awaitable[tuple[str, dict]]]


NUMBERS = (
    VimtagNumberDescription(
        key="motion_level", field="motion_level", icon="mdi:motion-sensor",
        native_min_value=0, native_max_value=100, native_step=5,
        entity_category=EntityCategory.CONFIG,
        read=lambda d: _alert_conf(d).get("motion_level"), write=_set_alert,
    ),
    VimtagNumberDescription(
        key="motion_level_night", field="motion_level_night", icon="mdi:motion-sensor",
        native_min_value=0, native_max_value=100, native_step=5,
        entity_category=EntityCategory.CONFIG,
        read=lambda d: _alert_conf(d).get("motion_level_night"), write=_set_alert,
    ),
    VimtagNumberDescription(
        key="audio_level", field="audio_level", icon="mdi:ear-hearing",
        native_min_value=0, native_max_value=100, native_step=5,
        entity_category=EntityCategory.CONFIG,
        read=lambda d: _alert_conf(d).get("audio_level"), write=_set_alert,
    ),
    VimtagNumberDescription(
        key="speaker_volume", field="level", icon="mdi:volume-high",
        native_min_value=0, native_max_value=100, native_step=5,
        entity_category=EntityCategory.CONFIG,
        read=lambda d: ((d.get("speaker") or {}).get("conf") or {}).get("level"),
        write=_set_speaker,
    ),
    VimtagNumberDescription(
        key="mic_level", field="level", icon="mdi:microphone",
        native_min_value=0, native_max_value=100, native_step=5,
        entity_category=EntityCategory.CONFIG,
        read=lambda d: _mic_conf(d).get("level"), write=_set_mic,
    ),
    VimtagNumberDescription(
        key="brightness", field="brightness", icon="mdi:brightness-6",
        native_min_value=0, native_max_value=100, native_step=1,
        entity_category=EntityCategory.CONFIG,
        read=lambda d: _img_conf(d).get("brightness"), write=_set_img,
    ),
    VimtagNumberDescription(
        key="contrast", field="contrast", icon="mdi:contrast-box",
        native_min_value=0, native_max_value=100, native_step=1,
        entity_category=EntityCategory.CONFIG,
        read=lambda d: _img_conf(d).get("contrast"), write=_set_img,
    ),
    VimtagNumberDescription(
        key="saturation", field="color_saturation", icon="mdi:palette",
        native_min_value=0, native_max_value=100, native_step=1,
        entity_category=EntityCategory.CONFIG,
        read=lambda d: _img_conf(d).get("color_saturation"), write=_set_img,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VimtagConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data.coordinator
    async_add_entities(VimtagNumber(coordinator, desc) for desc in NUMBERS)


class VimtagNumber(VimtagEntity, NumberEntity):
    entity_description: VimtagNumberDescription
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator, description: VimtagNumberDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> float | None:
        value = self.entity_description.read(self.coordinator.data or {})
        return float(value) if value is not None else None

    async def async_set_native_value(self, value: float) -> None:
        desc = self.entity_description
        msg_type, body = await desc.write(self, desc.field, int(value))
        await self.async_write(msg_type, body)
        if desc.field == "audio_level":
            # scelta dell'utente: con 0 il suono si toglie dalle sorgenti
            # dell'allarme, sopra 0 si aggiunge
            try:
                changed = await self.coordinator.async_sync_sound_source(int(value))
            except VimtagError as err:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="write_failed",
                    translation_placeholders={"error": str(err)},
                ) from err
            if changed:
                await self.coordinator.async_refresh()
