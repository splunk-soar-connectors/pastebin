# PasteBin

Publisher: Splunk <br>
Connector Version: 4.0.0 <br>
Product Vendor: PasteBin <br>
Product Name: PasteBin <br>
Minimum Product Version: 7.0.0

This app integrates with PasteBin to perform investigative and generic actions

## Port Details

The app uses HTTP/ HTTPS protocol for communicating with the PasteBin server. Below are the default
ports used by the Splunk SOAR Connector.

| SERVICE NAME | TRANSPORT PROTOCOL | PORT |
|--------------|--------------------|------|
| http | tcp | 80 |
| https | tcp | 443 |

## Steps to Configure the PasteBin Splunk SOAR app's asset

Follow these steps to configure the PasteBin Splunk SOAR app's asset:

- Log in to the PasteBin platform.

  - Once logged in, select **API** by clicking it from the navigation bar.
  - In the Developers API section, click on **Your Unique Developer API Key** .
  - Copy the generated Developers API Key.
  - NOTE: Whenever you log in, the generated API key will always be available
    [here](https://pastebin.com/doc_api) .

- Now, Log in to your Splunk SOAR instance.

  - Navigate to the **Home** dropdown and select **Apps** .
  - Search the PasteBin App from the search box.
  - Click on the **CONFIGURE NEW ASSET** button.
  - Navigate to the **Asset Info** tab and enter the Asset name and Asset description.
  - Navigate to the **Asset Settings** .
  - Paste the generated **API Key** from PasteBin UI to its respective configuration parameter.
  - Pastebin username and password are optional for actions that do not authenticate a user. They
    are required to create a paste as a user and to run test connectivity.
  - Save the asset.
  - Now, test the connectivity of the Splunk SOAR server to the PasteBin instance by clicking
    the **TEST CONNECTIVITY** button. The test validates the configured credentials through
    PasteBin's read-only login endpoint without creating a paste.

## Explanation of the Asset Configuration Parameters

The asset configuration parameters affect 'test connectivity' and some other actions of the
application. The parameters related to test connectivity action are API Key, Pastebin username, and
Pastebin password.

- **Pastebin api dev key (Required):** API Token for asset authorization.
- **Pastebin username (Optional):** The username of your PasteBin account.
- **Pastebin password (Optional):** The password of your PasteBin account.
- **Test connectivity:** Username and password are required for this action.
- NOTE: The developer API key, username, and password, all must belong to one particular account
  to create paste as a user.

## Explanation of the PasteBin Actions' Parameters

- ### Test Connectivity (Action Workflow Details)

  - This action validates the developer key, username, and password through PasteBin's read-only
    login endpoint and does not create a paste.
  - The action validates the provided asset configuration parameters. Based on the API call
    response, the appropriate success and failure message will be displayed when the action gets
    executed.

- ### Get Data

  To download, parse, and save a paste from PasteBin, the user can run this action. After a
  successful run of the action, the text file will be generated with paste data and stored in the
  vault.\
  Paste pages and raw paste data are limited to 10 MiB per response.
  [![](img/get_data_details.png)](img/get_data_details.png)

  - **Action Parameter** : Pastebin URL

    This is a required parameter. The user can enter any Pastebin URL to fetch its details. On
    running the action, it generates a custom view listing paste details like author, created
    time, title, paste data, etc. Fetching details for the 'Private as user' paste is not
    supported by this action.

  - **NOTE:** While creating a paste from the PasteBin platform where we have set the paste
    format (syntax highlighting) in Bash, C, C#, C++, CSS, HTML, JSON, Java, JavaScript, Lua,
    Objective C, PHP, Perl, Python, Ruby, and Swift, file will be downloading the paste in
    'paste_title.file_extension' format if title is provided else it will be downloaded in
    'paste_id.file_extension' format. For all the other syntax highlighting, the file will be
    downloaded in 'paste_title.txt' format if title is provided, else it will be downloaded in
    'paste_id.txt' format.\
    While running the 'get_data' action, all the paste_format (syntax highlighting) which have
    been selected will be stored in the 'paste_id.txt' format

- ### Create Paste

  This action lets a user create a paste from pastebin.

  - **Action Parameter: Paste text**

    - This is a required parameter. It is the text that will be written inside your paste.

  - **Action Parameter: Paste title**

    - This is an optional parameter. It will be the name/title of your paste.

  - **Action Parameter: Paste format**

    - This is an optional parameter. It will be the syntax highlighting value. This parameter
      supports more than 200 types of syntax highlighting options like Python, C, SQL, etc.

  - **Action Parameter: Paste exposure**

    - This is an optional parameter. It will set the exposure of a paste by making it a
      public, unlisted, or private paste.

  - **Action Parameter: Paste expiration**

    - This is an optional parameter. It will set the expiration date of any paste according to
      the choice of the user.

  - **Action Parameter: Paste as user**

    - This is an optional parameter. The paste will be pasted as 'User' (Pastebin username) if
      this parameter is marked check, else it will be pasted as 'Guest'. Creating a 'Private
      as user' paste is not supported by this action.

- ### Make Request

  This action calls any PasteBin endpoint on `https://pastebin.com`, including the
  [PasteBin API](https://pastebin.com/doc_api) options that have no dedicated action: listing a
  user's pastes (`api_option=list`), deleting a paste (`api_option=delete`), getting user details
  (`api_option=userdetails`), and reading a user's raw paste through `api/api_raw.php`
  (`api_option=show_paste`).

  - **Action Parameter: endpoint**

    - A path relative to `https://pastebin.com`, for example `/api/api_post.php`. Full URLs and
      other hosts are rejected so that the asset credentials are only sent to PasteBin.

  - **Action Parameter: body**

    - The form fields to send, as a JSON object (for example `{"api_option": "list"}`) or an
      URL-encoded form (for example `api_option=list&api_results_limit=10`). PasteBin's API only
      accepts form data.

  - **Credentials**

    - For POST requests to `/api/` endpoints, the app adds the asset's developer key as
      `api_dev_key`. For `api/api_post.php` and `api/api_raw.php`, when the asset has a username
      and password and the body has no `api_user_key`, the app logs in and adds the user key. For
      `api/api_login.php`, the asset username and password are added unless the body sets them.
    - The developer key, password, and the added user key are redacted from the response. A call
      to `api/api_login.php` returns a new user key as its response body.

  - Responses with an HTTP status of 400 or more, and PasteBin's `Bad API request` errors, fail
    the action. Redirects are not followed, and responses are limited to 10 MiB.

### Configuration variables

This table lists the configuration variables required to operate PasteBin. These variables are specified when configuring a PasteBin asset in Splunk SOAR.

VARIABLE | REQUIRED | TYPE | DESCRIPTION
-------- | -------- | ---- | -----------
**api_dev_key** | required | password | API dev key |
**pastebin_username** | optional | string | Username |
**pastebin_password** | optional | password | Password |

### Supported Actions

[test connectivity](#action-test-connectivity) - Validate the developer key, username, and password using PasteBin's read-only login endpoint <br>
[get data](#action-get-data) - Download, parse, and save a paste from PasteBin <br>
[create paste](#action-create-paste) - Create a paste from PasteBin <br>
[make request](#action-make-request) - Call any PasteBin API endpoint, such as the api_post.php 'list', 'delete' and 'userdetails' options, with the asset credentials

## action: 'test connectivity'

Validate the developer key, username, and password using PasteBin's read-only login endpoint

Type: **test** <br>
Read only: **True**

Basic test for app.

#### Action Parameters

No parameters are required for this action

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

## action: 'get data'

Download, parse, and save a paste from PasteBin

Type: **investigate** <br>
Read only: **True**

#### Action Parameters

PARAMETER | REQUIRED | DESCRIPTION | TYPE | CONTAINS
--------- | -------- | ----------- | ---- | --------
**paste_url** | required | HTTPS PasteBin paste URL (for example, https://pastebin.com/AbCd1234) | string | `url` |

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
action_result.parameter.paste_url | string | `url` | |
action_result.data.\*.author | string | | Guest |
action_result.data.\*.creation_time | string | | 2016-12-30 18:57:49 UTC |
action_result.data.\*.paste_data | string | | PasteBin text |
action_result.data.\*.pasteid | string | | caCMuQtT |
action_result.data.\*.title | string | | Phantom Test Paste |
action_result.data.\*.vault_id | string | | 8f34774262c4bcda0b2161f0ba34af8e80aa1bd9 |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

## action: 'create paste'

Create a paste from PasteBin

Type: **generic** <br>
Read only: **False**

#### Action Parameters

PARAMETER | REQUIRED | DESCRIPTION | TYPE | CONTAINS
--------- | -------- | ----------- | ---- | --------
**paste_text** | required | PasteBin text to paste | string | |
**paste_title** | optional | PasteBin title to paste | string | |
**paste_format** | optional | PasteBin format to paste | string | |
**paste_exposure** | optional | PasteBin paste to be marked as public, private, or unlisted | string | |
**paste_expiration** | optional | PasteBin paste expiration time | string | |
**paste_as_user** | optional | Paste as user | boolean | |

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
action_result.parameter.paste_text | string | | |
action_result.parameter.paste_title | string | | |
action_result.parameter.paste_format | string | | |
action_result.parameter.paste_exposure | string | | |
action_result.parameter.paste_expiration | string | | |
action_result.parameter.paste_as_user | boolean | | |
action_result.data.\*.url | string | `url` | https://pastebin.com/caCMuQtT |
action_result.data.\*.author | string | | Guest |
action_result.data.\*.creation_time | string | | 2022-07-04 09:25:27 UTC |
action_result.data.\*.paste_data | string | | PasteBin text |
action_result.data.\*.pasteid | string | | caCMuQtT |
action_result.data.\*.title | string | | PasteBin title |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

## action: 'make request'

Call any PasteBin API endpoint, such as the api_post.php 'list', 'delete' and 'userdetails' options, with the asset credentials

Type: **generic** <br>
Read only: **False**

'make request' action for the app. Used to handle arbitrary HTTP requests with the app's asset

#### Action Parameters

PARAMETER | REQUIRED | DESCRIPTION | TYPE | CONTAINS
--------- | -------- | ----------- | ---- | --------
**http_method** | required | The HTTP method to use for the request. | string | |
**endpoint** | required | The endpoint to send the request to. | string | |
**headers** | optional | The headers to send with the request (JSON object). An example is {'Content-Type': 'application/json'} | string | |
**query_parameters** | optional | Parameters to append to the URL (JSON object or query string). An example is ?key=value&key2=value2 | string | |
**body** | optional | The body to send with the request (JSON object). An example is {'key': 'value', 'key2': 'value2'} | string | |
**timeout** | optional | The timeout for the request in seconds. | numeric | |
**verify_ssl** | optional | Whether to verify the SSL certificate. Default is True. | boolean | |

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
action_result.parameter.http_method | string | | |
action_result.parameter.endpoint | string | | |
action_result.parameter.headers | string | | |
action_result.parameter.query_parameters | string | | |
action_result.parameter.body | string | | |
action_result.parameter.timeout | numeric | | |
action_result.parameter.verify_ssl | boolean | | |
action_result.data.\*.status_code | numeric | | 200 404 500 |
action_result.data.\*.response_body | string | | {"key": "value"} |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

______________________________________________________________________

Auto-generated Splunk SOAR Connector documentation.

Copyright 2026 Splunk Inc.

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing,
software distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and limitations under the License.
