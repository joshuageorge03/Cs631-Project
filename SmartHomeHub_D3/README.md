# SmartHomeHub - CS 631 Deliverable 3

## Quick start

Extract the archive and open a terminal in the `SmartHomeHub_D3` folder.
Use Python 3.10 or newer with its standard `sqlite3` module. The browser
application runs locally and opens with the supplied synthetic sample data.

```bash
python3 webapp.py --port 0
```

If a browser tab does not open, use the full local URL printed in the terminal.
Choose **Database validation** to verify the database and **Reports** to run
the seven included queries. Use `python3 smarthomehub.py` for the console menu.
On Windows, use `py -3` if that is how Python is installed.

## Browser application

The browser application provides the menu workflows described below. It uses the same 14-table database, backend
transactions, participation validator, and `sql/reports.sql` as the CLI.
Python 3.10+ with `sqlite3` is required. No pip packages or internet connection
are needed to run it.

### Open on your Mac

1. Extract the source archive to its own folder. Keep `SmartHomeHub.app` inside `SmartHomeHub_D3`, next to
   `webapp.py`; do not move the app bundle by itself.
2. Close any active SmartHomeHub session or database editor before opening the same database file.
3. Double-click `SmartHomeHub.app`. It finds an installed Python 3.10+ interpreter,
   starts a local server, and opens your default browser without opening Terminal.
   This is an unsigned launcher; macOS may require your explicit approval. The
   Finder launcher is optional. The terminal command above works directly with Python.
4. If Finder does not launch it, use the already-working Python environment once:
   open Terminal in this folder and run `python3 webapp.py --port 0`. Keep that
   process running while using the browser.
   `Launch_SmartHomeHub.command` is the equivalent Terminal-based fallback.
5. The database is `data/smarthomehub.db` relative to this project. A missing file
   is initialized with the supplied SQL. An existing file is validated and opened,
   never silently reset. The included database is the original sample instance.

To retain an existing database, close both applications first and copy your old
`data/smarthomehub.db` into this separate updated folder. Preserve the original
folder until you have confirmed your data. Do not overwrite a running database.

### Browser menus

| Section | Operations |
| --- | --- |
| Dashboard | Counts, recent events, navigation, stop application |
| Devices | Search name/status/category; add/edit/delete; set subtype; view device events/readings |
| Events / Readings | Query, add, edit, delete with per-device composite keys |
| Rules | Filter by customer; add complete rule/action/trigger bundle; edit/delete; manage shared associations |
| Actions / Triggers | Add while attached to a rule; edit/delete; optional trigger device |
| Customers | Query derived status; add customer + first hub atomically; edit/delete |
| Hubs & subscriptions | Add/edit/delete hubs and change current plan using PID |
| Service plans | Query/add/edit/delete plans; prevent deletion of used plans |
| Reports | All five required reports and two billing summaries; show report SQL |
| Database validation | Integrity/business-rule checks and all 14 table counts |

Forms use the submitted D2 attribute names. Primary keys are assigned
by the application/SQLite and are immutable in edit forms. Customer creation
includes its required first hub. Rule creation includes its required first action
and trigger; the initial trigger has no device, which can be assigned on the
Triggers page. Extra fields for a selected subtype are described on its form.
A generic device has no subtype. Deletion requires checking a confirmation box.
A failed validation rolls back the entire operation; the browser displays the
reason. Create/edit forms retain input after a validation error.

Report results are read afresh each time a page is opened. The new interface
adds no relations or attributes and does not simulate live IoT automation.

### Stop and restart

Dashboard > Session controls > Stop application closes the local server after
saving committed work. Closing a browser tab alone does not stop the server.
Open the launcher again to restart. The launcher uses an available port; the
fallback prints the exact browser address. Start only one presentation session
at a time. To diagnose a Finder launch failure, inspect the temporary
`SmartHomeHub.log` file or use the Terminal fallback so errors are visible.

### Verification of this revision

58 tests pass: the original 40 database/CLI tests plus 18 HTTP integration tests.
They exercise all list/new/edit/delete pages, device/customer/rule/hub/plan
operations, shared associations, subtype changes, composite-key history records,
validation failures and rollback, all reports, CSRF/Host/Origin checks, and clean
shutdown. Tests use temporary databases. The supplied seed database is unchanged.

The automated suite checks the server and forms over HTTP. The shell launchers
were syntax-checked and the Mac application metadata was parsed. Finder launch
is a macOS rehearsal check. The application binds to the local loopback address.



**Group 2:** Rahul Lakhera, Joshua George, Isa Muhammad Ali.

This implements the final submitted Deliverable 2 schema: exactly 14 relations.
The D1 and D2 submissions remain the design record. D2 supersedes D1's temporal
subscription model and category entity. No SUBSCRIPTION or DEVICE_CATEGORY table
has been added back.

## Run

Use Python 3.10 or newer with its standard `sqlite3` module. No pip packages,
database server, account, network connection, or credentials are required.

Extract the ZIP and open a terminal inside `SmartHomeHub_D3`:

```bash
python3 smarthomehub.py
```

The package includes a validated sample database in `data/smarthomehub.db`.
On Windows, substitute `py -3` for `python3` if that is how Python is installed.

To create a separate fresh database without touching the included one:

```bash
python3 smarthomehub.py --db data/my_demo.db --init
python3 smarthomehub.py --db data/my_demo.db
python3 smarthomehub.py --db data/my_demo.db --validate --reports
```

`--init` refuses to overwrite any existing file. `--reset-demo` explicitly
**deletes the selected database** and reloads the sample. Use it only on a demo
copy. Close any other connection to that copy before resetting.

```bash
python3 smarthomehub.py --db data/my_demo.db --reset-demo
python3 -m unittest discover -s tests -v
```

## Source package contents
- `smarthomehub.py`: full menu-driven Python application and transaction layer.
- `webapp.py`: local graphical application sharing the same transaction layer.
- `SmartHomeHub.app`: Mac Finder launcher; keep beside webapp.py.
- `Launch_SmartHomeHub.command`: Terminal-based fallback launcher.
- `sql/schema.sql`: all 14 CREATE TABLE definitions, PKs, SKs, FKs, CHECKs,
  disjointness triggers, and indexes.
- `sql/seed.sql`: deterministic SQL INSERT statements for every table.
- `sql/reports.sql`: five required reports plus two additional billing reports.
- `data/smarthomehub.db`: initialized sample database.
- `docs/REQUIREMENTS.md`: requirement-to-implementation coverage.
- `docs/DEMO.md`: reproducible live-demonstration walkthrough.
- `docs/usage_transcript.txt`: actual menu replay, with entered responses echoed.
- `docs/reports_output.txt`: actual output of all reports on the original sample.
- `docs/validation_output.txt` and `docs/test_results.txt`: validation/test results.
- `tests/test_smarthomehub.py`: 40 database and CLI tests.
- `tests/test_webapp.py`: 18 HTTP integration tests.
- `docs/gui_verification.txt`: verified GUI server behavior and host limitations.
- `tools/generate_seed.py`: reproducibly generates `sql/seed.sql`.
- `tools/capture_demo.py`: creates actual usage transcripts using a separate demo DB.
- `SOURCE_MANIFEST.sha256`: checksums for the other packaged files.

The five-page Deliverable 3 report is supplied separately.

## Menus and input

The main menu has Device & Event Management, Rule & Automation Management,
Customer & Subscription Management, Reporting, and validation/table counts.
Use `0` to return/back or exit. During a form, `!` cancels the operation.
Blank update fields preserve the current value. `NULL` clears only an optional
field, e.g. a trigger's DID. IDs are immutable; IDs for new rows are assigned by
the application. Destructive menu actions require typing `DELETE`.

The application distinguishes **Saved. All integrity checks passed.** from
**Not saved:**. An unsuccessful operation is rolled back in full. IDs printed
during an unfinished form are not confirmed until the Saved message appears.

Customers are created with their first hub in the same transaction. New rules
are created with an initial action, trigger, and both association rows. Additional
actions/triggers can be created or existing ones linked through the automation
menu. Deleting a rule removes its now-unshared actions and triggers; shared items
remain for surviving rules. Unlinking an item's last association is rejected;
remove the item explicitly instead if the remaining rules retain valid links.

Deleting a device deletes its readings, events, and subtype row. Optional trigger
device references become NULL. An action's mandatory device reference blocks
device deletion until that action is retargeted or safely removed. A customer's
or hub's owned rules are removed before its devices. Cross-customer shared
actions can block that removal; the transaction rolls back rather than modifying
another customer's surviving rule silently. A customer's last hub cannot be
deleted or transferred away while the customer remains.

## Assumptions and D2 fidelity

1. Each HUB has exactly one current plan through HUB.PID. Subscription management
   displays hubs/plans and changes this FK. No subscription history or historic
   price snapshot is stored, as specified by the revised D2.
2. Customer status is **derived**, not a new attribute: Active means the customer
   has at least one hub with a valid current plan. Every valid committed customer
   is therefore Active. This is service-assignment status, not device connectivity,
   payment delinquency, or account suspension. Unassigned is diagnostic only and
   cannot be a committed application state.
3. Status domain: Online, Offline, Maintenance. Category domain: Lighting,
   Security, Climate, Energy, Sensors. Sensors is an approved project category
   chosen under D2's allowance for additional controlled categories.
4. Existing D2 secondary keys Email and PName are NOT NULL and UNIQUE; uniqueness
   is case-insensitive. Names, addresses and locations remain simple text fields.
5. Subtype membership is optional and pairwise disjoint. A device's category is
   not constrained to its subtype, since the approved D2 specifies no such rule.
6. Camera field of view is in degrees (0 < ViewField <= 360). Thermostat bounds
   use Celsius. Timestamps are entered/interpreted consistently as UTC in the
   format YYYY-MM-DD HH:MM:SS. Hub dates use YYYY-MM-DD.
7. Historical event reports use the device's **current** category. Billing uses
   current PLAN.Cost once per hub; a plan-price change affects current costs for
   all hubs on that plan. No historical-category or billing-history schema exists.
8. Top 10 means at most ten devices, sorted by descending event count and then
   ascending DID for ties. Highest-cost customers includes **all** tied maxima.
9. Customers with zero rules and devices with zero readings are included in the
   relevant reports. The broad project's average monthly customer cost is also
   provided as report 7, in addition to the five D3 reports.
10. This is a local classroom database application. Rule conditions and actions
    are stored/managed definitions; a live IoT broker, hardware interface, rule
    execution engine and authentication system are outside the stated D3 tasks.

## Integrity enforcement boundary

SQLite enforces PK/UNIQUE/NOT NULL/FK/CHECK constraints, dependent deletion, and
subtype-disjointness triggers. Every application connection enables foreign keys.
The SQLite-specific quote marks around `TRIGGER` and `Condition` preserve the D2
names without keyword conflicts.

SQLite does not support SQL CREATE ASSERTION or deferred statement-level
constraint triggers. D2's minimum-one participation rules are therefore enforced
by `validate_database()` **inside each application transaction before COMMIT**:
every customer has a hub; every rule has an action and trigger; every action and
trigger belongs to at least one rule. Invalid transactions roll back. Reads never
expose a partially saved application operation.

Direct external SQL can bypass application-only participation checks. The CLI
does not expose arbitrary SQL; use its menu/transaction API for edits. The app
validates the DB on startup and `--validate` detects any externally introduced
inconsistency. For manual bulk loading, use a fresh database, load schema+seed in
one transaction, call `validate_database()`, then commit. `--init` does this.

## Sample baseline

CUSTOMER 8; PLAN 4; HUB 12; RULE 10; DEVICE 24; ACTION 10; TRIGGER 10;
EXECUTES 12; IS_ACTIVATED_BY 12; READING 60; EVENT 226;
S_CAMERA 6; S_LOCK 6; THERMOSTAT 6.

Expected report checks: 15 category-month groups totaling 226 events; average
readings/device = 60/24 = 2.5; top device DID 8 has 19 events; customers 1 and 4
tie at 59.98 per month; customers 7 and 8 each have zero rules; average monthly
customer cost = 28.74 after rounding to two decimal places.
