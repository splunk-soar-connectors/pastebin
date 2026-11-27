# Copyright (c) 2019-2026 Splunk Inc.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software distributed under
# the License is distributed on an "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND,
# either express or implied. See the License for the specific language governing permissions
# and limitations under the License.
import re
from datetime import UTC
from urllib.parse import urlparse

from bs4 import BeautifulSoup
from soar_sdk.abstract import SOARClient
from soar_sdk.action_results import ActionOutput, OutputField
from soar_sdk.app import App
from soar_sdk.exceptions import ActionFailure
from soar_sdk.logging import getLogger
from soar_sdk.params import Param, Params

from .asset import Asset
from .consts import (
    GET_PASTE_DATA_URL,
    PASTEBIN_CONNECTION_MESSAGE,
    PASTEBIN_CONNECTIVITY_FAIL_MESSAGE,
    PASTEBIN_CONNECTIVITY_PASS_MESSAGE,
    PASTEBIN_CREATING_PASTE_URL,
    PASTEBIN_EXPIRE_DATE_DICT,
    PASTEBIN_FORMAT_DICT,
    PASTEBIN_HOST,
    PASTEBIN_ID_PATTERN,
    PASTEBIN_PASTE_URL,
    PASTEBIN_PRIVATE_DICT,
    PASTEBIN_REMOVED_PAGE_TITLE,
)
from .helper import get_bounded_text, get_user_key, post_form
from .make_request import make_request


logger = getLogger()


app = App(
    name="PasteBin",
    app_type="information",
    logo="logo_pastebin.svg",
    logo_dark="logo_pastebin_dark.svg",
    product_vendor="PasteBin",
    product_name="PasteBin",
    publisher="Splunk",
    appid="4cf1ba95-2779-4d40-831a-1e47682ada5f",
    fips_compliant=True,
    asset_cls=Asset,
)


@app.test_connectivity()
def test_connectivity(soar: SOARClient, asset: Asset) -> None:
    """Validate the developer key, username, and password using PasteBin's read-only login endpoint"""
    logger.info(PASTEBIN_CONNECTION_MESSAGE)

    if not asset.pastebin_username or not asset.pastebin_password:
        raise ActionFailure(
            "Pastebin username and password are required for the read-only connectivity test"
        )

    try:
        get_user_key(
            asset.api_dev_key, asset.pastebin_username, asset.pastebin_password
        )
    except ActionFailure:
        logger.info(PASTEBIN_CONNECTIVITY_FAIL_MESSAGE)
        raise

    logger.info(PASTEBIN_CONNECTIVITY_PASS_MESSAGE)


class GetDataParams(Params):
    paste_url: str = Param(
        description="HTTPS PasteBin paste URL (for example, https://pastebin.com/AbCd1234)",
        required=True,
        primary=True,
        cef_types=["url"],
    )


class GetDataOutput(ActionOutput):
    author: str | None = OutputField(example_values=["Guest"])
    creation_time: str | None = OutputField(example_values=["2016-12-30 18:57:49 UTC"])
    paste_data: str | None = OutputField(example_values=["PasteBin text"])
    pasteid: str | None = OutputField(example_values=["caCMuQtT"])
    title: str | None = OutputField(example_values=["Phantom Test Paste"])
    vault_id: str | None = OutputField(
        example_values=[
            "8f34774262c4bcda0b2161f0ba34af8e80aa1bd9",  # pragma: allowlist secret
        ]
    )


def _paste_id_from_url(paste_url: str) -> str:
    """Return the paste ID of an HTTPS pastebin.com paste URL, or raise ActionFailure."""
    try:
        parsed_url = urlparse(paste_url)
        path_parts = [part for part in parsed_url.path.split("/") if part]
        valid = (
            parsed_url.scheme.lower() == "https"
            and parsed_url.hostname == PASTEBIN_HOST
            and parsed_url.port in (None, 443)
            and parsed_url.username is None
            and parsed_url.password is None
            and not parsed_url.query
            and not parsed_url.fragment
            and len(path_parts) == 1
            and re.fullmatch(PASTEBIN_ID_PATTERN, path_parts[0]) is not None
        )
    except ValueError:
        valid = False
    if not valid:
        raise ActionFailure(
            "Unable to get paste id from the URL. Please provide valid 'paste url' parameter. URL must be an HTTPS PasteBin paste URL"
        )
    return path_parts[0]


def _convert_to_utc(time_text: str) -> str:
    # dateutil is imported here so packaging can import the app without the runtime dependencies
    from dateutil.parser import parse  # noqa: PLC0415

    parsed = parse(time_text, tzinfos={"CDT": -18000, "CST": -21600})
    return parsed.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S %Z")


@app.view_handler(template="pastebin_display_paste.html")
def display_paste(outputs: list[GetDataOutput]) -> dict:
    """Render the paste details and data for the 'get data' action."""
    return {"results": [output.model_dump() for output in outputs]}


@app.action(
    description="Download, parse, and save a paste from PasteBin",
    action_type="investigate",
    read_only=True,
    view_handler=display_paste,
)
def get_data(params: GetDataParams, soar: SOARClient, asset: Asset) -> GetDataOutput:
    """Download, parse, and save a paste from PasteBin."""
    pasteid = _paste_id_from_url(params.paste_url)

    logger.info(f"Fetching paste with ID {pasteid}")
    page = get_bounded_text(PASTEBIN_PASTE_URL.format(pasteid))

    try:
        soup = BeautifulSoup(page, "html.parser")
        if soup.title is not None and soup.title.string == PASTEBIN_REMOVED_PAGE_TITLE:
            soar.set_message("File added to vault successfully")
            return GetDataOutput(
                pasteid=pasteid,
                creation_time="N/A",
                author="N/A",
                title="This page has been removed!",
                paste_data=(
                    "This page is no longer available. It has either expired,\n"
                    " been removed by its creator, or removed by one of the Pastebin staff."
                ),
            )

        paste_title = soup.find("div", class_="info-top").h1.string
        username_div = soup.find("div", class_="username")
        paste_author = (
            username_div.a.string
            if username_div is not None and username_div.a
            else "Guest"
        )
        paste_time = _convert_to_utc(soup.find("div", class_="date").span["title"])
    except Exception as e:
        raise ActionFailure(f"Failed to download paste: {e!s}") from e

    paste_data = get_bounded_text(GET_PASTE_DATA_URL.format(pasteid))

    logger.info("Saving paste to vault...")
    file_name = f"{pasteid}.txt"
    try:
        vault_id = soar.vault.create_attachment(
            soar.get_executing_container_id(), paste_data, file_name
        )
    except Exception as e:
        raise ActionFailure(
            f"Unable to add file to the vault for attachment name: {file_name}. Error: {e!s}"
        ) from e

    soar.set_message("File added to vault successfully")
    return GetDataOutput(
        pasteid=pasteid,
        creation_time=paste_time,
        author=paste_author,
        title=paste_title,
        paste_data=paste_data,
        vault_id=vault_id,
    )


class CreatePasteParams(Params):
    paste_text: str = Param(description="PasteBin text to paste", required=True)
    paste_title: str | None = Param(description="PasteBin title to paste")
    paste_format: str | None = Param(
        description="PasteBin format to paste",
        value_list=list(PASTEBIN_FORMAT_DICT),
    )
    paste_exposure: str | None = Param(
        description="PasteBin paste to be marked as public, private, or unlisted",
        value_list=list(PASTEBIN_PRIVATE_DICT),
        default="Public",
    )
    paste_expiration: str | None = Param(
        description="PasteBin paste expiration time",
        value_list=list(PASTEBIN_EXPIRE_DATE_DICT),
        default="Never",
    )
    paste_as_user: bool | None = Param(description="Paste as user")


class CreatePasteOutput(ActionOutput):
    url: str = OutputField(
        column_name="Paste URL",
        cef_types=["url"],
        example_values=["https://pastebin.com/caCMuQtT"],
    )
    # Declared by the legacy manifest; PasteBin's create API only returns the URL.
    author: str | None = OutputField(example_values=["Guest"])
    creation_time: str | None = OutputField(example_values=["2022-07-04 09:25:27 UTC"])
    paste_data: str | None = OutputField(example_values=["PasteBin text"])
    pasteid: str | None = OutputField(example_values=["caCMuQtT"])
    title: str | None = OutputField(example_values=["PasteBin title"])


def _lookup(value: str | None, mapping: dict, param_name: str) -> str:
    if not value:
        return ""
    if value not in mapping:
        raise ActionFailure(f"Please provide valid value for '{param_name}' parameter")
    return str(mapping[value])


@app.action(
    description="Create a paste from PasteBin",
    action_type="generic",
    read_only=False,
    render_as="table",
)
def create_paste(
    params: CreatePasteParams, soar: SOARClient, asset: Asset
) -> CreatePasteOutput:
    """Create a paste on PasteBin, as a guest or as the configured user."""
    paste_as_user = bool(params.paste_as_user)
    exposure = params.paste_exposure or ""

    # Validate every value-list parameter before any call to PasteBin
    paste_format = _lookup(params.paste_format, PASTEBIN_FORMAT_DICT, "paste format")
    paste_private = _lookup(exposure, PASTEBIN_PRIVATE_DICT, "paste exposure")
    paste_expire_date = _lookup(
        params.paste_expiration, PASTEBIN_EXPIRE_DATE_DICT, "paste expiration"
    )

    user_key = ""
    if paste_as_user or exposure == "Private":
        if not asset.pastebin_username or not asset.pastebin_password:
            raise ActionFailure(
                "Please provide pastebin username and password in asset configuration parameters to create paste as a user"
            )
        if exposure == "Private" and not paste_as_user:
            raise ActionFailure(
                "Pasting private as guest is not supported. "
                "Please checkbox 'paste as user' parameter in create_paste action to set the exposure of the paste as private"
            )
        user_key = get_user_key(
            asset.api_dev_key, asset.pastebin_username, asset.pastebin_password
        )

    payload = {
        "api_dev_key": asset.api_dev_key,
        "api_paste_code": params.paste_text,
        "api_option": "paste",
        "api_user_key": user_key,
        "api_paste_name": params.paste_title or "",
        "api_paste_format": paste_format,
        "api_paste_private": paste_private,
        "api_paste_expire_date": paste_expire_date,
    }

    logger.debug("Creating paste...")
    link = post_form(
        PASTEBIN_CREATING_PASTE_URL,
        payload,
        secrets=(asset.api_dev_key, asset.pastebin_password, user_key),
    )

    soar.set_message("Paste created successfully")
    return CreatePasteOutput(url=link)


app.make_request()(make_request)


if __name__ == "__main__":
    app.cli()
