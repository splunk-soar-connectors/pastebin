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
from unittest.mock import MagicMock

import pytest
import requests
from soar_sdk.exceptions import ActionFailure
from soar_sdk.params import MakeRequestParams

from src import app as pastebin_app, helper, make_request as make_request_module
from src.asset import Asset
from src.consts import GET_USER_KEY_URL, PASTEBIN_CREATING_PASTE_URL


PASTE_PAGE = """
<html><head><title>My paste - Pastebin.com</title></head><body>
<div class="info-top"><h1>Phantom Test Paste</h1></div>
<div class="username"><a href="/u/someone">someone</a></div>
<div class="date"><span title="Friday 30th of December 2016 12:57:49 PM CST">Dec 30th, 2016</span></div>
</body></html>
"""
REMOVED_PAGE = "<html><head><title>Pastebin.com - Page Removed</title></head></html>"


def _response(
    status_code=200, text="", content_type="text/plain", chunks=None, headers=None
):
    response = MagicMock(spec=requests.Response)
    response.status_code = status_code
    response.text = text
    response.encoding = "utf-8"
    response.headers = {"Content-Type": content_type, **(headers or {})}
    response.iter_content.return_value = (
        chunks if chunks is not None else [text.encode()]
    )
    response.__enter__.return_value = response
    response.__exit__.return_value = False
    return response


@pytest.fixture
def asset():
    return Asset(
        api_dev_key="devkey123",
        pastebin_username="user",
        pastebin_password="secretpw",  # pragma: allowlist secret
    )


@pytest.fixture
def guest_asset():
    return Asset(api_dev_key="devkey123")


@pytest.fixture
def soar():
    client = MagicMock()
    client.get_executing_container_id.return_value = 42
    client.vault.create_attachment.return_value = "vault123"
    return client


# test connectivity


def test_connectivity_requires_credentials(soar, guest_asset):
    with pytest.raises(ActionFailure, match="username and password are required"):
        pastebin_app.test_connectivity.__wrapped__(soar, guest_asset)


def test_connectivity_success(mocker, soar, asset):
    post = mocker.patch(
        "src.helper.requests.post", return_value=_response(text="userkey")
    )
    pastebin_app.test_connectivity.__wrapped__(soar, asset)
    assert post.call_args.args[0] == GET_USER_KEY_URL
    assert post.call_args.kwargs["data"] == {
        "api_dev_key": "devkey123",
        "api_user_name": "user",
        "api_user_password": "secretpw",  # pragma: allowlist secret
    }
    assert post.call_args.kwargs["allow_redirects"] is False


def test_connectivity_bad_login_fails(mocker, soar, asset):
    mocker.patch(
        "src.helper.requests.post",
        return_value=_response(text="Bad API request, invalid login"),
    )
    with pytest.raises(ActionFailure, match="invalid login"):
        pastebin_app.test_connectivity.__wrapped__(soar, asset)


def test_post_form_redacts_secrets_on_http_error(mocker):
    mocker.patch(
        "src.helper.requests.post",
        return_value=_response(status_code=422, text="bad key devkey123"),
    )
    with pytest.raises(ActionFailure) as exc:
        helper.post_form(
            "https://pastebin.com/api/api_post.php", {}, secrets=["devkey123"]
        )
    assert "devkey123" not in str(exc.value)
    assert "Status Code: 422" in str(exc.value)


def test_post_form_connection_error(mocker):
    mocker.patch(
        "src.helper.requests.post",
        side_effect=requests.ConnectionError("boom devkey123"),
    )
    with pytest.raises(ActionFailure, match="Error connecting to server") as exc:
        helper.post_form(
            "https://pastebin.com/api/api_post.php", {}, secrets=["devkey123"]
        )
    assert "devkey123" not in str(exc.value)


def test_html_404_error_text(mocker):
    mocker.patch(
        "src.helper.requests.post",
        return_value=_response(
            status_code=404,
            content_type="text/html",
            text="<html><script>x()</script><p>Not here</p></html>",
        ),
    )
    with pytest.raises(ActionFailure, match="Not here") as exc:
        helper.post_form("https://pastebin.com/api/api_post.php", {})
    assert "x()" not in str(exc.value)


# get data


@pytest.mark.parametrize(
    "url",
    [
        "http://pastebin.com/AbCd1234",
        "https://evil.com/AbCd1234",
        "https://pastebin.com.evil.com/AbCd1234",
        "https://user:pw@pastebin.com/AbCd1234",  # pragma: allowlist secret
        "https://pastebin.com:8443/AbCd1234",
        "https://pastebin.com/AbCd1234?x=1",
        "https://pastebin.com/AbCd1234#frag",
        "https://pastebin.com/raw/AbCd1234",
        "https://pastebin.com/../etc",
        "https://pastebin.com/",
        "not a url",
    ],
)
def test_get_data_rejects_invalid_urls(mocker, soar, asset, url):
    get = mocker.patch("src.helper.requests.get")
    with pytest.raises(ActionFailure, match="Unable to get paste id"):
        pastebin_app.get_data.__wrapped__(
            pastebin_app.GetDataParams(paste_url=url), soar=soar, asset=asset
        )
    get.assert_not_called()


def test_get_data_success(mocker, soar, asset):
    get = mocker.patch(
        "src.helper.requests.get",
        side_effect=[
            _response(text=PASTE_PAGE, content_type="text/html"),
            _response(text="paste body"),
        ],
    )
    result = pastebin_app.get_data.__wrapped__(
        pastebin_app.GetDataParams(paste_url="https://pastebin.com/AbCd1234"),
        soar=soar,
        asset=asset,
    )
    assert [c.args[0] for c in get.call_args_list] == [
        "https://pastebin.com/AbCd1234",
        "https://pastebin.com/raw/AbCd1234",
    ]
    assert all(c.kwargs["allow_redirects"] is False for c in get.call_args_list)
    assert result.pasteid == "AbCd1234"
    assert result.title == "Phantom Test Paste"
    assert result.author == "someone"
    assert result.creation_time == "2016-12-30 18:57:49 UTC"
    assert result.paste_data == "paste body"
    assert result.vault_id == "vault123"
    soar.vault.create_attachment.assert_called_once_with(
        42, "paste body", "AbCd1234.txt"
    )
    soar.set_message.assert_called_once_with("File added to vault successfully")


def test_get_data_guest_author(mocker, soar, asset):
    page = PASTE_PAGE.replace('<a href="/u/someone">someone</a>', "Guest")
    mocker.patch(
        "src.helper.requests.get",
        side_effect=[_response(text=page), _response(text="paste body")],
    )
    result = pastebin_app.get_data.__wrapped__(
        pastebin_app.GetDataParams(paste_url="https://pastebin.com/AbCd1234"),
        soar=soar,
        asset=asset,
    )
    assert result.author == "Guest"


def test_get_data_removed_page(mocker, soar, asset):
    mocker.patch("src.helper.requests.get", return_value=_response(text=REMOVED_PAGE))
    result = pastebin_app.get_data.__wrapped__(
        pastebin_app.GetDataParams(paste_url="https://pastebin.com/AbCd1234"),
        soar=soar,
        asset=asset,
    )
    assert result.title == "This page has been removed!"
    assert result.vault_id is None
    soar.vault.create_attachment.assert_not_called()


def test_get_data_unparseable_page(mocker, soar, asset):
    mocker.patch(
        "src.helper.requests.get", return_value=_response(text="<html></html>")
    )
    with pytest.raises(ActionFailure, match="Failed to download paste"):
        pastebin_app.get_data.__wrapped__(
            pastebin_app.GetDataParams(paste_url="https://pastebin.com/AbCd1234"),
            soar=soar,
            asset=asset,
        )


def test_get_data_vault_failure(mocker, soar, asset):
    mocker.patch(
        "src.helper.requests.get",
        side_effect=[_response(text=PASTE_PAGE), _response(text="paste body")],
    )
    soar.vault.create_attachment.side_effect = RuntimeError("vault down")
    with pytest.raises(ActionFailure, match="Unable to add file to the vault"):
        pastebin_app.get_data.__wrapped__(
            pastebin_app.GetDataParams(paste_url="https://pastebin.com/AbCd1234"),
            soar=soar,
            asset=asset,
        )


def test_bounded_text_http_error(mocker):
    mocker.patch("src.helper.requests.get", return_value=_response(status_code=302))
    with pytest.raises(ActionFailure, match="HTTP status 302"):
        helper.get_bounded_text("https://pastebin.com/x")


def test_bounded_text_content_length_limit(mocker):
    mocker.patch(
        "src.helper.requests.get",
        return_value=_response(headers={"Content-Length": str(11 * 1024 * 1024)}),
    )
    with pytest.raises(ActionFailure, match="10 MiB"):
        helper.get_bounded_text("https://pastebin.com/x")


def test_bounded_text_streamed_limit(mocker):
    chunk = b"a" * (6 * 1024 * 1024)
    mocker.patch(
        "src.helper.requests.get", return_value=_response(chunks=[chunk, chunk])
    )
    with pytest.raises(ActionFailure, match="10 MiB"):
        helper.get_bounded_text("https://pastebin.com/x")


def test_display_paste_view():
    output = pastebin_app.GetDataOutput(pasteid="a", title="t")
    context = pastebin_app.display_paste.__wrapped__([output])
    assert context["results"][0]["pasteid"] == "a"


# create paste


def test_create_paste_as_guest(mocker, soar, guest_asset):
    post = mocker.patch(
        "src.helper.requests.post",
        return_value=_response(text="https://pastebin.com/NewPaste"),
    )
    params = pastebin_app.CreatePasteParams(
        paste_text="hello & bye", paste_title="Title", paste_format="Python"
    )
    result = pastebin_app.create_paste.__wrapped__(params, soar=soar, asset=guest_asset)
    assert result.url == "https://pastebin.com/NewPaste"
    assert post.call_args.args[0] == PASTEBIN_CREATING_PASTE_URL
    assert post.call_args.kwargs["data"] == {
        "api_dev_key": "devkey123",
        "api_paste_code": "hello & bye",
        "api_option": "paste",
        "api_user_key": "",
        "api_paste_name": "Title",
        "api_paste_format": "python",
        # Omitted value-list params are sent empty, as in the legacy app
        "api_paste_private": "",
        "api_paste_expire_date": "",
    }
    soar.set_message.assert_called_once_with("Paste created successfully")


def test_create_paste_as_user(mocker, soar, asset):
    post = mocker.patch(
        "src.helper.requests.post",
        side_effect=[
            _response(text="userkey"),
            _response(text="https://pastebin.com/NewPaste"),
        ],
    )
    params = pastebin_app.CreatePasteParams(
        paste_text="x",
        paste_exposure="Private",
        paste_expiration="1 Day",
        paste_as_user=True,
    )
    pastebin_app.create_paste.__wrapped__(params, soar=soar, asset=asset)
    data = post.call_args_list[1].kwargs["data"]
    assert data["api_user_key"] == "userkey"
    assert data["api_paste_private"] == "2"
    assert data["api_paste_expire_date"] == "1D"


def test_create_paste_private_as_guest_fails(mocker, soar, asset):
    post = mocker.patch("src.helper.requests.post")
    params = pastebin_app.CreatePasteParams(paste_text="x", paste_exposure="Private")
    with pytest.raises(
        ActionFailure, match="Pasting private as guest is not supported"
    ):
        pastebin_app.create_paste.__wrapped__(params, soar=soar, asset=asset)
    post.assert_not_called()


def test_create_paste_as_user_requires_credentials(soar, guest_asset):
    params = pastebin_app.CreatePasteParams(paste_text="x", paste_as_user=True)
    with pytest.raises(
        ActionFailure, match="Please provide pastebin username and password"
    ):
        pastebin_app.create_paste.__wrapped__(params, soar=soar, asset=guest_asset)


@pytest.mark.parametrize(
    ("field", "name"),
    [
        ("paste_format", "paste format"),
        ("paste_exposure", "paste exposure"),
        ("paste_expiration", "paste expiration"),
    ],
)
def test_create_paste_invalid_value_list(mocker, soar, asset, field, name):
    post = mocker.patch("src.helper.requests.post")
    params = pastebin_app.CreatePasteParams(paste_text="x", **{field: "bogus"})
    with pytest.raises(ActionFailure, match=f"valid value for '{name}'"):
        pastebin_app.create_paste.__wrapped__(params, soar=soar, asset=asset)
    post.assert_not_called()


def test_create_paste_bad_api_request(mocker, soar, guest_asset):
    mocker.patch(
        "src.helper.requests.post",
        return_value=_response(text="Bad API request, invalid api_dev_key"),
    )
    with pytest.raises(ActionFailure, match="invalid api_dev_key"):
        pastebin_app.create_paste.__wrapped__(
            pastebin_app.CreatePasteParams(paste_text="x"), soar=soar, asset=guest_asset
        )


# make request


def _make_request_params(**kwargs):
    kwargs.setdefault("http_method", "POST")
    kwargs.setdefault("endpoint", "/api/api_post.php")
    return MakeRequestParams(**kwargs)


@pytest.mark.parametrize(
    "endpoint",
    ["https://evil.com/x", "//evil.com/x", "", "   ", "\\\\evil.com/x"],
)
def test_make_request_rejects_other_hosts(mocker, asset, endpoint):
    request = mocker.patch("src.make_request.requests.request")
    with pytest.raises(ActionFailure, match=r"relative to https://pastebin\.com"):
        make_request_module.make_request(
            _make_request_params(endpoint=endpoint), asset=asset
        )
    request.assert_not_called()


def test_make_request_injects_keys_and_redacts(mocker, asset):
    mocker.patch("src.helper.requests.post", return_value=_response(text="userkey987"))
    request = mocker.patch(
        "src.make_request.requests.request",
        return_value=_response(text="<paste>echo devkey123 userkey987</paste>"),
    )
    result = make_request_module.make_request(
        _make_request_params(
            body='{"api_option": "list", "api_results_limit": 5, "api_dev_key": "other"}'
        ),
        asset=asset,
    )
    kwargs = request.call_args.kwargs
    assert request.call_args.args == ("POST", "https://pastebin.com/api/api_post.php")
    assert kwargs["data"] == {
        "api_option": "list",
        "api_results_limit": "5",
        "api_dev_key": "devkey123",
        "api_user_key": "userkey987",
    }
    assert kwargs["allow_redirects"] is False
    assert result.status_code == 200
    assert "devkey123" not in result.response_body
    assert "userkey987" not in result.response_body


def test_make_request_form_body_and_existing_user_key(mocker, asset):
    login = mocker.patch("src.helper.requests.post")
    request = mocker.patch(
        "src.make_request.requests.request", return_value=_response(text="ok")
    )
    make_request_module.make_request(
        _make_request_params(
            endpoint="api/api_raw.php",
            body="api_option=show_paste&api_paste_key=abc&api_user_key=given",
        ),
        asset=asset,
    )
    login.assert_not_called()
    assert request.call_args.kwargs["data"] == {
        "api_option": "show_paste",
        "api_paste_key": "abc",
        "api_user_key": "given",
        "api_dev_key": "devkey123",
    }


def test_make_request_login_endpoint(mocker, asset):
    request = mocker.patch(
        "src.make_request.requests.request", return_value=_response(text="userkey")
    )
    make_request_module.make_request(
        _make_request_params(endpoint="/api/api_login.php"), asset=asset
    )
    assert request.call_args.kwargs["data"] == {
        "api_dev_key": "devkey123",
        "api_user_name": "user",
        "api_user_password": "secretpw",  # pragma: allowlist secret
    }


def test_make_request_get_has_no_injected_credentials(mocker, guest_asset):
    request = mocker.patch(
        "src.make_request.requests.request", return_value=_response(text="raw")
    )
    result = make_request_module.make_request(
        _make_request_params(
            http_method="GET", endpoint="/raw/AbCd1234", query_parameters="?a=1"
        ),
        asset=guest_asset,
    )
    assert request.call_args.kwargs["data"] is None
    assert request.call_args.kwargs["params"] == "a=1"
    assert result.response_body == "raw"


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"headers": "not json"}, "headers parameter must be a JSON object"),
        ({"headers": '{"a": 1}'}, "string keys and values"),
        ({"query_parameters": "[1]"}, "query_parameters parameter"),
        ({"body": "[1, 2]"}, "body parameter must be a JSON object"),
        ({"timeout": 0}, "timeout parameter must be greater than zero"),
    ],
)
def test_make_request_invalid_inputs(mocker, guest_asset, kwargs, match):
    mocker.patch("src.make_request.requests.request")
    with pytest.raises(ActionFailure, match=match):
        make_request_module.make_request(
            _make_request_params(**kwargs), asset=guest_asset
        )


def test_make_request_http_error(mocker, guest_asset):
    mocker.patch(
        "src.make_request.requests.request",
        return_value=_response(status_code=403, text="nope devkey123"),
    )
    with pytest.raises(ActionFailure, match="Status Code: 403") as exc:
        make_request_module.make_request(_make_request_params(), asset=guest_asset)
    assert "devkey123" not in str(exc.value)


def test_make_request_bad_api_request(mocker, guest_asset):
    mocker.patch(
        "src.make_request.requests.request",
        return_value=_response(text="Bad API request, invalid api_option"),
    )
    with pytest.raises(ActionFailure, match="invalid api_option"):
        make_request_module.make_request(_make_request_params(), asset=guest_asset)


def test_make_request_connection_error(mocker, guest_asset):
    mocker.patch(
        "src.make_request.requests.request",
        side_effect=requests.ConnectionError("devkey123 refused"),
    )
    with pytest.raises(ActionFailure, match="Error connecting to server") as exc:
        make_request_module.make_request(_make_request_params(), asset=guest_asset)
    assert "devkey123" not in str(exc.value)


def test_make_request_response_size_limit(mocker, guest_asset):
    chunk = b"a" * (6 * 1024 * 1024)
    mocker.patch(
        "src.make_request.requests.request",
        return_value=_response(chunks=[chunk, chunk]),
    )
    with pytest.raises(ActionFailure, match="10 MiB"):
        make_request_module.make_request(_make_request_params(), asset=guest_asset)


def test_display_paste_template_renders_escaped():
    from pathlib import Path  # noqa: PLC0415

    from soar_sdk.views.template_renderer import get_template_renderer  # noqa: PLC0415

    templates = Path(__file__).resolve().parent.parent / "templates"
    renderer = get_template_renderer("jinja", str(templates))
    output = pastebin_app.GetDataOutput(pasteid="ab", paste_data="<script>x</script>")
    html = renderer.render_template(
        "pastebin_display_paste.html",
        pastebin_app.display_paste.__wrapped__([output]),
    )
    assert 'class="pastebin"' in html
    assert "&lt;script&gt;" in html
    assert "No data found" in renderer.render_template(
        "pastebin_display_paste.html", {"results": []}
    )


@pytest.mark.parametrize("status_code", [301, 302, 307])
def test_post_form_redirect_is_failure(mocker, status_code):
    mocker.patch(
        "src.helper.requests.post",
        return_value=_response(status_code=status_code, text="https://pastebin.com/x"),
    )
    with pytest.raises(ActionFailure, match=f"Status Code: {status_code}"):
        helper.post_form("https://pastebin.com/api/api_post.php", {})
