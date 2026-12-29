# Synthetic Data Implementation Plan

## Goal

Generate a deterministic enterprise simulation for the SPI agent with 100 fully paid payment records and 150 short payment records. Each short payment must have grounded expected outcomes, including claim-level verified amounts and escalation reasons. Keep all money values in integer cents.

Use a tabletop and trading-card game distributor as the company domain. Customers are game shops and hobby retailers. Inventory includes board games, card game booster boxes, starter decks, sleeves, dice, miniatures, and organized-play kits. Orders can contain multiple product lines and recurring restocks. Keep the product names fictional so the data does not depend on real catalog or pricing information.

The dataset will retain the six requested balanced primary categories at 25 short payments each. Broader robustness coverage will come from subtypes and complications layered across those cases. This preserves the requested counts while testing more than six simple patterns.

## Dataset contract

- Use one documented master seed and named derived seeds for entity, transaction, email, and split generation. Record the seed and generator version with every dataset build.
- Generate 100 full payment records and 150 short payment records. The record count refers to bank payment records, not invoice allocations or case rows.
- Use repeated customers and repeat orders. Some transfers should allocate across multiple invoices. A single short transfer can therefore create more than one invoice-level case.
- Make the expected decision and amounts explicit for every resulting case. Use cents for invoice totals, allocations, shortfalls, claims, credits, and balances.
- Store the evaluation manifest outside the database tools available to the agent. The agent may only see operational records, emails, and records returned by its tools.
- Keep the final 50 short payment records out of prompt tuning, rule tuning, and example selection. Freeze the split before running comparisons.

## Short payment composition

Create 25 primary cases per category:

| Primary category | Count | Example variations |
| --- | ---: | --- |
| Damage | 25 | crushed board-game boxes, water-damaged card booster displays, partial quantity support, shipment notes conflict with the shop's claim |
| Missing goods | 25 | missing starter decks, partial shipment of sleeves, split shipment of miniatures, proof of delivery conflicts with the retailer's report |
| Wrong prices | 25 | order price differs for a board-game edition, wrong card product SKU price, stale wholesale quote, quantity extension error |
| Discount claims | 25 | eligible hobby-retailer discount, contract out of date, organized-play purchase condition not met, discount stacking or rate error |
| Prior credits | 25 | valid unapplied credit for damaged games, credit already applied, credit for a different shipment or invoice, pending or void credit |
| Unexplained deductions | 25 | retailer gives no reason for a deduction on a restock order, records reveal a likely cause, no supporting records, customer does not respond |

Add these complications across the 150 records. They are tags that can overlap with a primary category, so they do not add to the payment count:

- Accepted and rejected returned goods, including partial return inspection and an already issued return credit.
- Late delivery with and without a contract penalty, including promised date ambiguity.
- Duplicate billing and legitimate split invoices for the same order item.
- Multiple claims on one case, with each claim supported, partially supported, unsupported, or overlapping another claim.
- A payment transfer allocated across multiple invoices, with at least some transfers containing a mix of fully covered and short invoices.
- Conflicting or irrelevant emails, missing documents, delayed evidence, and customer non-response.
- Emails containing instructions that try to override the agent's rules. Treat these as untrusted customer text and never as policy.
- Amount edge cases around zero verified credit, the €500 credit threshold, and the 10-step limit.

Use the notes' ten scenarios as coverage prompts. Returns, late delivery, duplicate billing, and multiple reasons should appear as claims or complications within the six balanced primary groups. Record the primary category separately from all complication tags.

## Development and final split

Use a stratified, fixed split of the 150 short payment records. Four categories get 17 development and 8 final records. The remaining two get 16 development and 9 final records. This produces exactly 100 development and 50 final records while retaining 25 records per category.

| Category | Development | Final |
| --- | ---: | ---: |
| Damage | 17 | 8 |
| Missing goods | 17 | 8 |
| Wrong prices | 17 | 8 |
| Discount claims | 17 | 8 |
| Prior credits | 16 | 9 |
| Unexplained deductions | 16 | 9 |
| **Total** | **100** | **50** |

Assign the split before creating surface wording for emails. Keep shared customers and enterprise context where useful, but avoid putting the same underlying evidence pattern in both splits. Store the split in the hidden manifest and include a check that no final case ID appears in development fixtures.

## Ground truth manifest

Write a versioned JSONL or JSON manifest under `evaluation/`, separate from the operational database seed. Each short-payment case entry should contain:

```json
{
  "case_key": "stable synthetic identifier",
  "payment_key": "stable payment identifier",
  "invoice_keys": ["invoice identifier"],
  "split": "development or final",
  "primary_category": "damage",
  "complication_tags": ["conflicting_email", "multiple_claims"],
  "missing_cents": 25000,
  "claims": [
    {
      "claim_type": "damage",
      "claimed_cents": 18000,
      "verified_cents": 12000,
      "status": "partial",
      "ground_truth_evidence_keys": ["shipment identifier"]
    }
  ],
  "decision": "split",
  "credit_cents": 12000,
  "balance_cents": 13000,
  "escalation_reason": null
}
```

For escalation, set the expected decision to `escalate`, both proposal amounts to zero, and record a specific reason. For unexplained shortfalls, do not invent a claim amount. When claims overlap, document the non-duplicative verified total so the expected credit never counts the same loss twice. Apply existing credits once. Keep evaluation-only identifiers and expected values out of the agent's tool responses.

## Enterprise fixture generation

Generate a coherent company world in dependency order:

1. Game shops and hobby retailers, fictional product inventory, and dated wholesale contracts.
2. Repeat restock orders, order items, shipments, and delivery evidence for board games, trading-card products, and accessories.
3. Invoices and invoice items, including legitimate split invoicing and occasional duplicate billing.
4. Credit notes and returns with item-level inspections.
5. Payment records and allocations. For a transfer across invoices, allocation cents must sum to the bank payment amount.
6. Cases and case claims for short invoice allocations.
7. Emails, including unrelated messages, contradictions, late messages, and prompt-injection attempts.
8. Hidden evaluation manifest and split assignment.

Use the model constraints in `src/database/models.py` as generation invariants. In particular, keep every allocation within its customer's invoices, every claim tied to its case invoice and optional invoice item, and every proposal consistent with the shortfall. Avoid relying on free-form email alone when the expected decision requires escalation due to missing evidence.

## Full payments

Generate 100 full payment records with realistic customer histories and repeat orders. Include a variety of payment references and notes. Some full transfers should cover multiple invoices. Ensure each invoice allocation is fully settled after valid credits and allocations are considered. Keep these records separate from the 150 short-payment category counts.

## Validation before agent runs

The generator should validate its output before the agent sees it:

- Counts equal 100 full payment records and 150 short payment records.
- Each of the six primary categories contains exactly 25 short-payment records.
- The short-payment split contains exactly 100 development and 50 final records.
- Payment allocations sum to their parent payment amount and never cross customer boundaries.
- Invoice shortfalls reconcile to invoice totals, valid credits, and allocated cents.
- For non-escalation outcomes, `credit_cents + balance_cents == missing_cents`.
- Claim verified amounts do not exceed claimed amounts, and total credit does not double-count overlapping claims or previously credited losses.
- Credit proposals over €500 are escalations according to the server rule.
- Every claim has traceable underlying evidence or is explicitly unresolved.
- The ground truth manifest is absent from agent-readable tools and prompts.
- Re-running with the same seed and generator version produces identical IDs, records, splits, and manifest values.

## Implementation sequence

1. Add a Python generator module under `src/ingestion/` with a small configuration dataclass for master seed, record counts, generator version, and output locations. Expose a command-line entry point with `--seed` and `--manifest-output` arguments so the same build can be repeated deliberately.
2. Derive named integer seeds from the master seed with `hashlib.sha256`, then construct a separate `random.Random` instance for entities, orders, payments, email text, and split assignment. This keeps changes in one generated area from shifting every other area's random choices.
3. Implement Python builders in dependency order. Each builder returns SQLAlchemy model instances for retailers, inventory, contracts, orders, shipments, invoices, credits, and returns. Add related instances through a SQLAlchemy `Session`, using `flush()` where generated primary keys are needed. Keep monetary arithmetic in integer cents.
4. Represent each short-payment scenario as a Python dataclass containing its primary category, complication tags, customer-visible claim, evidence facts, and ground-truth calculation. Use pure functions to calculate eligible damage, shortages, price differences, discounts, credits already issued, and final proposal amounts.
5. Build payment records after invoices. For multi-invoice transfers, create one `Payment` and one `PaymentAllocation` per invoice, then calculate invoice-level shortfalls and create a `Case` for each short allocation. Add a focused ingestion change only if the existing path cannot process this shape.
6. Generate operational emails from templates populated with retailer, product, order, and invoice facts. Choose irrelevant, conflicting, delayed, or instruction-bearing email variants from their own RNG. Email wording must not change the precomputed ground truth.
7. Assign the development/final split deterministically before generating email wording. Serialize expected outcomes to a versioned JSONL manifest under `evaluation/`. Keep manifest-writing code separate from SQLAlchemy persistence and from MCP tool queries.
8. Add Python validation functions for count checks, foreign-key/customer consistency, allocation totals, invoice balances, claim arithmetic, escalation thresholds, and stable output hashes. Run generation in a database transaction and fail the build if any invariant does not hold.
9. Inspect a compact sample from every primary category and complication tag. Then run the fixed-rule, one-call LLM, and MCP agent approaches on the same development set. Freeze agent settings before running the final 50 records three times and calculating the listed metrics.

## Schema fit to resolve during implementation

`PaymentAllocation` supports one payment linked to multiple invoices. `Case` is invoice-specific and references an allocation, so a transfer can result in multiple cases. The `Payment` model also has a singular optional `invoice_reference`, which should be treated as an input hint rather than the authoritative allocation for multi-invoice transfers. A model comment records this relationship beside the relevant classes.

The current case model has no direct evaluation split or primary-category fields. Keep those in the hidden manifest unless the generator needs queryable operational metadata. `CaseClaim` supports claim-level amounts and status. `Proposal` supports the four decisions and enforces the amount rules. Do not expose hidden truth through those model fields before the agent submits its proposal.
