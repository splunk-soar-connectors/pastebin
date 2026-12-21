**Unreleased**

* Converted the app to the Splunk SOAR SDK (Python 3.13+)
* The minimum supported SOAR version is now 7.0.0
* New 'make request' action to call any PasteBin API endpoint, such as the 'list', 'delete', and 'userdetails' API options, with the asset credentials
* test connectivity and create paste now fail when PasteBin answers with a 'Bad API request' error, such as an invalid developer key or login
* get data: the vault ID is now returned in the same result item as the paste details
* create paste: the value-list parameters are validated before the app logs in to PasteBin
