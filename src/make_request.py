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
import json
from typing import Any
from urllib.parse import parse_qsl, urlsplit

import requests
from soar_sdk.action_results import MakeRequestOutput
from soar_sdk.exceptions import ActionFailure
from soar_sdk.params import MakeRequestParams

from .asset import Asset
from .consts import (
    DEFAULT_TIMEOUT_SECONDS,
    PASTEBIN_BASE_URL,
    PASTEBIN_DOWNLOAD_CHUNK_SIZE,
    PASTEBIN_HOST,
    PASTEBIN_MAX_DOWNLOAD_BYTES,
)
from .helper import get_user_key, is_bad_api_request, redact


# Pastebin API endpoints that take the developer key in the form body
API_PATH_PREFIX = "/api/"
# Endpoints whose user-scoped options (list, delete, userdetails, show_paste) need a user key
USER_KEY_ENDPOINTS = {"/api/api_post.php", "/api/api_raw.php"}
LOGIN_ENDPOINT = "/api/api_login.php"


def _build_url(endpoint: str) -> tuple[str, str]:
    endpoint = endpoint.strip()
    parsed = urlsplit(endpoint)
    if (
        not endpoint
        or parsed.scheme
        or parsed.netloc
        or endpoint.startswith("//")
        or "\\" in endpoint
    ):
        raise ActionFailure(
            "The endpoint must be a path relative to https://pastebin.com, for example '/api/api_post.php'"
        )

    url = f"{PASTEBIN_BASE_URL}/{endpoint.lstrip('/')}"
    split_url = urlsplit(url)
    # Never send the asset credentials anywhere but the PasteBin host.
    if split_url.netloc != PASTEBIN_HOST:
        raise ActionFailure(
            "The endpoint must be a path relative to https://pastebin.com"
        )
    return url, split_url.path


def _parse_headers(raw: str | None) -> dict[str, str]:
    if not raw:
        return {}
    try:
        headers = json.loads(raw)
    except json.JSONDecodeError as e:
        raise ActionFailure("The headers parameter must be a JSON object") from e
    if not isinstance(headers, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in headers.items()
    ):
        raise ActionFailure(
            "The headers parameter must be a JSON object with string keys and values"
        )
    return headers


def _parse_query(raw: str | None) -> dict[str, Any] | str | None:
    if not raw:
        return None
    try:
        query = json.loads(raw)
    except json.JSONDecodeError:
        return raw.lstrip("?")
    if not isinstance(query, dict):
        raise ActionFailure(
            "The query_parameters parameter must be a JSON object or a query string"
        )
    return query


def _parse_form(raw: str | None) -> dict[str, str]:
    """Parse the body as a JSON object or an url-encoded form; Pastebin's API only accepts forms."""
    if not raw:
        return {}
    try:
        body = json.loads(raw)
    except json.JSONDecodeError:
        return dict(parse_qsl(raw, keep_blank_values=True))
    if not isinstance(body, dict):
        raise ActionFailure(
            "The body parameter must be a JSON object or an URL-encoded form, for example 'api_option=list'"
        )
    return {str(k): "" if v is None else str(v) for k, v in body.items()}


def _read_bounded(response: requests.Response) -> str:
    response_bytes = bytearray()
    for chunk in response.iter_content(chunk_size=PASTEBIN_DOWNLOAD_CHUNK_SIZE):
        if len(response_bytes) + len(chunk) > PASTEBIN_MAX_DOWNLOAD_BYTES:
            raise ActionFailure("PasteBin response exceeds the 10 MiB download limit")
        response_bytes.extend(chunk)
    return response_bytes.decode(response.encoding or "utf-8", errors="replace")


def make_request(params: MakeRequestParams, asset: Asset) -> MakeRequestOutput:
    """Call any PasteBin API endpoint, such as the api_post.php 'list', 'delete' and 'userdetails' options, with the asset credentials"""
    # POST requests to /api/ endpoints get the asset's developer key in the form body. Requests to
    # api_post.php and api_raw.php also get a user key, obtained by logging in with the asset username
    # and password, unless the body already holds an 'api_user_key'.
    url, path = _build_url(params.endpoint)
    headers = _parse_headers(params.headers)
    query = _parse_query(params.query_parameters)
    method = params.http_method.upper()

    timeout = params.timeout if params.timeout is not None else DEFAULT_TIMEOUT_SECONDS
    if timeout <= 0:
        raise ActionFailure("The timeout parameter must be greater than zero")

    secrets = [asset.api_dev_key, asset.pastebin_password]
    form = _parse_form(params.body)
    if method == "POST" and path.startswith(API_PATH_PREFIX):
        form["api_dev_key"] = asset.api_dev_key
        if path == LOGIN_ENDPOINT:
            form.setdefault("api_user_name", asset.pastebin_username or "")
            form.setdefault("api_user_password", asset.pastebin_password or "")
        elif (
            path in USER_KEY_ENDPOINTS
            and not form.get("api_user_key")
            and asset.pastebin_username
            and asset.pastebin_password
        ):
            form["api_user_key"] = get_user_key(
                asset.api_dev_key, asset.pastebin_username, asset.pastebin_password
            )
    secrets.extend(
        v for k, v in form.items() if k in ("api_user_key", "api_user_password")
    )

    try:
        with requests.request(
            method,
            url,
            headers=headers,
            params=query,
            data=form or None,
            timeout=timeout,
            verify=params.verify_ssl,
            allow_redirects=False,
            stream=True,
        ) as response:
            status_code = response.status_code
            response_body = redact(_read_bounded(response), secrets)
    except ActionFailure:
        raise
    except Exception as e:
        raise ActionFailure(
            f"Error connecting to server. Details: {redact(str(e), secrets)}"
        ) from e

    if status_code >= 400:
        raise ActionFailure(
            f"Error from server. Status Code: {status_code} Data from server: {response_body}"
        )
    if is_bad_api_request(response_body):
        raise ActionFailure(f"PasteBin rejected the request: {response_body.strip()}")

    return MakeRequestOutput(status_code=status_code, response_body=response_body)
