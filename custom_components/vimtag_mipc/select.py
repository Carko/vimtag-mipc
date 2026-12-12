"""Modalità giorno/notte."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import VimtagConfigEntry
from .entity import VimtagEntity

OPTIONS = ["auto", "day", "night"]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VimtagConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([VimtagDayNight(entry.runtime_data.coordinator, "day_night")])


class VimtagDayNight(VimtagEntity, SelectEntity):
    _attr_options = OPTIONS
    _attr_icon = "mdi:theme-light-dark"
    _attr_entity_category = EntityCategory.CONFIG

    @property
    def current_option(self) -> str | None:
        mode = (self.section("img").get("conf") or {}).get("mode") or "auto"
        return mode if mode in OPTIONS else "auto"

    async def async_select_option(self, option: str) -> None:
        conf = await self.async_read_current("img", "conf")
        conf["mode"] = option
        await self.async_write("ccm_img_set", {"token": "vs0", "conf": conf})
