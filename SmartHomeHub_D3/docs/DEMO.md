# SmartHomeHub graphical live demonstration

Use the browser application for the presentation. The CLI walkthrough below is
retained as an alternative and reproduces the supplied console evidence.

## Before the presentation

Extract to a separate folder; keep the previous project as a backup. Keep the
SmartHomeHub.app bundle beside webapp.py. Rehearse the Mac launcher, using the
Terminal fallback in README.md if necessary. Launch before screen sharing and
share the browser window only. Save and close DB Browser to avoid edit locks.
Create an isolated demo database with the command below. The first run loads the
same sample rows as the included database. Keep the same filename between runs
to demonstrate persistence.

```bash
python3 webapp.py --db data/live_demo.db --port 0
```

## Browser walkthrough (8-10 minutes)

1. **Dashboard and validation (1 minute).** Open Dashboard, then Database
   validation. Show PASS, 14 relations, 8 customers, 12 hubs, 24 devices,
   10 rules, 60 readings, and 226 events. Explain that the database is persistent
   SQLite and the SQL scripts created and populated it.
2. **Device CRUD and events (2 minutes).** Devices > Add device: HID 12,
   DevName Demo Lamp, Description Presentation, Status Online, Category Lighting.
   Save. Search Demo Lamp; edit Status to Offline; save and show the changed row.
   Open its Events link (empty). Events > Add event: select the new device,
   TimeStamp 2026-11-11 12:00:00, Description Demo event. Save. Query events again.
   Delete the new device and confirm; its event cascades. Readings and subtype
   forms can be shown if time permits.
3. **Rule definitions and shared associations (2 minutes).** Rules > filter
   customer 1. Open Rule 1 Associations and show action 1/trigger 1. Try unlinking
   its only trigger: Not saved; the relationship survives. Explain the
   transaction rollback. Link existing action 2, show both, then unlink action 2
   (it remains used by Rule 2). Add a new rule on HID 12 targeting DID 24 with
   ActionType Turn on and Condition At sunset. Show its action/trigger bundle;
   delete the new rule to restore baseline counts.
4. **Customer/subscription management (2 minutes).** Hubs & subscriptions > edit
   HID 12: change PID 4 (Starter) to 1 (Basic), save and open report 6, All customer monthly costs. Sam Lee (CID 8) moves
   from $0.00 to $9.99. Restore PID 4 and verify $0.00 again. Customers > Add customer with a unique email
   and first hub; show derived Active status, edit the name, then delete that
   demo customer and its hub. Plans offers plan CRUD with used-plan protection.
5. **Required reports (2 minutes).** Reports 1-5: 15 category/month groups,
   60/24=2.5 readings, DID 8 leads with 19 events, CID 1 and 4 tie at 59.98,
   and rules/customer counts 2,2,2,2,1,1,0,0. Expand Show report SQL for one report.
6. **Persistence (1 minute).** Change a device status, note its old value, then
   Dashboard > Session controls > Stop application. Launch again and show the
   saved status. Restore the old value, validate again, and stop the application.

All management operations concern database definitions, not physical IoT devices
or a live automation execution engine. Monetary amounts use current plan costs
per hub; customer status is derived from a valid subscription, not device status.

## Original CLI walkthrough

# Live demonstration walkthrough (about 8-10 minutes)

Work on a demo copy so the included baseline remains reproducible:

```bash
python3 smarthomehub.py --db data/live_demo.db --init
python3 smarthomehub.py --db data/live_demo.db
```

1. **Explain the baseline (30 seconds).** D3 implements
   the submitted revised D2's 14 relations. HUB.PID represents a current plan;
   DEVICE.Category is a direct attribute. Do not describe D1's historical
   SUBSCRIPTION entity as part of this implementation.
2. **Validate (Main 5).** Show all table counts and PASS. Mention PKs/SKs/FKs,
   CHECKs, cascading weak entities, disjointness triggers and commit validation.
3. **Device CRUD (Main 1).** List devices (1, blank filter). Add a generic device
   (3): HID=12, Description=Demo sensor, Status=Online, DevName=Demo Sensor,
   Category=Sensors, subtype=0. A fresh sample assigns DID=25. View details (2).
   Update (4): DID=25, blank HID/Description, Status=Offline, blank name/category.
   View details again. Remove (5): DID=25, confirmation=DELETE.
4. **Events and readings (Main 1).** Show DID=8 events (6), then readings (8).
   Add an event (7) or reading (9) if desired, using a valid timestamp.
5. **Rules and M:N (Main 2).** View RID=2 details (2). It shares AID=1 and TID=1
   with RID=1. Show rules for CID=1 (6). Add a rule bundle (3): HID=12,
   RName=Demo Evening, action DID=24, ActionType=TurnOn,
   Condition=Time=18:00, blank trigger DID. Fresh sample gives RID=11.
   Update its RName (4), inspect (2), then remove RID=11 (5, DELETE).
   Its now-unshared action/trigger are cleaned up; shared items remain.
6. **Participation guard (Main 2).** Unlink trigger (18): RID=10, TID=10.
   Show Not saved: transaction validation prevents a rule without a trigger
   and a trigger without a rule. View RID=10 to show rollback preserved it.
7. **Customer/subscription management (Main 3).** Show customer status (1),
   subscriptions/hubs (5), and plans (10). Change HID=12 from PID=4 to PID=2 (9).
   Show the updated subscription, then restore PID=4. Add customer+hub (2):
   Name=Demo Customer, Address=Newark NJ, Email=demo@example.com,
   Location=Demo Home, PID=1, Date=2026-11-11. Fresh sample yields CID=9.
   Update the customer's name (3), then remove CID=9 (4, DELETE).
8. **Reports (Main 4).** Run reports 1-5. On the original baseline: 226 events;
   average readings=2.5; DID=8 leads with 19 events; CID 1 and 4 tie at 59.98;
   CID 7 and 8 have zero rules. Re-enter Reporting for each selection.
9. **Close (Main 5, then 0).** Show PASS, quit, and reopen the same demo file to
   demonstrate persistence. If events/readings were added, updated report totals
   are expected; baseline totals apply only before those edits.

## Short explanations for questions

- Why Python + SQLite? SQL with a host language, portable local execution,
  explicit transactions, and no setup server needed for the demonstration.
- Why no SUBSCRIPTION table? Revised submitted D2 replaced it with HUB.PID.
- Why application checks? SQLite lacks CREATE ASSERTION and deferred
  statement-level constraints. The transaction wrapper validates every final
  graph before COMMIT; incomplete operations roll back.
- Does the schema permit a generic device? Yes: specialization is partial.
- Can a trigger have no DID? Yes: INFORMS is optional, unlike ACTION.TARGETS.
- Why do two customers appear in report 4? All tied highest costs are returned.
- Why is the reading average not computed only over READING? That would omit
  zero-reading devices. We first count per DEVICE, then average the counts.
- What remains outside scope? Live IoT connections, rule execution, and account
  authentication; D3 requires definition management rather than hardware control.
- Is anything required missing? No required menu or report is omitted. The group
  still must perform the scheduled demonstration itself.
