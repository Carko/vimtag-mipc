"""Interruttori: immagine capovolta e data/ora in sovraimpressione."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import VimtagConfigEntry
from .entity import VimtagEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VimtagConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        [
            VimtagFlip(coordinator, "flip"),
            VimtagOsdTime(coordinator, "osd_time"),
            VimtagAlarm(coordinator, "alarm"),
        ]
    )


class _Base(VimtagEntity, SwitchEntity):
    _attr_entity_category = EntityCategory.CONFIG

    async def _apply(self, on: bool) -> None:
        raise NotImplementedError

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._apply(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._apply(False)


class VimtagFlip(_Base):
    _attr_icon = "mdi:flip-vertical"

    @property
    def is_on(self) -> bool | None:
        info = self.section("misc").get("info") or {}
        return bool(info.get("flip")) if "flip" in info else None

    async def _apply(self, on: bool) -> None:
        info = await self.async_read_current("misc", "info")
        info["flip"] = 1 if on else 0
        await self.async_write("ccm_misc_set", {"info": info})


class VimtagOsdTime(_Base):
    _attr_icon = "mdi:clock-outline"

    @property
    def is_on(self) -> bool | None:
        osd = self.section("osd").get("osd") or {}
        date = osd.get("date") or {}
        if not date:
            return None
        return bool(date.get("date_enable") or date.get("time_enable"))

    async def _apply(self, on: bool) -> None:
        osd = await self.async_read_current("osd", "osd")
        if not isinstance(osd.get("date"), dict):
            raise self._read_failed("osd")
        osd["date"]["date_enable"] = 1 if on else 0
        osd["date"]["time_enable"] = 1 if on else 0
        await self.async_write("ccm_osd_set", {"osd": osd})


class VimtagAlarm(_Base):
    """Azioni di allarme della telecamera (avviso, foto e registrazione al movimento)."""

    _attr_icon = "mdi:shield-alert"
    _attr_entity_category = None

    @property
    def is_on(self) -> bool | None:
        data = self.section("alert_action")
        return bool(data.get("enable")) if "enable" in data else None

    async def _apply(self, on: bool) -> None:
        data = await self.async_read_current("alert_action")
        if not data.get("actions"):
            raise self._read_failed("alert_action")
        body = {
            "enable": 1 if on else 0,
            "actions": [
                {k: v for k, v in action.items() if k != "ret"}
                for action in data["actions"]
            ],
        }
        if data.get("sch"):
            body["sch"] = data["sch"]
        await self.async_write("ccm_alert_action_set", body)
