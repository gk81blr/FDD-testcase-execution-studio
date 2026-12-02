# Oracle Fusion navigation (demo pod)

App start page: `/fscmUI/faces/FuseWelcome`. Sign-in goes through Oracle Identity Cloud (IDCS):
Username, Password, then the button **Next**.

## Leave Travel Assistance claim (employee self-service)
Navigator > Me > Pay > Leave Travel Assistance Claim.
Opens a Redwood page (`/fscmUI/redwood/in-leave-travel-allowance/my-claims/create`).
Add a journey with **Add**: Journey Name, From Date, To Date (dates typed as DD-MM-YYYY), then Leave Details.
Recorded and automated: `pages/lta_claim_page.py`, test `tests/web/test_enter_leave_travel_assistance.py`.

## Time Management - worker actions (time manager)
Navigator > My Client Groups > Time Management opens the Redwood activity center (`/fscmUI/redwood/wfm/activity-center/dashboard`).
Search for worker (person number, e.g. E21454) > View Quick Actions > View all actions > e.g. Allocation Assignments.
Automated: `pages/time_management_page.py`, test `tests/web/test_open_allocation_assignments.py`.

## Talent Review - facilitator overview (talent review facilitator)
Navigator > My Client Groups > Talent Review opens `/fscmUI/redwood/talent-review-setup/facilitator-overview-flow/facilitator-overview`.
Meetings list with filter chips; the Meeting Status filter opens a dialog of checkboxes
(Canceled, Complete, Process job error, Process job in progress, ...) applied with Add.
Automated: `pages/talent_review_page.py`, test `tests/web/test_filter_talent_review_meetings.py`.

## Submit a payroll flow (payroll administrator)
Navigator > My Client Groups > Payroll > Submit a Flow (or search "Submit a Flow").
Select the Legislative Data Group, then a flow pattern such as Calculate Payroll, enter Flow Name, Payroll,
Payroll Period, Date Earned, Process Date, Run Type, then Submit.
Automated up to the parameters (no Submit): `pages/payroll_page.py`, test `tests/web/test_submit_payroll_flow.py`.
Monitor on Payroll > Payroll Flows. Results: Person Process Results, Statement of Earnings.

## QuickPay (one employee)
My Client Groups > Payroll Relationships (search the person) > QuickPay.

## Verification without database access
Fusion Cloud is SaaS: no direct database access. Verify through the UI (process results, SOE),
BI Publisher / OTBI reports, or the HCM REST APIs (`/hcmRestApi/resources/...`).
