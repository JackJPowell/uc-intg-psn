"""
PSN Integration Driver.

:copyright: (c) 2025 by Jack Powell.
:license: Mozilla Public License Version 2.0, see LICENSE for more details.
"""

import asyncio
import logging
import os

from ucapi.entity import Entity
from ucapi_framework import BaseConfigManager, BaseIntegrationDriver, get_config_path

from const import PSNConfig
from media_player import PSNMediaPlayer
from psn import PSNAccount
from remote_control import PSNRemote
from selection import PSNSelect
from sensor import (
    PSNAuthenticationSensor,
    PSNDiagnosticSensor,
    PSNGameStatisticsSensor,
    PSNSensor,
)
from setup_flow import PSNSetupFlow
from switch import PSNSwitch

_LOG = logging.getLogger("driver")


def entities_for_device(config: PSNConfig, device: PSNAccount) -> list[Entity]:
    """Keep original IDs, with framework sub-entity IDs for additional metrics."""
    entities: list[Entity] = [
        PSNMediaPlayer(config, device),
        PSNSensor(config, device),
        PSNAuthenticationSensor(config, device),
    ]
    for kind in PSNDiagnosticSensor.TYPES:
        if kind in {"active_title_id", "connection", "psn_health"} or device.has_psn:
            entities.append(PSNDiagnosticSensor(config, device, kind))
    if device.has_psn:
        entities.extend(PSNGameStatisticsSensor(config, device, kind) for kind in PSNGameStatisticsSensor.TYPES)
    if device.has_control:
        entities.extend(
            [
                PSNSwitch(config, device),
                PSNRemote(config, device),
                PSNSelect(config, device),
            ]
        )
    return entities


class PSNIntegrationDriver(BaseIntegrationDriver):
    """Resolve the original authentication sensor without renaming its entity."""

    def device_from_entity_id(self, entity_id: str) -> str | None:
        parsed = super().device_from_entity_id(entity_id)
        if (
            parsed
            and self.get_device_config(parsed) is None
            and entity_id.startswith("sensor.")
            and parsed.endswith("_authentication")
        ):
            base = parsed.removesuffix("_authentication")
            if self.get_device_config(base) is not None:
                return base
        return parsed


async def main() -> None:
    """Start the Remote Two integration driver."""
    logging.basicConfig()

    level = os.getenv("UC_LOG_LEVEL", "DEBUG").upper()
    logging.getLogger("psn").setLevel(level)
    logging.getLogger("driver").setLevel(level)
    logging.getLogger("setup_flow").setLevel(level)
    logging.getLogger("media_player").setLevel(level)
    logging.getLogger("sensor").setLevel(level)

    driver = PSNIntegrationDriver(
        device_class=PSNAccount,
        entity_classes=[entities_for_device],
        driver_id="psn_driver",
    )

    driver.config_manager = BaseConfigManager(
        get_config_path(driver.api.config_dir_path),
        driver.on_device_added,
        driver.on_device_removed,
        config_class=PSNConfig,
    )

    await driver.register_all_device_instances()

    setup_handler = PSNSetupFlow.create_handler(driver)
    await driver.api.init("driver.json", setup_handler)

    await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())
