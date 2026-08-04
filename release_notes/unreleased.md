**Unreleased**

* Return an error when get data encounters a removed or expired paste instead of claiming a vault file was created. [PSAAS-34452]
* Report documented Pastebin API error responses as action failures instead of successful login or paste creation results. [PSAAS-34693]
* Classify get data as a non-read-only action because it saves downloaded paste content to the SOAR vault. [PSAAS-35000]
* Default new pastes to Unlisted with a 1 Week expiration when callers omit exposure or expiration. [PSAAS-35190]
