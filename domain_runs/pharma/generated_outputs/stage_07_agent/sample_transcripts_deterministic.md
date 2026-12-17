# Sample agent transcripts: Pharma research and development (deterministic, oxigraph)

### Q001 Who is the steward of the Study Enrollment Summary data product?

- Status: answered; template: CQ01; router: deterministic
- Linked slots: {'data_product': 'Study Enrollment Summary'}
- Answer: Steward of Study Enrollment Summary: Dana Whitfield.
- Groundedness: grounded; evidence quads: 1
  - E1 Study Enrollment Summary | steward | Dana Whitfield | from IDMC

### Q004 Which person stewards the Compound Potency Panel data product?

- Status: answered; template: CQ01; router: deterministic
- Linked slots: {'data_product': 'Compound Potency Panel'}
- Answer: The knowledge graph records no steward for Compound Potency Panel.
- Groundedness: grounded; evidence quads: 0

### Q005 Which tables are upstream of the Study Enrollment Summary data product?

- Status: answered; template: CQ02; router: deterministic
- Linked slots: {'target': 'Study Enrollment Summary'}
- Answer: Tables upstream of Study Enrollment Summary: CLINICAL_DB.CURATED.SITE; CLINICAL_DB.CURATED.STUDY; CLINICAL_DB.CURATED.STUDY_SITE_ENROLLMENT; CLINICAL_DB.CURATED.SUBJECT; CLINICAL_DB.RAW.CTMS_SITE_EXTRACT; CLINICAL_DB.RAW.CTMS_STUDY_EXTRACT; CLINICAL_DB.RAW.EDC_SUBJECT_EXTRACT; RESEARCH_DB.CURATED.COMPOUND.
- Groundedness: grounded; evidence quads: 10
  - E1 CLINICAL_DB.CURATED.STUDY_SITE_ENROLLMENT | feeds | CLINICAL_DB.PRODUCT.STUDY_ENROLLMENT_SUMMARY | from rule materialization
  - E2 CLINICAL_DB.CURATED.STUDY | feeds | CLINICAL_DB.PRODUCT.STUDY_ENROLLMENT_SUMMARY | from rule materialization
  - E3 CLINICAL_DB.CURATED.SITE | feeds | CLINICAL_DB.PRODUCT.STUDY_ENROLLMENT_SUMMARY | from rule materialization
  - E4 CLINICAL_DB.RAW.EDC_SUBJECT_EXTRACT | feeds | CLINICAL_DB.CURATED.SUBJECT | from rule materialization

### Q010 Which data products are affected if RESEARCH_DB.CURATED.COMPOUND changes?

- Status: answered; template: CQ03; router: deterministic
- Linked slots: {'table': 'RESEARCH_DB.CURATED.COMPOUND'}
- Answer: Data products affected by a change to RESEARCH_DB.CURATED.COMPOUND: Adverse Event Signal Input; Compound Potency Panel; Study Enrollment Summary.
- Groundedness: grounded; evidence quads: 7
  - E1 Adverse Event Signal Input | outputPortTable | SAFETY_DB.PRODUCT.AE_SIGNAL_INPUT | from IDMC
  - E2 Compound Potency Panel | outputPortTable | RESEARCH_DB.PRODUCT.COMPOUND_POTENCY_PANEL | from IDMC
  - E3 Study Enrollment Summary | outputPortTable | CLINICAL_DB.PRODUCT.STUDY_ENROLLMENT_SUMMARY | from IDMC
  - E4 RESEARCH_DB.CURATED.COMPOUND | feeds | CLINICAL_DB.CURATED.STUDY | from rule materialization

### Q014 What is the definition of Enrolled Subject?

- Status: answered; template: CQ04; router: deterministic
- Linked slots: {'term': 'Enrolled Subject'}
- Answer: Enrolled Subject has 2 distinct current definitions: "A subject who has signed informed consent and has been randomized to a treatment arm." (stated in Clinical Data Glossary version 3, IDMC catalog export) and "A subject who has signed informed consent." (stated in Safety Data Glossary version 5).
- Groundedness: grounded; evidence quads: 11
  - E1 Enrolled Subject | exactMatch | Enrolled Subject | from https://data.example.org/okga/graph/entity_resolution
  - E2 Enrolled Subject | hasDefinitionStatement | https://data.example.org/okga/definition/idmc/BT-005 | from IDMC
  - E3 https://data.example.org/okga/definition/idmc/BT-005 | definitionText | A subject who has signed informed consent and has been randomized to a | from IDMC
  - E4 Enrolled Subject | exactMatch | Enrolled Subject | from https://data.example.org/okga/graph/entity_resolution

### Q016 What is the definition of Randomization Date?

- Status: answered; template: CQ04; router: deterministic
- Linked slots: {'term': 'Randomization Date'}
- Answer: Randomization Date has 2 distinct current definitions: "Date of randomization as recorded in the interactive response technology system." (stated in IDMC catalog export) and "Date the subject was randomized to a treatment arm." (stated in Clinical Data Glossary version 3).
- Groundedness: grounded; evidence quads: 7
  - E1 Randomization Date | exactMatch | Randomization Date | from https://data.example.org/okga/graph/entity_resolution
  - E2 Randomization Date | hasDefinitionStatement | https://data.example.org/okga/definition/idmc/BT-004 | from IDMC
  - E3 https://data.example.org/okga/definition/idmc/BT-004 | definitionText | Date of randomization as recorded in the interactive response technolo | from IDMC
  - E4 Randomization Date | exactMatch | Randomisation Date | from https://data.example.org/okga/graph/entity_resolution

### Q026 Which phase 3 studies investigate Alderinib?

- Status: answered; template: CQ07; router: deterministic
- Linked slots: {'compound': 'Alderinib', 'phase': '3'}
- Answer: Phase 3 studies of Alderinib: STUDY-1003.
- Groundedness: grounded; evidence quads: 2
  - E1 STUDY-1003 | investigatesCompound | Alderinib | from CTMS
  - E2 STUDY-1003 | phaseNumber | 3 | from CTMS

### Q038 Which business terms have conflicting definitions across sources?

- Status: answered; template: CQ10; router: deterministic
- Linked slots: {}
- Answer: Terms with conflicting current definitions: Enrolled Subject; Randomization Date.
- Groundedness: grounded; evidence quads: 15
  - E1 Enrolled Subject | exactMatch | Enrolled Subject | from https://data.example.org/okga/graph/entity_resolution
  - E2 Enrolled Subject | hasDefinitionStatement | https://data.example.org/okga/definition/confluence/1002/v5/enrolled-s | from CONFLUENCE
  - E3 https://data.example.org/okga/definition/confluence/1002/v5/enrolled-subject | definitionText | A subject who has signed informed consent. | from CONFLUENCE
  - E4 Enrolled Subject | exactMatch | Enrolled Subject | from https://data.example.org/okga/graph/entity_resolution

### Q040 What was the total budget approved for STUDY-1004?

- Status: declined; template: none; router: deterministic
- Linked slots: {}
- Answer: I cannot answer this from the knowledge graph. No competency query covers this question.
- Groundedness: not_applicable; evidence quads: 0
