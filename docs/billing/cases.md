# Investigate a monthly finding

Run the commands in this guide from `yawn/`.

**Cases** is the shared queue for saved monthly cloud reviews. Everyone with workspace access can read the case history. Only the owner can open a question, change its assignment, set its status or close it. No email or other notification is sent.

## Try the two roles locally

Run `python3 ../demo.py` with fictional records only. The demo permits role switching. Keep real files, names, secrets and account numbers out of this exercise.

1. In Cedar Research, open monthly review and save March and April as in [the walkthrough](monthly-review.md). April shows USD 189,000 of costs and a pretax invoice of USD 196,240.
2. Choose **Investigate** or open **Cases**, select April and choose **Show review**. Pick **Invoice check**. Ask “Which services explain the USD 7,240 difference?” Select the reviewer, set a due date and explicitly allow a response. Open the case. The assignment alone would leave the reviewer read-only.
3. Sign out. Choose **Review as read-only** in Cedar Research. Open **Cases → My attention**. Inspect the linked evidence, choose **Amount disputed**, explain what you checked and confirm the evidence. A comment keeps the request open. A finding ends this response opportunity. The case leaves the reviewer's attention list and appears on the owner's.
4. As owner, review the finding. You can request clarification, which starts another response round. Resolve the investigation with a reason after the finding arrives, or withdraw the request by saving the assignment without response permission. Resolving a question has no effect on invoice agreement, payment or savings.
5. Save May before correcting April. In May open a separate **Direct AI change** case about the USD 6,500 increase. Resolve it after reviewing both months. The April invoice question is also accessible from May. Use **Resolved** to find closed cases.
6. Save the [corrected April invoice](../../yawn/evaluation/multi95/example/azure.json) through **Correct invoice**. The gap falls to zero. The April invoice case reopens and shows the previous and current amounts. The May usage decision stays resolved. Open **Activity** to compare the exact evidence behind earlier decisions.

The owner can also manually reopen a case with a reason. **Overdue** starts the day after the due date in UTC. An inactive or removed seat needs reassignment. Membership in a different workspace never grants access.

## Scope and retention

- Each workspace has one thread per provider, month and supported finding. Choose the current revision to start it. Invoice, reported charges, direct AI charges and direct AI change are separate questions. May refers to the same April invoice case as April when billing identities agree. Activity links keep both exact comparison revisions, including intermediate revisions after several corrections. Other tools such as the daily budget monitor have their own workflows.
- Invoice cases track both the invoice and recorded costs. Direct AI checks track the corresponding charge rows, including offsetting changes. A change question also tracks the comparison month. A relevant correction invalidates the old response permission and keeps the prior conclusion in activity. Revising only an invoice leaves unrelated usage reviews intact.
- The assignee must hold an active seat. A response request permits comments and one independent finding from that reviewer on that case and evidence round. No source editing, export access or other role changes are granted. Reassignment, clarification and reopening keep prior activity. A stale form requires refreshing the case.
- Issued briefs include case identifiers, seat numbers, deadlines, evidence and structured findings. Free-text questions and notes stay in the workspace. Case data is deleted with the associated watch and belongs in the same protected backup and restoration process as monthly reviews.
- Apply migration `0020_review_cases` with the normal setup and runtime grants. The case, action and response tables use forced row-level security. Run `python -m enterprise test enterprise.test_cases` against a disposable local PostgreSQL test cluster after setup. These tests cover role and tenant boundaries, interrupted updates, stale and competing actions, independent decisions and correction handling.
