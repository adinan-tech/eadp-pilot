# EADP payment review

“Why are Acme’s payments on hold?”

- Plan (0–4). The agent asks the model what to look up. EADP checks the request and the plan that comes back. Agent → EADP → model → EADP → agent.
- Retrieve (5–10). The agent looks up invoices and receipts. EADP checks access before the read and checks the records before releasing them. Agent → EADP → source API → EADP → agent.
- Assess (11–21). The agent gives the model the original question and the approved records. The model drafts an answer, asks for clarification, or requests another lookup. EADP releases the checked answer at step 20 and links the audit records at step 21.

The example allows one more lookup round and reassessment.

## EADP checks by step

The numbers match Scott’s walkthrough from November 30. Field names are examples for the pilot. The last column shows what goes forward when the checks pass.

| Step | Input (source) | What happens | Result |
| --- | --- | --- | --- |
| 0. Identify the caller | `question` (user), `credential` (sign-in), `entry` (app or route) | Verify the credential and identify the payment-review entry. | Original `question`, `caller_id`, `validated_entry`, `execution_id` (`flow-61`), `context_id` |
| 1. Find the contract and tools | `validated_entry`, `caller_id` (0), `entry_to_contract`, `tool_catalog` (configuration), `caller_permissions` (trusted source) | Look up `validated_entry` in `entry_to_contract`. In this example it maps to `supplier-payment-review/1.0`. Keep tools allowed by both the contract and the caller’s permissions. | `contract` and `planning_context.permitted_tools` (tool names, descriptions, and schema versions) |
| 2. Check the planning request | `planning_request.tools`, `planning_request.model` (2), `question` (0), permitted tools and `contract` (1) | Match each tool name and schema version (2) to the permitted list (1). Check model and data handling against the contract (1). GIAC authorizes the model call. | `approved_planning_request` |
| 3. Propose lookups | `approved_planning_request` (2) | The model lists what to look up and which lookups depend on others. | `plan` |
| 4. Check the plan | `plan` (3), `planning_context.permitted_tools` (1) | Check each `plan.operations[].tool` (3) against the permitted list (1) and its `args` (3) against the tool’s `input_schema` (1). Each dependency must name a step in the plan, with no cycles. | `validated_plan` for the agent to execute |
| 5. Fill in lookup IDs | `validated_plan` (4), `validated_entry` (0), earlier `approved_evidence` if needed (10) | The agent fills in the actual IDs. For Acme, `supplier_id = SUP-42`. | `lookup_request` with operation and resource IDs |
| 6. Authorize the read | `lookup_request` (5), `contract` (1), `caller_permissions` (trusted source for `caller_id` from 0) | `lookup_request.operation` (5) must be in `contract.allowed_operations` (1). `lookup_request.supplier_id` (5) must be in `caller_permissions.allowed_supplier_ids`. Apply any role, masking, or filtering rules. | `authorized_lookup` and any required handling |
| 7. Call the source API | `authorized_lookup` (6) | The agent calls the API. The API applies its own permissions and reads the data. | `source_response` with records and snapshot metadata |
| 8. Hold the records | `source_response` (7) | Hold the records while checks run. `records.snapshot_id` must equal `metadata.snapshot_id` (both from 7). | `held_result` with matched metadata |
| 9. Check freshness and quality | `held_result.metadata.complete_through` (8), `checked_at` (clock), `contract.invoice_max_lag_s` (1) | `checked_at − complete_through` must be within the contract limit. Here, `10:00:25 − 10:00:00 = 25s`, within `60s`. Run the required quality checks on each result. | `fitness_result` per result |
| 10. Give the records to the agent | `held_result` (8), `fitness_result` (9), handling rules (6), `capture_ack` (audit) | After the records pass their checks, apply masking or filtering and confirm the audit record was saved. | `approved_evidence` (`bundle-61-v1`) |
| 11. Prepare the second model call | `question` (0), `approved_evidence` (10 or 18) | The agent puts the original question, approved records, and citation IDs in the request. | `assessment_request` expecting `answer`, `clarify`, or `investigate` |
| 12. Check what goes to the model | `assessment_request` (11), `approved_evidence` (10 or 18), `contract` (1) | The request’s evidence IDs (11) must match the approved bundle (10 or 18). Check freshness again using the current time. GIAC authorizes the call. | `approved_assessment_request` |
| 13. Review the evidence | `approved_assessment_request` (12) | The model drafts an answer, asks for clarification, or proposes another lookup. | `assessment_output` |
| 14. Check the model’s output | `assessment_output` (13), expected format (11), permitted tools (1) | `assessment_output.kind` (13) must match one of the expected values (11). Any tool proposed in the output (13) must be on the permitted list (1). | `validated_assessment` |
| 15. Choose where to go next | `validated_assessment.kind` (14) | `answer` or `clarify` goes to 19. `investigate` goes to 16. | Answer, clarification, or lookup proposal |
| 16. Authorize the extra lookup | Lookup proposal (13–15), `rounds_used` (context from 0), `contract.max_investigation_rounds` (1) | `rounds_used + 1` must be at most `1` under this contract. Check current permissions and the remaining budget before reserving the round. | `authorized_extra_lookup` and a reserved round |
| 17. Run the extra lookup | `authorized_extra_lookup` (16) | The agent calls the source, for example to find which invoice receipt `R77` covers. | `extra_source_response` |
| 18. Check the new records | `extra_source_response` (17), `approved_evidence` (10), source rules (1) | Check the scope, quality, and freshness of the new result. Recheck the earlier records still needed for the answer. | Updated `approved_evidence` (`bundle-61-v2`), then back to 11 |
| 19. Check what the user can see | Answer or clarification (13, via 15), `approved_evidence` (10 or 18), `recipient_permissions` (trusted source at release) | `answer.citation_id` (13) must be in the approved evidence (10 or 18). For a claim about a specific invoice, `answer.invoice_id` (13) must equal `evidence.invoice_id` (10 or 18). Apply disclosure and evidence-support rules. | `checked_response` for the approved recipient |
| 20. Return the answer | `checked_response` (19), `release_capture_ack` (audit) | Save the required release record before returning the answer. | `released_response` to the agent, which shows it to the user |
| 21. Link audit records | `execution_id` (0), records from model calls, data reads, and release | Group the records where `event.execution_id` equals the ID from step 0. | Audit trail for `flow-61` |

## Open questions

- Steps 0–1. Which verified identities, delegation, and supplier IDs can the app or gateway pass to EADP? Who keeps the execution and context IDs? Who approves the workflow-to-contract mapping? What distinguishes two uses of the same API, and what happens if zero or several contracts match?
- Steps 1–4. Where do tool definitions and schemas live? How does EADP filter them? What format must the model use for names, arguments, scope, and lookup order? Which checks belong to EADP and which to GIAC?
- Steps 5–7. Who resolves supplier and invoice IDs? Where does EADP authorize the read, and which component stops a denied call? The source API owns the SQL in this example.
- Steps 8–10. Where do we hold results? Who owns the versioned response schema, and how does the contract refer to it? Which metadata applies to the actual result, and what do we retain after release?
- Steps 11–14 and 19–20. How do we recheck permission and freshness before inference? What can we check directly in the output fields? How do we check that a written conclusion follows from the cited evidence?
- Release. If an HR report goes to Finance, where do we get the recipient’s identity? When should EADP mask data, hold the answer, or ask for clarification? The app could let the user pick an audience.
- Steps 15–21. Who enforces the extra lookup limit and rechecks permissions and freshness? Which records have to be saved before a call or release, and which IDs tie them together?
- Integration. Which component performs each check and can stop the flow? What can we reuse in the EADP reference, OPA with OpenMetadata, or an AIDP-led approach? What changes does the customer app need?

## Pilot

- First, use the local PostgreSQL API and four read-only tools to answer an invoice question through mini-SWE-agent and GIAC.
- Next, authenticate the agent and enforce data access using the verified requesting user's permissions. Test an allowed read and a denied read.
- A later phase may use Scott's Vision example or add contract checks for freshness and fitness.
