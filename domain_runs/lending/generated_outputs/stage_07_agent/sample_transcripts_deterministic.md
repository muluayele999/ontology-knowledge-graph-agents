# Sample agent transcripts: Consumer and commercial lending (deterministic, oxigraph)

### Q001 Who is the steward of the Origination Funnel data product?

- Status: answered; template: CQ01; router: deterministic
- Linked slots: {'data_product': 'Origination Funnel'}
- Answer: Steward of Origination Funnel: Hannah Whitaker.
- Groundedness: grounded; evidence quads: 1
  - E1 Origination Funnel | steward | Hannah Whitaker | from IDMC

### Q005 Which tables are upstream of the Credit Loss Forecast data product?

- Status: answered; template: CQ02; router: deterministic
- Linked slots: {'target': 'Credit Loss Forecast'}
- Answer: Tables upstream of Credit Loss Forecast: ORIGINATION_DB.CURATED.APPLICATION; ORIGINATION_DB.CURATED.LOAN; ORIGINATION_DB.RAW.LOS_APPLICATION_EXTRACT; ORIGINATION_DB.RAW.LOS_DISBURSEMENT_EXTRACT; RISK_DB.CURATED.CHARGE_OFF; RISK_DB.CURATED.RISK_GRADE_ASSIGNMENT; RISK_DB.RAW.CREDIT_BUREAU_EXTRACT; SERVICING_DB.CURATED.LOAN; SERVICING_DB.CURATED.PAYMENT; SERVICING_DB.RAW.CORE_SERVICING_EXTRACT; SERVICING_DB.RAW.PAYMENT_TRANSACTION_EXTRACT.
- Groundedness: grounded; evidence quads: 16
  - E1 RISK_DB.CURATED.CHARGE_OFF | feeds | SERVICING_DB.CURATED.LOAN | from rule materialization
  - E2 ORIGINATION_DB.CURATED.LOAN | feeds | SERVICING_DB.CURATED.LOAN | from rule materialization
  - E3 SERVICING_DB.RAW.CORE_SERVICING_EXTRACT | feeds | SERVICING_DB.CURATED.LOAN | from rule materialization
  - E4 ORIGINATION_DB.RAW.LOS_APPLICATION_EXTRACT | feeds | ORIGINATION_DB.CURATED.APPLICATION | from rule materialization

### Q010 Which data products are affected if RISK_DB.RAW.CREDIT_BUREAU_EXTRACT changes?

- Status: answered; template: CQ03; router: deterministic
- Linked slots: {'table': 'RISK_DB.RAW.CREDIT_BUREAU_EXTRACT'}
- Answer: Data products affected by a change to RISK_DB.RAW.CREDIT_BUREAU_EXTRACT: Collections Worklist; Credit Loss Forecast; Delinquency Roll Rate; Origination Funnel; Portfolio Risk Summary.
- Groundedness: grounded; evidence quads: 23
  - E1 Collections Worklist | outputPortTable | SERVICING_DB.PRODUCT.COLLECTIONS_WORKLIST | from IDMC
  - E2 Origination Funnel | outputPortTable | ORIGINATION_DB.PRODUCT.ORIGINATION_FUNNEL | from IDMC
  - E3 Credit Loss Forecast | outputPortTable | RISK_DB.PRODUCT.CREDIT_LOSS_FORECAST | from IDMC
  - E4 Portfolio Risk Summary | outputPortTable | RISK_DB.PRODUCT.PORTFOLIO_RISK_SUMMARY | from IDMC

### Q014 What is the definition of Days Past Due?

- Status: answered; template: CQ04; router: deterministic
- Linked slots: {'term': 'Days Past Due'}
- Answer: Days Past Due has 2 distinct current definitions: "Number of days since the last payment was received." (stated in Credit Risk Glossary version 2) and "Number of days since the oldest unpaid scheduled payment was due." (stated in IDMC catalog export, Servicing and Collections Glossary version 1).
- Groundedness: grounded; evidence quads: 11
  - E1 Days Past Due | exactMatch | DPD | from https://data.example.org/okga/graph/entity_resolution
  - E2 DPD | hasDefinitionStatement | https://data.example.org/okga/definition/confluence/4002/v1/dpd | from CONFLUENCE
  - E3 https://data.example.org/okga/definition/confluence/4002/v1/dpd | definitionText | Number of days since the oldest unpaid scheduled payment was due. | from CONFLUENCE
  - E4 https://data.example.org/okga/definition/confluence/4002/v1/dpd | statedIn | Servicing and Collections Glossary version 1 | from CONFLUENCE

### Q018 Which columns in the Origination Funnel data product hold personal data?

- Status: answered; template: CQ05; router: deterministic
- Linked slots: {'data_product': 'Origination Funnel'}
- Answer: Personal data columns exposed by Origination Funnel: ORIGINATION_DB.PRODUCT.ORIGINATION_FUNNEL.LOAN_OFFICER_NAME.
- Groundedness: grounded; evidence quads: 3
  - E1 Origination Funnel | outputPortTable | ORIGINATION_DB.PRODUCT.ORIGINATION_FUNNEL | from IDMC
  - E2 ORIGINATION_DB.PRODUCT.ORIGINATION_FUNNEL | hasColumn | ORIGINATION_DB.PRODUCT.ORIGINATION_FUNNEL.LOAN_OFFICER_NAME | from SNOWFLAKE_PROD
  - E3 ORIGINATION_DB.PRODUCT.ORIGINATION_FUNNEL.LOAN_OFFICER_NAME | hasClassificationTag | DATA_CLASSIFICATION=PERSONAL_DATA | from SNOWFLAKE_PROD

### Q022 Which physical columns implement the business term Loan Number?

- Status: answered; template: CQ06; router: deterministic
- Linked slots: {'term': 'Loan Number'}
- Answer: Columns implementing Loan Number: ORIGINATION_DB.CURATED.LOAN.LOAN_ID; SERVICING_DB.CURATED.LOAN.LOAN_ID; SERVICING_DB.RAW.CORE_SERVICING_EXTRACT.LOAN_NUMBER.
- Groundedness: grounded; evidence quads: 6
  - E1 Loan Number | exactMatch | Loan ID | from https://data.example.org/okga/graph/entity_resolution
  - E2 SERVICING_DB.CURATED.LOAN.LOAN_ID | implementsTerm | Loan ID | from CONFLUENCE
  - E3 Loan Number | exactMatch | Loan Number | from https://data.example.org/okga/graph/entity_resolution
  - E4 ORIGINATION_DB.CURATED.LOAN.LOAN_ID | implementsTerm | Loan Number | from IDMC

### Q026 Which 30 Year Fixed Mortgage loans were originated in 2024?

- Status: answered; template: CQ07; router: deterministic
- Linked slots: {'loan_product': '30 Year Fixed Mortgage', 'origination_year': '2024'}
- Answer: Loans of 30 Year Fixed Mortgage originated in 2024: LN-300003; LN-300004; LN-300005.
- Groundedness: grounded; evidence quads: 6
  - E1 LN-300004 | loanOfProduct | 30 Year Fixed Mortgage | from LOAN_SERVICING
  - E2 LN-300004 | originationYear | 2024 | from LOAN_SERVICING
  - E3 LN-300003 | loanOfProduct | 30 Year Fixed Mortgage | from LOAN_SERVICING
  - E4 LN-300003 | originationYear | 2024 | from LOAN_SERVICING

### Q034 Which data products contain data on loans in Residential Mortgage?

- Status: answered; template: CQ09; router: deterministic
- Linked slots: {'portfolio': 'Residential Mortgage'}
- Answer: Data products carrying data on loans in Residential Mortgage: Collections Worklist; Credit Loss Forecast; Delinquency Roll Rate; Portfolio Risk Summary.
- Groundedness: grounded; evidence quads: 76
  - E1 LN-300017 | loanInPortfolio | Residential Mortgage | from LOAN_SERVICING
  - E2 Portfolio Risk Summary | containsDataOnLoan | LN-300017 | from IDMC
  - E3 Credit Loss Forecast | containsDataOnLoan | LN-300017 | from IDMC
  - E4 Delinquency Roll Rate | containsDataOnLoan | LN-300017 | from IDMC

### Q038 Which loans are in the 90 Days Past Due status?

- Status: answered; template: CQ12; router: deterministic
- Linked slots: {'delinquency_status': '90 Days Past Due'}
- Answer: Loans in the 90 Days Past Due status: LN-300007; LN-300009; LN-300013; LN-300039; LN-300042.
- Groundedness: grounded; evidence quads: 5
  - E1 LN-300009 | currentDelinquencyStatus | 90 Days Past Due | from LOAN_SERVICING
  - E2 LN-300039 | currentDelinquencyStatus | 90 Days Past Due | from LOAN_SERVICING
  - E3 LN-300013 | currentDelinquencyStatus | 90 Days Past Due | from LOAN_SERVICING
  - E4 LN-300007 | currentDelinquencyStatus | 90 Days Past Due | from LOAN_SERVICING

### Q042 Which business terms have conflicting definitions across sources?

- Status: answered; template: CQ10; router: deterministic
- Linked slots: {}
- Answer: Terms with conflicting current definitions: Days Past Due; Origination Date.
- Groundedness: grounded; evidence quads: 18
  - E1 Days Past Due | exactMatch | Days Past Due | from https://data.example.org/okga/graph/entity_resolution
  - E2 Days Past Due | hasDefinitionStatement | https://data.example.org/okga/definition/confluence/4003/v2/days-past- | from CONFLUENCE
  - E3 https://data.example.org/okga/definition/confluence/4003/v2/days-past-due | definitionText | Number of days since the last payment was received. | from CONFLUENCE
  - E4 Days Past Due | exactMatch | Days Past Due | from https://data.example.org/okga/graph/entity_resolution
