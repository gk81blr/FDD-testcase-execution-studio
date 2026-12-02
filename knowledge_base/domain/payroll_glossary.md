# Payroll glossary (Oracle Fusion HCM, India)

## Legislative Data Group (LDG)
Partition of payroll data per country, e.g. the India LDG. Flows and elements belong to one LDG.

## Payroll
A set of employees paid on the same frequency and calendar, e.g. IN Monthly.

## Payroll Period
One pay cycle of a payroll, e.g. November 2026 for a monthly payroll.

## Date Earned and Process Date
Date Earned decides which element entries and rates apply. Process Date is the effective date of the run and
the payment. For a monthly run both are usually the period end.

## Run Type
How a run calculates, e.g. Regular Normal (standard run), Supplemental (extra payment).

## Flow pattern and flow
A flow pattern is a template of tasks (e.g. Calculate Payroll). Submitting it with parameters creates a flow
instance with a unique Flow Name, tracked on the Payroll Flows page.

## Calculate Payroll
Flow that calculates earnings, deductions and taxes for all employees of a payroll for one period.

## QuickPay
Calculate payroll for one employee (one payroll relationship). Used for corrections and for testing.

## Roll Back / Mark for Retry
Roll Back removes a run's results. Mark for Retry re-runs an employee's calculation after a fix.

## Element and element entry
An element is a pay component (e.g. Basic Salary, LTA). An element entry assigns it to an employee with a value.

## Statement of Earnings (SOE)
Per-employee result of a run: earnings, deductions, taxes, net pay.

## Payroll Relationship
Link between a person and a payroll statutory unit; payroll runs are per payroll relationship.

## India statutory terms
- TDS: tax deducted at source on salary (Section 192); Form 24Q quarterly return; Form 16 annual certificate.
- PF: Provident Fund (employee and employer contribution). ESI: Employees' State Insurance.
- PT: Professional Tax (state-wise). LWF: Labour Welfare Fund.
- Old vs new tax regime: affects exemptions such as LTA and HRA.
