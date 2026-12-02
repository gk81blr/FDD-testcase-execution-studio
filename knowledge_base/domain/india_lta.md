# India Leave Travel Assistance (LTA)

Starter notes for test design. Verify against your company's LTA policy and the Oracle Fusion India setup;
the FDD wins where they differ.

## What LTA is
Leave Travel Assistance (also Leave Travel Allowance or Concession, LTC) reimburses an employee's travel cost
for a trip taken while on leave. The reimbursed amount can be tax-exempt under Section 10(5) of the Income Tax Act.

## Eligibility
- Travel must be within India (domestic). International travel is not exempt.
- The employee must be on leave for the journey.
- Covers the employee and family: spouse, children, and dependent parents and siblings.
- Under the new tax regime (Section 115BAC) the LTA exemption is not available; the claim may still be paid as taxable.

## Block period and number of journeys
- Exemption is allowed for 2 journeys in a block of 4 calendar years. Current block: 2026-2029.
- A journey not used in a block can be carried over to the first calendar year of the next block.
- Test ideas: 3rd journey in the same block, carry-over journey, journey dated in the previous block.

## What is reimbursed
- Only the travel cost (fare). Hotel, food and local sightseeing are not covered.
- Limited to the shortest route between origin and destination.
- Air: economy fare of the national carrier. Rail: AC first-class fare. Other modes: as per policy.

## Journey data in the claim
- Journey name, From Date, To Date (the To Date must not be before the From Date).
- Leave details for the journey; travel details (mode, origin, destination, fare, passengers).
- Proof of travel (tickets, boarding passes) usually required as attachments.

## Typical validations to test
- To Date before From Date.
- Journey outside the leave dates.
- Claim amount above the eligible LTA amount (from the employee's salary structure).
- Duplicate journey for the same dates.
- Missing mandatory fields (journey name, dates).
