# D3 coverage and design traceability

Baseline: revised Deliverable 2 relational design, Sections 4–8.
Requirements: course Deliverable 3 handout, pages 1–2.
Conceptual history: submitted D1 remains unchanged; revised D2 drives SQL.

| D3 requirement | Implementation / menu path | Verification |
|---|---|---|
| SQL CREATE TABLE, PK, SK, FK | sql/schema.sql: all 14 D2 relations | Exact table/column test; constraints tests |
| SQL sample INSERT commands | sql/seed.sql; all 14 tables populated | Baseline counts and foreign_key_check |
| Sufficient valid tuples | 8 customers, 12 hubs, 24 devices, 226 events, 60 readings | Report checks; shared M:N links; zero-count/tie cases |
| Device query/add/update/remove | Main 1; options 1-5 | CRUD service and full CLI mutation tests |
| Device status/category/hub | Main 1; options 1-2 | Query output includes DID, HID, Status, Category |
| Show device events | Main 1; option 6 | Event queries; actual usage transcript |
| Rule query/add/update/remove | Main 2; options 1-5 | Atomic rule bundle, update and safe removal tests |
| Manage triggers/actions | Main 2; options 7-18 | Create/update/delete/link/unlink tests; M:N preservation |
| Rules associated with a customer | Main 2; option 6 | CUSTOMER-HUB-RULE query, no redundant FK |
| Customer query/add/update/remove | Main 3; options 1-4 | First-hub transaction; update and graph-removal tests |
| Show customer status | Main 3; option 1 | Derived Active service-assignment status; README definition |
| Manage subscriptions | Main 3; options 5-9, 10-13 for plans | HUB.PID change; NOT NULL, FK and plan-delete guard |
| Events/category/month | Main 4; report 1 | SQL vs independent Python counter |
| Average readings/device | Main 4; report 2 | Includes zero-reading devices: 60/24=2.5 |
| Top 10 event devices | Main 4; report 3 | Independent count/sort; deterministic tie handling |
| Highest monthly-cost customers | Main 4; report 4 | Both tied maxima returned, 59.98 each |
| Rules/customer | Main 4; report 5 | Includes two customers with zero rules |
| General project billing statistics | Main 4; reports 6-7 | All customer totals and average 28.74 |
| Concise guide and usage screenshots | Separately submitted five-page report; docs/usage_transcript.txt | Actual application replay and page rendering |
| Source code | Python application, SQL scripts, and tests in this source package | Clean extraction and launch; source checksums |
| End-of-semester demonstration | docs/DEMO.md | Software rehearsal; group presents live later |

## D2 constraint enforcement

| Constraint | Enforcement |
|---|---|
| Keys and secondary keys | PRIMARY KEY / UNIQUE NOT NULL |
| Required HUB.CID/PID, RULE.HID, DEVICE.HID, ACTION.DID | NOT NULL + foreign key |
| Optional TRIGGER.DID | Nullable FK; ON DELETE SET NULL |
| READING/EVENT weak keys and deletion | Composite PK; ON DELETE CASCADE |
| Optional device specialization | DEVICE can exist with no subtype |
| Disjoint subtype membership | Six BEFORE INSERT/UPDATE triggers |
| Temperature, battery, cost, controlled status/category | CHECK constraints |
| Customer owns >=1 hub | Transaction pre-commit validator |
| RULE participates >=1 on both M:N relationships | Transaction pre-commit validator |
| Every ACTION/TRIGGER belongs to >=1 rule | Transaction pre-commit validator |

No conceptual relation or attribute is added or removed relative to submitted D2.
SQL types, validation, indexes and enforcement mechanisms are physical-design
choices. See README for disclosed domain assumptions and SQLite enforcement
boundary. These choices do not reinstate D1-only temporal subscriptions.

## Browser interface coverage

webapp.py exposes every required D3 menu via its sidebar. Devices, events,
readings, rules, actions, triggers, customers, hubs/subscriptions, and plans have
management forms. Rule Associations implements the shared M:N links. Reports
calls the same seven SQL statements (first five required); Validation calls the
same minimum-participation, subtype, FK and integrity checks. Browser mutations
are inside smarthomehub.transaction, preserving all D2 constraints. See
README.md for GUI controls and the exact test/host verification boundaries.
