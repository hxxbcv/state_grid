"""国家电网集成：手动刷新按钮。

点一下强制刷新一次国网数据（force_refresh=True），成功后 12 小时计时从点击时刻重新开始。
"""
from __future__ import annotations

import time

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, VERSION
from .data_client import StateGridDataClient
from .utils.logger import LOGGER


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """创建手动刷新按钮实体。"""
    data_client: StateGridDataClient = hass.data[DOMAIN]
    async_add_entities([StateGridRefreshButton(data_client, entry.entry_id)])


class StateGridRefreshButton(ButtonEntity):
    """强制刷新一次国网数据。"""

    _attr_has_entity_name = True
    _unrecorded_attributes = frozenset({"last_refresh", "fetch_ok"})

    def __init__(self, data_client: StateGridDataClient, entry_id: str) -> None:
        self._data_client = data_client
        self._entry_id = entry_id
        self._attr_name = "刷新数据"
        self._attr_unique_id = entry_id + "-refresh"
        self._attr_icon = "mdi:refresh"
        self._last_refresh = None
        self._attr_device_info = {
            "name": "国家电网 刷新",
            "identifiers": {(DOMAIN, "state_grid_refresh_" + entry_id)},
            "sw_version": VERSION,
            "manufacturer": "国家电网",
        }

    async def async_press(self) -> None:
        """按钮按下：强制刷新一次。"""
        try:
            await self._data_client.refresh_data(force_refresh=True)
        except Exception as exc:  # noqa: BLE001
            LOGGER.warning("手动刷新失败：%s %s", type(exc).__name__, str(exc)[:120])
            raise HomeAssistantError("国家电网手动刷新失败，详见日志") from exc
        if not getattr(self._data_client, "fetch_ok", 0):
            raise HomeAssistantError("国家电网手动刷新未取到数据，详见日志")
        self._last_refresh = int(time.time())
        coordinator = getattr(self._data_client, "coordinator", None)
        if coordinator is not None:
            try:
                coordinator.async_set_updated_data(self._data_client.get_door_account())
            except Exception as exc:  # noqa: BLE001
                LOGGER.warning("手动刷新后通知实体失败：%s %s", type(exc).__name__, str(exc)[:120])

    @property
    def extra_state_attributes(self):
        """最近一次手动刷新时间与成功取数格数。"""
        return {
            "last_refresh": self._last_refresh,
            "fetch_ok": getattr(self._data_client, "fetch_ok", 0),
        }
