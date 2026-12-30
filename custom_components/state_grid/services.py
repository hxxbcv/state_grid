"""国家电网集成：服务。"""
from __future__ import annotations

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .const import DOMAIN
from .utils.logger import LOGGER

SERVICE_REFRESH = "refresh"


async def async_setup_services(hass: HomeAssistant) -> None:
    """注册 state_grid.refresh 服务（处理器每次从 hass.data 取当前 data_client）。"""
    if hass.services.has_service(DOMAIN, SERVICE_REFRESH):
        return

    async def _handle_refresh(call: ServiceCall) -> None:
        data_client = hass.data.get(DOMAIN)
        if data_client is None:
            raise HomeAssistantError("国家电网集成尚未加载")
        try:
            await data_client.refresh_data(force_refresh=True)
        except Exception as exc:  # noqa: BLE001
            LOGGER.warning("手动刷新失败：%s %s", type(exc).__name__, str(exc)[:120])
            raise HomeAssistantError("国家电网手动刷新失败，详见日志") from exc
        if not getattr(data_client, "fetch_ok", 0):
            raise HomeAssistantError("国家电网手动刷新未取到数据，详见日志")
        coordinator = getattr(data_client, "coordinator", None)
        if coordinator is not None:
            try:
                coordinator.async_set_updated_data(data_client.get_door_account())
            except Exception as exc:  # noqa: BLE001
                LOGGER.warning("手动刷新后通知实体失败：%s %s", type(exc).__name__, str(exc)[:120])

    hass.services.async_register(DOMAIN, SERVICE_REFRESH, _handle_refresh)


async def async_remove_legacy_button(hass: HomeAssistant, entry_id: str) -> None:
    """移除 0.9.22 引入的「刷新数据」按钮实体及其设备（0.9.23 起改为服务）。"""
    ent_reg = er.async_get(hass)
    uid = entry_id + "-refresh"
    entity_id = ent_reg.async_get_entity_id("button", DOMAIN, uid)
    if entity_id:
        ent_reg.async_remove(entity_id)
        LOGGER.info("已移除旧的手动刷新按钮实体 %s", entity_id)
    dev_reg = dr.async_get(hass)
    device = dev_reg.async_get_device({(DOMAIN, "state_grid_refresh_" + entry_id)})
    if device is not None:
        dev_reg.async_remove_device(device.id)
        LOGGER.info("已移除旧的手动刷新按钮设备 %s", device.id)
