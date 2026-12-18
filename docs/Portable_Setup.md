# Routing - setup on another Windows laptop

Deployment guide for the person installing the tool. Business instructions are in
`Routing_User_Guide.docx`. This is a portable-folder release candidate, not a signed installer.

## What to transfer

Transfer `Routing-Windows.zip` through an approved company channel. Extract the entire
`routing` folder to an IT-approved, user-writable local folder. Keep `routing.exe` and
`_internal` together. Do not run from inside the ZIP. The package bundles Python; the
recipient does not need Python or Git for this delivery route. The original Python
installation's Scripts/routing.exe is NOT the portable application.

Do not transfer your `.env`, connection profiles, passwords, login tokens, or real request
workbooks as part of the installation. Each operator uses their own authorized identity.
An executable does not grant access to SAP or reporting data.

## Prerequisites to confirm with IT

- Windows compatible with the build (the first build is made on 64-bit Windows).
- SAP GUI installed, authorized access to the intended system/plant, and SAP GUI scripting
  permitted both on the workstation and by the SAP administrator.
- Company network/VPN and browser-based login to the reporting service.
- Individual reporting access to the data and warehouse required for routing planning.
- For Change requests that retrieve the current OpCenter reference value: the approved
  SQL Server ODBC driver and separately provisioned access. SAP routing and OpCenter
  access are separate prerequisites. The guide does not cover OpCenter upload tasks.
- IT approval for the unsigned executable. Do not disable endpoint protection or bypass
  a blocked download; submit the package to IT for review/signing if required.

Before running, open SAP yourself and log in to the intended system. The current application
uses the first available SAP connection/session; it does not verify the selected identity
or system. Close unrelated SAP sessions. Auto-launch assumes the standard SAP GUI path;
opening SAP yourself avoids relying on that path.

## Per-user reporting login

Ask your administrator for the account identifier, authorized role, warehouse, and login.
Never copy another user's credentials. Create `%USERPROFILE%\.snowflake` if absent and
place `connections.toml` there (preserve any existing profiles). Example only; replace
the angle-bracket values with approved settings:

```toml
[default]
account = "<company account identifier>"
user = "<this operator's login>"
authenticator = "externalbrowser"
warehouse = "<authorized warehouse>"
role = "<authorized role>"
database = "MLX_DATALAKE"
schema = "MLX_SAP_ECC"
```

If `SNOWFLAKE_HOME` is set, that directory takes precedence. Without an existing
`.snowflake` directory the connector may use `%LOCALAPPDATA%\snowflake` instead.
Avoid competing profiles; use the location already configured for that operator.
Browser login is expected. No password is included in this example.

Reference checked on 2026-12-16:
https://docs.snowflake.com/en/developer-guide/python-connector/python-connector-connect

## Application settings

Defaults: plant `1901`, connection profile `default`, SAP Logon entry `M04 [SSO]`.
The portable app reads an optional `.env` beside `routing.exe`, regardless of the current
working folder. Environment variables take precedence. A settings example (not credentials):

```text
ROUTING_PLANT=1901
SNOWFLAKE_CONNECTION=default
SAP_CONNECTION_NAME=M04 [SSO]
```

Do not change plant/system assumptions without checking the business rules and data access.
If IT provisions SQL Server access for the Change reference fields, supported settings are
`SQL_SERVER`, `SQL_DATABASE`, `SQL_USERNAME`, `SQL_PASSWORD`, `SQL_DRIVER` (default driver:
`ODBC Driver 18 for SQL Server`). Use approved secret delivery and restrict local file access.
Never email or commit credentials. SAP request results are saved in the input workbook;
imported change files default beside their source file unless an explicit output is supplied.
The change-template command writes to the path you provide. Keep these files outside the
application folder; there is no effective global output-folder override for these commands.

## Acceptance checks on the recipient laptop

Open PowerShell in the extracted folder. These checks do not log in or change SAP:

```powershell
.\routing.exe --help
.\routing.exe --portable-self-test
.\routing.exe list
.\routing.exe change-template "$env:USERPROFILE\Documents\Routing_Change_Test.xlsx"
```

Then, using an approved COPY of a request workbook (close it in Excel first):

```powershell
.\routing.exe run "C:\Requests\Pilot.xlsx" --dry-run
```

This signs in and reads planning data. It changes the workbook's Plan/information sheets,
but does not operate SAP. Review results with the responsible IE. Finally, run one explicitly
approved pilot row under supervision, verify the correct SAP system and saved results,
and only then authorize normal use. Do not use invented guide examples as live SAP requests.

## Operational cautions

- Keep the request workbook closed throughout the run. SAP may already be saved when an
  Excel write fails. Verify SAP and reconcile the result/key fields before retrying.
- Do not edit a completed row into a new request while keeping its Done results. Use a fresh
  row/file and verify its routing identity.
- A component-allocation failure does not block production versions. Inspect all results;
  a completed command is not proof that every row succeeded.
- The archive and user guide do not imply every layout variant has been approved. Obtain
  IE sign-off for the layouts and exceptions used on the recipient laptop.

## Updating and rollback

Keep request workbooks outside the application folder. Close the application, retain the old
release folder, and extract the new release to a different folder. Copy only approved local
settings, not the old `_internal`. Run the offline checks and a planning pilot again.
Switching back to an older executable does not undo SAP changes or workbook results.

## Maintainer build instructions (not operator instructions)

Use a controlled Windows build environment with the project and its SAP dependencies installed,
plus PyInstaller and python-docx. Dependency versions are recorded in the generated manifest;
this first candidate is not a reproducibly pinned release.

```powershell
python -m pip install -e ".[sap,dev,build]"
python tools/build_user_guide.py
python tools/build_portable.py
```

The build uses an explicit document allowlist and does not copy the repository, `.env`,
personal connection profiles, or real workbooks. Review third-party dependency notices and
company redistribution requirements before wider release. Build success and local smoke tests
are not substitutes for the recipient-laptop acceptance checks above.
