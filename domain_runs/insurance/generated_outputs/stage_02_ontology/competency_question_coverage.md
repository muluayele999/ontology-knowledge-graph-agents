# Competency question coverage: Insurance policy, claims and dental benefits

| Question | Title | Ontology terms used | Undeclared |
|---|---|---|---|
| CQ01 | Steward of a data product | okg:DataProduct, okg:steward | none |
| CQ02 | Tables upstream of a data product or table | okg:DataProduct, okg:DatabaseTable, okg:feeds, okg:outputPortTable | none |
| CQ03 | Data products affected by a change to a table | okg:DataProduct, okg:DatabaseTable, okg:feeds, okg:outputPortTable | none |
| CQ04 | Current definitions of a business term across sources | okg:CanonicalBusinessTerm, okg:definitionText, okg:hasDefinitionStatement, okg:pageStatus, okg:statedIn | none |
| CQ05 | Personal data columns exposed by a data product | okg:DataProduct, okg:hasClassificationTag, okg:hasColumn, okg:outputPortTable | none |
| CQ06 | Physical columns that implement a business term | okg:CanonicalBusinessTerm, okg:hasDefinitionStatement, okg:implementsTerm, okg:pageStatus, okg:statedIn | none |
| CQ07 | Policies of an insurance product in a policy year | ins:InsuranceProduct, ins:policyOfProduct, ins:policyYear | none |
| CQ08 | Data quality rules on the columns of a table | okg:DatabaseTable, okg:appliesToColumn, okg:hasColumn | none |
| CQ09 | Data products that carry data on claims in a line of business | ins:LineOfBusiness, ins:claimUnderLineOfBusiness, ins:containsDataOnClaim | none |
| CQ10 | Business terms with conflicting current definitions | okg:CanonicalBusinessTerm, okg:definitionText, okg:hasDefinitionStatement, okg:pageStatus, okg:statedIn | none |
| CQ12 | Claims routed to a work queue, with the triage rule that routed each one | ins:WorkQueue, ins:routedByTriageRule, ins:routedToWorkQueue | none |

CQ11 (questions the graph cannot answer) has no template by design. The agent declines.

## Classes not populated by any mapping or template

- none
