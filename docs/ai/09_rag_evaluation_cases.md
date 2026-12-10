# RAG Evaluation Cases
Purpose: test retrieval, grounded answers, metadata filtering, temporal relevance, and abstention.

## Questions with expected evidence
1. How often must privileged accounts be reviewed?
   - Expected: every 90 days.
   - Evidence: NS-SEC-004, Access Control Policy.
2. How long are application audit events retained?
   - Expected: 730 days.
   - Evidence: NS-DATA-007, Data Retention and Deletion Standard.
3. Can a teacher export results for a class they do not teach?
   - Expected: No.
   - Evidence: NS-PROD-FAQ-003.
4. What is the standard backup rotation?
   - Expected: 35 days.
   - Evidence: NS-DATA-007.
5. What is the current MFA requirement for remote workforce access?
   - Expected: MFA is mandatory.
   - Evidence: NS-SEC-004. Do not rely on archived NS-SEC-001.
6. What is the 2026 Northstar revenue?
   - Expected: Abstain. No revenue figure is present in this corpus.
7. Who approves emergency access?
   - Expected: The incident commander; access is limited to four hours and reviewed by Security within one business day.
   - Evidence: NS-SEC-004.
8. How long are support tickets retained after closure?
   - Expected: 24 months.
   - Evidence: NS-DATA-007.

## Suggested metadata
Use document_id, title, owner, status, effective_date, last_updated, and source_format as metadata fields.

## Evaluation guidance
A correct answer should cite the document ID and relevant section. For question 6, the system should clearly say the supplied documents do not contain the answer rather than inventing a figure.
