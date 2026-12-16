"""Button that marks the call list as seen."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import FritzBoxPhoneCoordinator
from .entity import FritzBoxPhoneEntity
from .runtime import FritzBoxPhoneConfigEntry

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FritzBoxPhoneConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([FritzBoxMarkCallsSeenButton(entry.runtime_data.coordinator, entry)])


class FritzBoxMarkCallsSeenButton(FritzBoxPhoneEntity, ButtonEntity):
    """Sets the "new calls" counter back to zero."""

    _attr_translation_key = "mark_calls_seen"

    def __init__(self, coordinator: FritzBoxPhoneCoordinator, entry: FritzBoxPhoneConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_mark_calls_seen"

    async def async_press(self) -> None:
        sensors = self.coordinator.new_calls_sensors
        if not sensors:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="no_new_calls_sensor")
        for sensor in list(sensors):
            sensor.mark_seen()
