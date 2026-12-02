# Test conventions (payroll_run)

## Case design
- One behaviour per case. Title says the behaviour, e.g. "Enter LTA journey with To Date before From Date shows an error".
- Every acceptance criterion has at least one case. Every validation rule has at least one negative case.
- Boundary cases for every limit: min, max, just below min, just above max.

## Shared demo environment
- The pod is shared. Cases that only fill and check a form are preferred (sample only, not saved).
- Cases that save or submit (claims, payroll flows) must say so in preconditions and include cleanup
  (cancel or withdraw the claim, roll back the payroll flow).
- For payroll runs prefer QuickPay on one test employee over Calculate Payroll for a whole payroll.

## Data
- Dates relative to the run day: "today", "+7d", "-30d". The LTA page shows dates as DD-MM-YYYY.
- Journey and flow names include a time stamp so reruns do not collide.
- Never use real employee names or ids in cases.

## Tags
- payroll: payroll and pay flows. regression: full functional set. smoke: quick health checks.
- db: verifies back-end data (in Fusion: report or REST API, not direct SQL).
- covered-by:<test name>: an existing test already covers the case.

## Priorities
- high: amounts, statutory deductions, run status, anything that changes pay.
- medium: validations and error messages.
- low: display and navigation.
