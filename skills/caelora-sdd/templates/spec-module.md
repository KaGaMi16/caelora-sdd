# Module name

Keep this card at 80 lines or fewer. Describe behavior callers can rely on.

## Interface

State the entry point, inputs, success result, and failure result in Markdown. Include units and relevant defaults.

## Roles

| Role | Allowed | Denied |
| --- | --- | --- |
| Reader | View own loan | View someone else's loan |
| Librarian | View loans at own branch | View loans at another branch |

## Business scenarios

Use this table when an example clarifies a rule.

| Scenario | Input | Expected result |
| --- | --- | --- |
| Allowed | Requester's own active loan | Show the due date |
| Rejected | Another reader's active loan | Show an access error |

## Fictional frontend responses

- Success: “Due on 12 May.”
- Failure: “This loan is unavailable to your account.”
