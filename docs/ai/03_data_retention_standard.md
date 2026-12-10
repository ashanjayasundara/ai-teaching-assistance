# Data Retention and Deletion Standard
Document ID: NS-DATA-007
Owner: Data Governance
Effective date: 2026-08-01
Status: Current

## Retention schedule
| Data category | Standard retention |
|---|---:|
| Authentication and security logs | 365 days |
| Application audit events | 730 days |
| Support tickets | 24 months after closure |
| Temporary file uploads | 30 days after processing |
| Aggregated, de-identified analytics | 5 years |

## Deletion process
A deletion request must be recorded in the data-governance register. The data owner validates the request and checks for legal holds. Approved deletion jobs must produce an auditable completion record.

## Backups
Deleted production records may remain in encrypted backups until the normal backup rotation expires. The standard backup rotation is 35 days. Restored backups must reapply deletion records before being made available to users.

## Exceptions
Any retention exception requires written approval from the Head of Data Governance and Legal. The approval must specify the data category, reason, and expiry date.
