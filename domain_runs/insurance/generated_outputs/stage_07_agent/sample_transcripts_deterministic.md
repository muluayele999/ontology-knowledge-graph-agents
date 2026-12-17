# Sample agent transcripts: Insurance policy, claims and dental benefits (deterministic, oxigraph)

### Q001 Who is the steward of the Book of Business data product?

- Status: answered; template: CQ01; router: deterministic
- Linked slots: {'data_product': 'Book of Business'}
- Answer: Steward of Book of Business: Marcus Delgado.
- Groundedness: grounded; evidence quads: 1
  - E1 Book of Business | steward | Marcus Delgado | from IDMC

### Q004 Which person stewards the Provider Network Adequacy data product?

- Status: answered; template: CQ01; router: deterministic
- Linked slots: {'data_product': 'Provider Network Adequacy'}
- Answer: The knowledge graph records no steward for Provider Network Adequacy.
- Groundedness: grounded; evidence quads: 0

### Q007 Which tables are upstream of the Dental Utilization data product?

- Status: answered; template: CQ02; router: deterministic
- Linked slots: {'target': 'Dental Utilization'}
- Answer: Tables upstream of Dental Utilization: DENTAL_DB.CURATED.MEMBER_ELIGIBILITY; DENTAL_DB.CURATED.POLICY; DENTAL_DB.CURATED.PROVIDER; DENTAL_DB.RAW.BENEFITS_ENROLLMENT_EXTRACT; DENTAL_DB.RAW.GROUP_POLICY_EXTRACT; DENTAL_DB.RAW.PROVIDER_NETWORK_EXTRACT; claims_lakehouse.bronze.dental_claim_line_extract; claims_lakehouse.silver.dental_claim_line.
- Groundedness: grounded; evidence quads: 10
  - E1 DENTAL_DB.RAW.BENEFITS_ENROLLMENT_EXTRACT | feeds | DENTAL_DB.CURATED.MEMBER_ELIGIBILITY | from rule materialization
  - E2 DENTAL_DB.CURATED.POLICY | feeds | DENTAL_DB.CURATED.MEMBER_ELIGIBILITY | from rule materialization
  - E3 DENTAL_DB.CURATED.MEMBER_ELIGIBILITY | feeds | claims_lakehouse.gold.dental_utilization | from rule materialization
  - E4 claims_lakehouse.silver.dental_claim_line | feeds | claims_lakehouse.gold.dental_utilization | from rule materialization

### Q010 Which data products are affected if claims_lakehouse.bronze.claim_center_extract changes?

- Status: answered; template: CQ03; router: deterministic
- Linked slots: {'table': 'claims_lakehouse.bronze.claim_center_extract'}
- Answer: Data products affected by a change to claims_lakehouse.bronze.claim_center_extract: Claim Triage Queue; Claims Experience; Loss Ratio by Product.
- Groundedness: grounded; evidence quads: 13
  - E1 Loss Ratio by Product | outputPortTable | FINANCE_DB.PRODUCT.LOSS_RATIO_BY_PRODUCT | from IDMC
  - E2 Claims Experience | outputPortTable | claims_lakehouse.gold.claims_experience | from IDMC
  - E3 Claim Triage Queue | outputPortTable | claims_lakehouse.gold.claim_triage_queue | from IDMC
  - E4 claims_lakehouse.silver.claim_payment | feeds | claims_lakehouse.gold.claims_experience | from rule materialization

### Q014 What is the definition of Date of Loss?

- Status: answered; template: CQ04; router: deterministic
- Linked slots: {'term': 'Date of Loss'}
- Answer: Date of Loss has 2 distinct current definitions: "Date on which the insured event occurred." (stated in Claims Data Glossary version 4, IDMC catalog export) and "Date the claim was first reported to the insurer, used to assign claims to a report year." (stated in Finance and Actuarial Glossary version 1).
- Groundedness: grounded; evidence quads: 11
  - E1 Date of Loss | exactMatch | Date of Loss | from https://data.example.org/okga/graph/entity_resolution
  - E2 Date of Loss | hasDefinitionStatement | https://data.example.org/okga/definition/confluence/3003/v1/date-of-lo | from CONFLUENCE
  - E3 https://data.example.org/okga/definition/confluence/3003/v1/date-of-loss | definitionText | Date the claim was first reported to the insurer, used to assign claim | from CONFLUENCE
  - E4 https://data.example.org/okga/definition/confluence/3003/v1/date-of-loss | statedIn | Finance and Actuarial Glossary version 1 | from CONFLUENCE

### Q016 What is the definition of Policyholder?

- Status: answered; template: CQ04; router: deterministic
- Linked slots: {'term': 'Named Insured'}
- Answer: Current definition of Named Insured: "Person or organization named in the policy declarations as the insured." (stated in IDMC catalog export, Policy and Underwriting Glossary version 2).
- Groundedness: grounded; evidence quads: 7
  - E1 Named Insured | exactMatch | Named Insured | from https://data.example.org/okga/graph/entity_resolution
  - E2 Named Insured | hasDefinitionStatement | https://data.example.org/okga/definition/confluence/3002/v2/named-insu | from CONFLUENCE
  - E3 https://data.example.org/okga/definition/confluence/3002/v2/named-insured | definitionText | Person or organization named in the policy declarations as the insured | from CONFLUENCE
  - E4 https://data.example.org/okga/definition/confluence/3002/v2/named-insured | statedIn | Policy and Underwriting Glossary version 2 | from CONFLUENCE

### Q026 Which Homeowners HO-3 policies have policy year 2025?

- Status: answered; template: CQ07; router: deterministic
- Linked slots: {'product': 'Homeowners HO-3', 'policy_year': '2025'}
- Answer: Policies of Homeowners HO-3 written for 2025: POL-100023.
- Groundedness: grounded; evidence quads: 2
  - E1 POL-100023 | policyOfProduct | Homeowners HO-3 | from POLICY_AND_CLAIMS
  - E2 POL-100023 | policyYear | 2025 | from POLICY_AND_CLAIMS

### Q034 Which data products contain data on claims in Personal Auto?

- Status: answered; template: CQ09; router: deterministic
- Linked slots: {'line_of_business': 'Personal Auto'}
- Answer: Data products carrying data on Personal Auto claims: Claim Triage Queue; Claims Experience; Loss Ratio by Product.
- Groundedness: grounded; evidence quads: 29
  - E1 CLM-200005 | claimUnderLineOfBusiness | Personal Auto | from POLICY_AND_CLAIMS
  - E2 Claims Experience | containsDataOnClaim | CLM-200005 | from IDMC
  - E3 CLM-200002 | claimUnderLineOfBusiness | Personal Auto | from POLICY_AND_CLAIMS
  - E4 Claims Experience | containsDataOnClaim | CLM-200002 | from IDMC

### Q038 Which claims are routed to the Special Investigations Unit work queue?

- Status: answered; template: CQ12; router: deterministic
- Linked slots: {'work_queue': 'Special Investigations Unit'}
- Answer: Claims routed to Special Investigations Unit: CLM-200006; CLM-200016; CLM-200020.
- Groundedness: grounded; evidence quads: 6
  - E1 CLM-200016 | routedToWorkQueue | Special Investigations Unit | from POLICY_AND_CLAIMS
  - E2 CLM-200016 | routedByTriageRule | Late reported claim | from POLICY_AND_CLAIMS
  - E3 CLM-200006 | routedToWorkQueue | Special Investigations Unit | from POLICY_AND_CLAIMS
  - E4 CLM-200006 | routedByTriageRule | Late reported claim | from POLICY_AND_CLAIMS

### Q042 Which business terms have conflicting definitions across sources?

- Status: answered; template: CQ10; router: deterministic
- Linked slots: {}
- Answer: Terms with conflicting current definitions: Date of Loss; Loss Ratio.
- Groundedness: grounded; evidence quads: 15
  - E1 Loss Ratio | exactMatch | Loss Ratio | from https://data.example.org/okga/graph/entity_resolution
  - E2 Loss Ratio | hasDefinitionStatement | https://data.example.org/okga/definition/idmc/BT-107 | from IDMC
  - E3 https://data.example.org/okga/definition/idmc/BT-107 | definitionText | Incurred losses divided by earned premium for the same period. | from IDMC
  - E4 Loss Ratio | exactMatch | Loss Ratio | from https://data.example.org/okga/graph/entity_resolution
