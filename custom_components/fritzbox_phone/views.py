"""Authenticated delivery of answering machine recordings.

Recordings used to be copied into config/www and served from /local, where
anybody on the network could fetch them without logging in. This view
streams a recording straight from the FRITZ!Box instead, behind Home
Assistant's authentication - the dashboard card obtains a short-lived
signed URL for it (auth/sign_path) so a plain <audio> element can play it.
The box's own session id never leaves the integration.
"""
from __future__ import annotations

from hashlib import sha256
from http import HTTPStatus
import logging
from urllib.parse import urlencode
from xml.etree import ElementTree as ET

from aiohttp import web
from fritzconnection.core.exceptions import FritzConnectionException
import requests

from homeassistant.components.http import HomeAssistantView
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from .api import RecordingTooLarge, redact
from .const import DOMAIN, RECORDING_URL_TEMPLATE, RECORDING_URL_PATTERN

_LOGGER = logging.getLogger(__name__)


def key_digest(message_key: str) -> str:
    """What a recording URL carries instead of the message key.

    The key is date and caller number; a URL is passed on to media players
    and ends up in their logs, so only a digest of it goes in.
    """
    return sha256(message_key.encode()).hexdigest()[:16]


def recording_path(
    entry_id: str, tam_index: int, message_index: int, message_key: str | None = None
) -> str:
    """URL path of a message's recording (needs authentication or a signature).

    The message key makes the view refuse the request when the box has
    renumbered its messages since the path was handed out.
    """
    path = RECORDING_URL_TEMPLATE.format(
        entry_id=entry_id, tam_index=tam_index, message_index=message_index
    )
    if message_key is not None:
        path += "?" + urlencode({"key": key_digest(message_key)})
    return path


def audio_content_type(audio: bytes) -> str:
    """FRITZ!Box recordings are WAV; sniff the common alternatives anyway."""
    if audio[:3] == b"ID3" or audio[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
        return "audio/mpeg"
    if audio[:4] == b"OggS":
        return "audio/ogg"
    return "audio/wav"


class FritzBoxRecordingView(HomeAssistantView):
    """GET /api/fritzbox_phone/recording/<entry_id>/<tam_index>/<message_index>"""

    url = RECORDING_URL_PATTERN
    name = f"api:{DOMAIN}:recording"
    requires_auth = True

    async def get(
        self, request: web.Request, entry_id: str, tam_index: str, message_index: str
    ) -> web.Response:
        hass: HomeAssistant = request.app["hass"]
        entry = hass.config_entries.async_get_entry(entry_id)
        if (
            entry is None
            or entry.domain != DOMAIN
            or entry.state is not ConfigEntryState.LOADED
        ):
            return web.Response(status=HTTPStatus.NOT_FOUND)
        coordinator = entry.runtime_data.coordinator
        if not (tam_index.isdigit() and message_index.isdigit()):
            return web.Response(status=HTTPStatus.BAD_REQUEST)

        try:
            async with coordinator.recording_slots:
                audio = await hass.async_add_executor_job(
                    coordinator.fetch_recording,
                    int(tam_index),
                    int(message_index),
                    request.query.get("key"),
                    True,
                )
        except RecordingTooLarge:
            return web.Response(status=HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
        except ValueError:
            return web.Response(status=HTTPStatus.NOT_FOUND)
        except (
            FritzConnectionException,
            requests.RequestException,
            ET.ParseError,  # the message list came back as HTML (session expired)
            OSError,
        ) as err:
            _LOGGER.debug("Aufnahme konnte nicht geladen werden: %s", redact(err))
            return web.Response(status=HTTPStatus.BAD_GATEWAY)

        return web.Response(
            body=audio,
            content_type=audio_content_type(audio),
            headers={
                "Cache-Control": "private, max-age=300",
                "X-Content-Type-Options": "nosniff",
            },
        )
