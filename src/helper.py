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
from collections.abc import Iterable

import requests
from bs4 import BeautifulSoup
from soar_sdk.exceptions import ActionFailure

from .consts import (
    DEFAULT_TIMEOUT_SECONDS,
    GET_USER_KEY_URL,
    PASTEBIN_BAD_API_REQUEST,
    PASTEBIN_DOWNLOAD_CHUNK_SIZE,
    PASTEBIN_DOWNLOAD_TOO_LARGE_MESSAGE,
    PASTEBIN_MAX_DOWNLOAD_BYTES,
)


FORM_HEADERS = {"Content-Type": "application/x-www-form-urlencoded"}


def redact(text: str, secrets: Iterable[str | None]) -> str:
    """Replace every non-empty secret in text with a placeholder."""
    for secret in secrets:
        if secret:
            text = text.replace(secret, "[REDACTED]")
    return text


def html_error_text(response: requests.Response) -> str:
    """Return the readable text of an HTML error page, without scripts, styles or navigation."""
    try:
        soup = BeautifulSoup(response.text, "html.parser")
        for element in soup(["script", "style", "footer", "nav"]):
            element.extract()
        return "\n".join(line.strip() for line in soup.text.split("\n") if line.strip())
    except Exception:
        return "Cannot parse error details"


def _error_details(response: requests.Response) -> str:
    status_code = response.status_code
    if status_code == 500:
        return "Internal Server Error"
    if "html" in response.headers.get("Content-Type", "") and status_code in (403, 404):
        return html_error_text(response)
    return response.text


def is_bad_api_request(text: str) -> bool:
    """Pastebin reports API errors as HTTP 200 with a 'Bad API request, ...' body."""
    return text.strip().startswith(PASTEBIN_BAD_API_REQUEST)


def post_form(
    url: str, data: dict[str, str], secrets: Iterable[str | None] = ()
) -> str:
    """POST a form to the Pastebin API and return the response text.

    Raises ActionFailure on connection errors, HTTP errors, and Pastebin's
    HTTP 200 "Bad API request" errors. Secrets are redacted from every message.
    """
    secrets = list(secrets)
    try:
        response = requests.post(
            url,
            headers=FORM_HEADERS,
            data=data,
            timeout=DEFAULT_TIMEOUT_SECONDS,
            allow_redirects=False,
        )
    except Exception as e:
        raise ActionFailure(
            f"Error connecting to server. Details: {redact(str(e), secrets)}"
        ) from e

    # Redirects are not followed, so a 3xx is not a PasteBin API result
    if not 200 <= response.status_code < 300:
        details = redact(_error_details(response), secrets)
        raise ActionFailure(
            f"Status Code: {response.status_code}. Data from server:\n{details}\n"
        )

    text = response.text.strip()
    if is_bad_api_request(text):
        raise ActionFailure(f"PasteBin rejected the request: {redact(text, secrets)}")
    return text


def get_user_key(api_dev_key: str, username: str, password: str) -> str:
    """Log in to Pastebin and return the session user key."""
    return post_form(
        GET_USER_KEY_URL,
        {
            "api_dev_key": api_dev_key,
            "api_user_name": username,
            "api_user_password": password,
        },
        secrets=(api_dev_key, password),
    )


def get_bounded_text(url: str) -> str:
    """GET a Pastebin page without following redirects, reading at most 10 MiB."""
    try:
        with requests.get(
            url,
            timeout=DEFAULT_TIMEOUT_SECONDS,
            allow_redirects=False,
            stream=True,
        ) as response:
            if not 200 <= response.status_code < 300:
                raise ActionFailure(
                    f"PasteBin returned HTTP status {response.status_code}"
                )

            content_length = response.headers.get("Content-Length")
            if content_length:
                try:
                    too_large = int(content_length) > PASTEBIN_MAX_DOWNLOAD_BYTES
                except ValueError:
                    too_large = False
                if too_large:
                    raise ActionFailure(PASTEBIN_DOWNLOAD_TOO_LARGE_MESSAGE)

            response_bytes = bytearray()
            for chunk in response.iter_content(chunk_size=PASTEBIN_DOWNLOAD_CHUNK_SIZE):
                if not chunk:
                    continue
                if len(response_bytes) + len(chunk) > PASTEBIN_MAX_DOWNLOAD_BYTES:
                    raise ActionFailure(PASTEBIN_DOWNLOAD_TOO_LARGE_MESSAGE)
                response_bytes.extend(chunk)

            encoding = response.encoding or "utf-8"
            return response_bytes.decode(encoding, errors="replace")
    except ActionFailure:
        raise
    except Exception as e:
        raise ActionFailure(f"Error connecting to server. Details: {e!s}") from e
