# Loan desk

虚构示例 / Fictional Example

## Scope

The loan desk calculates fees when a borrowed book comes back.
The caller supplies dates in the library's local calendar.

## Interface

- Entry point: [`overdue_fee`](../../../src/loan_desk.py).
- Inputs: due date and return date, both calendar dates.
- Output: the fee as an integer number of cents.
- The daily fee is 25 cents.
- Only dates after the due date contribute to the total.
- Fees cannot be negative.

## Roles

| Role | Allowed | Denied |
| --- | --- | --- |
| Reader | View the fee on their own loan | View another reader's fee |
| Librarian | Quote a fee on a loan at their branch | Edit the daily rate |

The account rules apply at the application entry point.
This example contains the fee calculation only.

## Business scenarios

| Due | Returned | Expected |
| --- | --- | --- |
| 12 May | 11 May | 0 cents |
| 12 May | 12 May | 0 cents |
| 12 May | 13 May | 25 cents |
| 12 May | 15 May | 75 cents |

## Fictional frontend responses

- Success: “Returned three days late. Fee: $0.75.”
- Failure: “The return date is required.”

## Related decision

[Decision ledger](../decisions.md)
