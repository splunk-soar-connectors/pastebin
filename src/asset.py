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
from soar_sdk.asset import AssetField, BaseAsset, FieldCategory


class Asset(BaseAsset):
    api_dev_key: str = AssetField(
        required=True,
        description="API dev key",
        sensitive=True,
        category=FieldCategory.CONNECTIVITY,
    )
    pastebin_username: str | None = AssetField(
        description="Username",
        category=FieldCategory.CONNECTIVITY,
    )
    pastebin_password: str | None = AssetField(
        description="Password",
        sensitive=True,
        category=FieldCategory.CONNECTIVITY,
    )
