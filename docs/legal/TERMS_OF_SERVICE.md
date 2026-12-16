# Ponder: General Terms of Service

**Version:** 0.1-draft · **Date:** 2026-12-10 · **Status: DRAFT. NOT IN FORCE.**

> **This document has not been reviewed by a lawyer and may not be published or
> presented to any user in this state.** It is a drafting input prepared so that counsel
> has a complete, factually grounded starting text. Every clause marked **[COUNSEL]**
> states a position that Ponder's operator and its legal advisers must settle. A
> **[COUNSEL]** marker means the sentence beside it is a placeholder for a decision, and
> it is not a recommendation.
>
> Structure follows the MINERVA General Terms of Service (LCSB, University of Luxembourg,
> last updated 2019-06-13, https://minerva.pages.uni.lu/tos/), which are
> "© Université du Luxembourg, All rights reserved". Only the clause structure is
> followed. No wording is taken from that document.
>
> **Gate:** these terms and the privacy notice must be in force, with counsel's sign-off
> recorded in the decision log, before any person other than the owner can reach a Ponder
> instance (revised plan, gate G4/G6).

---

## 1. Definitions

| Term | Meaning in these terms |
|---|---|
| **Ponder** | The software and the instance of it operated by the Operator, including its web interface and its API. |
| **Operator** | **[COUNSEL]** The legal entity that operates this instance and acts as data controller for account data. The entity is owner decision OD-24 and is not yet named. |
| **User** | A natural person holding an account on this instance. |
| **Account states** | `pending` (requested, awaiting an administrator's approval), `approved`, `suspended`, `closed`. |
| **Project** | A workspace holding assessments, with a privacy level of private, platform or public. |
| **Component** | An assessment, entity or export inside a project. A component may be set more open than its project, with an explicit confirmation at the time of the change. `public` may be set only by a tool administrator. |
| **Assessment** | A weight-of-evidence draft produced by Ponder for a Key Event Relationship, a Key Event or an Adverse Outcome Pathway. |
| **Grounded statement** | A sentence extracted from a publication, stored with the verbatim span it was taken from and the identifier of its source. |
| **Evidence bank** | The installation-wide store of grounded statements and of the validation decisions recorded against them. |
| **Export** | A file Ponder produces from an assessment. Exports are proposals for a person to review and submit elsewhere. |
| **BYOK** | "Bring your own key": the User supplies their own LLM provider API key, which Ponder uses for that User's runs. |
| **Server key** | An LLM provider API key held by the Operator and used on behalf of Users, subject to quotas. |

## 2. The service

**2.1 What Ponder does.** Ponder searches open-access literature, extracts statements with
their verbatim spans, assembles weight-of-evidence assessment drafts against the OECD
AOP Developers' Handbook rubrics, keeps those statements in an Evidence bank, and produces
exports.

**2.2 What Ponder is not.** Ponder is an independent third-party tool. It is not part of
AOP-Wiki, of the AOP Knowledge Base, of the OECD, or of any body that maintains or endorses
Adverse Outcome Pathways. Nothing Ponder produces has authoritative status, and no output
of Ponder is an OECD or AOP-Wiki document. Ponder never writes to AOP-Wiki. An export is a
proposal for a person to review and to submit through AOP-Wiki's own author interface.

**2.3 Intended use.** Ponder is for scientific work on published literature and mechanistic
knowledge, by people competent to judge that literature.

**2.4 Out of scope.** Ponder is not a regulatory submission system, not a compliance check,
not a review or endorsement workflow, and not a publication queue. Its output is not
regulatory advice, is not a safety assessment, and is not a substitute for the judgement of
a qualified expert.

**2.5 Checks performed inside Ponder.** Where Ponder reports that an assessment was checked,
accepted, validated or found fit for export, that is a statement about a step taken inside
this installation by a named User or by an automated safety check. It is never a review, an
endorsement, an approval or a validation by any external body.

**2.6 AI output.** Assessment drafts, ratings and narrative text are produced by a large
language model. They can be wrong, incomplete or misleading, including where they are
presented beside a verbatim quotation. Every output requires expert review before use.

**2.7 Availability.** **[COUNSEL]** This instance is pre-release research software. No
availability, continuity or data-retention commitment is made. State whether any is.

## 3. Account data

**3.1 What is collected.** Email address, name, affiliation, ORCID iD, account state and its
history, the timestamp and version of the acceptance of these terms, and session records. An
account may exist with an ORCID iD and no password.

**3.2 Activity attribution.** Actions that change shared state are recorded in an audit log
with the acting User's identifier and a timestamp. Validation decisions in the Evidence bank
carry the identifier of the User who made them and are shown to other Users with that
attribution.

**3.3 Purpose and legal basis.** **[COUNSEL]** Account data is processed to provide the
service under GDPR Article 6(1)(b) (performance of a contract) and, for the audit log, under
Article 6(1)(f) (legitimate interests in the integrity and traceability of shared scientific
records). Confirm both bases and the balancing test for the second.

**3.4 Privacy notice.** The processing of personal data is described in the privacy notice,
which forms part of these terms: [`PRIVACY_NOTICE.md`](PRIVACY_NOTICE.md).

**3.5 Membership.** Project creators request membership for a User and an administrator
approves it. A User whose account is `pending` sees only their own account state and their
own ORCID iD, and nothing else on the instance.

## 4. Fees and the cost of model calls

**4.1 Ponder itself.** **[COUNSEL]** Access to this instance is provided free of charge.
Confirm.

**4.2 Who pays the LLM provider.** A User running with their own key (BYOK) pays their own
provider under their own contract with that provider, and that contract applies to their use
in addition to these terms. A User running against the Operator's server key does so inside
quotas set by the Operator, which may be changed or withdrawn at any time.

**4.3 No resale.** A User may not resell access, or use the server key to serve third
parties.

## 5. Processing, sub-processors, security and transfers

**5.1 Acceptable content.** Ponder is for published literature and mechanistic knowledge. A
User must not place personal data, health data about any identifiable person, or confidential
third-party data into prompts, notes, authored entities, uploaded files or any other field.
This applies to free-text fields as much as to structured ones.

**5.2 Text leaves this instance.** Ponder sends text to third parties as an ordinary part of
how it works. Running an assessment sends search terms, passages of retrieved publications,
and the User's own notes and instructions to the configured LLM provider, and sends queries
to literature services. A User who does not accept this cannot use the service.

**5.3 Sub-processor and data-flow register.** The third parties that receive data, what each
receives, the purpose, the region and the transfer mechanism are listed in
[`SUBPROCESSORS.md`](SUBPROCESSORS.md). That register is part of these terms. **[COUNSEL]**
MINERVA's clause requires prior approval before a sub-processor is added. Decide whether
Ponder commits to notice, to notice with a right to object, or to approval, and over what
period.

**5.4 Transfers outside the EU.** **[COUNSEL]** LLM providers and other services named in the
register may process data outside the EU and the EEA. Name the transfer mechanism for each
(adequacy decision, Standard Contractual Clauses, or an EU-region endpoint), confirm each
against the provider's current terms, and state the outcome in the register. No transfer
position is asserted in this draft.

**5.5 Security.** **[COUNSEL]** Describe only the measures that are in place at the time of
publication. At the date of this draft the open items include encryption of stored provider
keys, session-token hashing, rate limiting and security headers; they are tracked in Phase 2
of the revised plan. Do not publish a security description before that phase's gate passes.

**5.6 Breach notification.** **[COUNSEL]** The Operator will notify affected Users of a
personal-data breach without undue delay. The obligations under GDPR Articles 33 and 34 sit
with the controller; confirm the Operator's role and the notification path.

## 6. Ethics and research conduct

**6.1** A User is responsible for the lawfulness of their own research and for any approval
it requires from their institution.

**6.2** Ponder output must not be presented as the output of AOP-Wiki, of the OECD, or of any
other body, and must not be presented as an endorsed or validated assessment.

**6.3** Where Ponder output is used in a publication, a regulatory dossier or any document
relied on by others, the User is responsible for verifying every statement against its cited
source.

## 7. Referencing

**7.1** A User who publishes work that used Ponder cites Ponder, using the citation file
distributed with it. **[COUNSEL]** `CITATION.cff` does not yet exist (task NF-01); this
clause cannot be published until it does.

**7.2** The User also cites the AOP-Wiki snapshot release used, by its release identifier,
and the literature sources the work relies on, by their own identifiers.

## 8. Intellectual property

**8.1 Ponder itself.** Ponder is all rights reserved. No licence to the software is granted
by these terms and no open-source licence applies to it. **[COUNSEL]** Owner decision OD-07.

**8.2 User-authored content.** **[COUNSEL]** A User retains ownership of the content they
author. By using the service the User grants the Operator a non-exclusive, worldwide,
royalty-free licence to store, display and distribute that content inside this installation,
to the extent needed to run the service and to operate the Evidence bank as described in
clause 9. Owner decision OD-25 sets the scope of this grant and the licence under which
contributions are shared, and the clause cannot be published before it is settled.

**8.3 AOP-Wiki-derived content.** Content read from AOP-Wiki stays under CC BY-SA 4.0. It is
attributed to AOP-Wiki, carries a link to the licence and carries a list of the changes made
to it. An export of an AOP sourced from AOP-Wiki is distributed under CC BY-SA 4.0 and is
never marked all rights reserved.

**8.4 Key Event and Key Event Relationship exports.** Exports of Key Events and Key Event
Relationships are distributed under CC BY-SA 4.0.

**8.5 User-authored AOPs.** A User-authored AOP defaults to CC BY-SA 4.0. All rights reserved
may be chosen only at creation, lapses twelve months after creation, and the change to
CC BY-SA 4.0 is irreversible. **[COUNSEL]** Confirm that a time-limited, one-way licence
election is enforceable in the governing jurisdiction.

**8.6 Third-party sources.** Publications, ontologies, models and data read by Ponder keep
their own licences. They are listed in the sources register.

## 9. The Evidence bank

**9.1 Shared by design.** A grounded statement extracted in any project, including a private
one, enters the installation-wide Evidence bank and is visible to every approved User of this
instance, together with its verbatim span and its source identifier.

**9.2 Validation decisions are shared.** Accepting or rejecting a statement is recorded in the
bank with the deciding User's identifier. A statement rejected by one User may be validated by
another. Both decisions are kept and both are shown. An administrator may resolve a split.

**9.3 Survival.** Bank entries survive the deletion of the project they were created in and
the closure of the account that created them. After an account is closed the attribution is
pseudonymised. **[COUNSEL]** Owner decision OD-06 sets the pseudonymisation rule. Confirm
that it meets the erasure obligation under GDPR Article 17, and state the public-interest or
scientific-research ground relied on where an entry is retained.

**9.4 What a User grants.** By running an assessment the User accepts clauses 9.1 to 9.3 and
grants the licence in clause 8.2 for the statements and validation decisions their use
produces.

**9.5 Notice.** The interface states, at the point where a statement enters the bank, that the
entry is shared, and links to this clause.

## 10. Responsibilities of the User

**10.1** Keep account credentials and any provider API key confidential. A key placed in
Ponder is a credential; the User is responsible for revoking it at the provider if it is
exposed.

**10.2** Report a suspected security problem to the Operator and do not disclose it publicly
before it is fixed.

**10.3** Do not attempt to circumvent quotas, authorisation or rate limits, and do not use
automated access beyond what the interface provides.

**10.4** Do not use the service for anything unlawful, and do not upload content the User has
no right to process.

## 11. Representations and warranties

**11.1** The service is provided "as is" and "as available", with no warranty of any kind,
express or implied, including merchantability, fitness for a particular purpose and
non-infringement.

**11.2** No warranty is given that output is accurate, complete, current or fit for any
purpose. AI output can be wrong and requires expert judgement.

**11.3** No warranty is given that literature retrieval is exhaustive, that an assessment
reflects the state of the science, or that an export will be accepted by any recipient.

## 12. Limitation of liability

**[COUNSEL]** The Operator's liability is limited to the extent permitted by the governing
law, and liability for death, personal injury and wilful misconduct or gross negligence is not
excluded. The permitted exclusions, their limits and any cap depend on the entity and on the
governing law (clause 15), and are not drafted here.

## 13. Termination

**13.1** A membership request may be refused with no reason given, and an account may be
suspended or closed for breach of these terms.

**13.2** A User may close their account at any time.

**13.3 What is deleted.** Account data and sessions are deleted. Projects and their
assessments are **[COUNSEL]** deleted or transferred to an administrator; decide which.

**13.4 What is kept.** Evidence bank entries and validation decisions are kept under clause
9.3, pseudonymised. Audit-log rows are kept with the user id of the actor. The name, e-mail
address and ORCID iD copied into those rows are cleared when the account is closed.
Project notes and term annotations that the User wrote are kept in the project, attributed to
the User's user id only. They stay readable by the members of that project, and they are not
part of a release export. A User who wants a note removed before closing the account deletes it
inside the project. **[COUNSEL]** Confirm the
retention period for audit rows and the ground relied on.

**13.5 Export before closure.** A User may export their own content before closing their
account. **[COUNSEL]** Confirm that this satisfies the portability obligation under GDPR
Article 20 for data the User provided.

## 14. Modification of these terms

**14.1** These terms may be modified. A modification is notified to Users at least 30 days
before it takes effect. **[COUNSEL]** Confirm the notice period.

**14.2** Continued use after a new version takes effect requires acceptance of that version.
The version accepted and the time of acceptance are recorded against the account, and the
acceptance is written to the audit log. A User who has not accepted the current version can
reach only the acceptance screen.

## 15. Severability and governing law

**15.1** If a provision is held invalid, the remainder stays in force.

**15.2 [COUNSEL]** Governing law and the competent courts follow the Operator's seat
(OD-24). The MINERVA template is governed by Luxembourg law, which does not carry over to a
different entity in a different country. No governing law is asserted in this draft.

## 16. Contact

**[COUNSEL]** Name the Operator, its postal address, a contact address for these terms, and a
contact for data-protection questions, including a Data Protection Officer where one is
required.

---

## Coverage of the MINERVA clause map

Each row of the clause map in the revised plan (§4, Phase 4, Terms of Service and privacy
notice) is answered here.

| Clause map row | Where it is answered | State |
|---|---|---|
| §2 Services; operator role | 1 (Operator), 2.1 to 2.6, 2.2 independence, 2.3/2.4 intended use and boundaries | Drafted; Operator unnamed **[COUNSEL]** OD-24 |
| §3 Administrative data | 3.1 to 3.5; privacy notice §3 | Drafted; legal basis **[COUNSEL]** |
| §4 Free of charge | 4.1 to 4.3, BYOK and server-key quotas | Drafted; **[COUNSEL]** on 4.1 |
| §5.2 Sub-processors | 5.2, 5.3, `SUBPROCESSORS.md` | Register drafted; approval regime **[COUNSEL]** |
| §5.4 Transfers outside the EU | 5.4 and the register's transfer column | **[COUNSEL]**, not asserted |
| §5.1 Anonymised data only | 5.1 acceptable content | Drafted |
| Shared contributions (new) | 9.1 to 9.5, 8.2 | Drafted; licence scope **[COUNSEL]** OD-25 |
| §8 Intellectual property | 8.1 to 8.6 | Drafted; 8.2 and 8.5 **[COUNSEL]** |
| §7 Referencing | 7.1, 7.2 | Drafted; blocked on `CITATION.cff` (NF-01) |
| §9/§10 Responsibility and warranties | 10.1 to 10.4, 11.1 to 11.3 | Drafted |
| §5.3 Security and breach notice | 5.5, 5.6 | Deliberately not described; blocked on Phase 2 |
| §11 Liability | 12 | **[COUNSEL]**, not drafted |
| §12 Termination and deletion | 13.1 to 13.5 | Drafted; two **[COUNSEL]** points |
| §13 Modification and law | 14.1, 14.2, 15.1, 15.2 | Drafted; governing law **[COUNSEL]** |

**Not applicable from the MINERVA structure:** none. Every clause of the MINERVA structure
has a counterpart above.

## Open items that block publication

1. The Operator is not named (OD-24), so clauses 1, 5.6, 12, 15.2 and 16 cannot be completed.
2. The licence for shared contributions is not settled (OD-25), so clauses 8.2 and 9.4 are
   incomplete.
3. The code licence position is all rights reserved (OD-07); clause 8.1 states it and no
   LICENSE file is committed.
4. `CITATION.cff` does not exist (NF-01), so clause 7.1 names a file that is absent.
5. The security measures of Phase 2 have not shipped, so clause 5.5 is deliberately empty.
6. Acceptance is not recorded by the software yet (task NT-02), so clause 14.2 describes
   behaviour that does not exist. These terms cannot be put in force before NT-02 ships.
7. No counsel review has taken place. No sign-off is recorded in the decision log.
