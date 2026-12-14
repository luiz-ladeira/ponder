# Ponder: privacy notice

**Version:** 0.1-draft · **Date:** 2026-12-10 · **Status: DRAFT. NOT IN FORCE.**

> **Not reviewed by a lawyer. Must not be published in this state.** Clauses marked
> **[COUNSEL]** hold a decision that the Operator and its legal advisers must make. This
> notice forms part of the [Terms of Service](TERMS_OF_SERVICE.md) and uses its definitions.

---

## 1. Who is responsible

**[COUNSEL]** The data controller is the Operator (owner decision OD-24), which is not yet
named. Its postal address, a contact address for privacy questions, and the contact details
of a Data Protection Officer where one is required, go here.

## 2. Scope

This notice covers personal data processed by this Ponder instance. It does not cover the
literature Ponder reads, which is published scientific work, and it does not cover a User's
own contract with an LLM provider when the User supplies their own key.

## 3. What is processed, why, and on what basis

| Data | Source | Purpose | Legal basis **[COUNSEL]** | Retention |
|---|---|---|---|---|
| Name, email address, affiliation | The User, at sign-up | Create and administer the account | Art. 6(1)(b) contract | Until the account is closed |
| ORCID iD and the ORCID sign-in token | ORCID, with the User's authorisation | Authenticate the User, attribute contributions | Art. 6(1)(b) contract | iD until closure; token until it expires or is revoked |
| Password hash, where a password is set | The User | Authenticate the User | Art. 6(1)(b) contract | Until the account is closed |
| Account state and its history (`pending`, `approved`, `suspended`, `closed`) | The instance | Administer membership and approval | Art. 6(1)(b) contract | Until the account is closed |
| Accepted terms version and the time of acceptance | The User's acceptance | Evidence of acceptance | Art. 6(1)(c) legal obligation, or Art. 6(1)(f) | **[COUNSEL]** Beyond closure; set the period |
| Session records and sign-in times | The instance | Keep the session, detect abuse | Art. 6(1)(f) legitimate interests | **[COUNSEL]** Set the period |
| Audit log of actions on shared records, with the acting User's identifier | The instance | Traceability of changes to shared scientific records | Art. 6(1)(f) legitimate interests | Kept after account closure, pseudonymised **[COUNSEL]** |
| Validation decisions in the Evidence bank, with the deciding User's identifier | The User | Show who judged a statement, and resolve disagreements | Art. 6(1)(f) legitimate interests | Kept after account closure, pseudonymised |
| LLM provider API key supplied by the User | The User | Run that User's assessments | Art. 6(1)(b) contract | Until the User removes it or the account is closed |
| Prompts, notes and authored text | The User | Produce the assessment the User asked for | Art. 6(1)(b) contract | Until deleted by the User, subject to clause 6 |

**Storage of provider keys.** **[COUNSEL]** At the date of this draft, provider API keys are
stored without encryption at rest. Encryption of stored keys is open work (Phase 2 of the
revised plan). This notice must state the position that is true on the day it is published,
and the instance must not be opened to any User other than the owner before that work ships.

## 4. What Ponder does not want

Do not enter personal data, health data about any identifiable person, or confidential
third-party data into prompts, notes, authored entities or any other field. Ponder is for
published literature and mechanistic knowledge. Text entered into those fields is sent to
third parties as described in clause 5.

## 5. Who receives data

Running an assessment sends text outside this instance. The recipients, what each receives,
the purpose and the region are listed in the sub-processor and data-flow register,
[`SUBPROCESSORS.md`](SUBPROCESSORS.md), which forms part of this notice.

In summary: search terms and passages of retrieved publications, together with the User's
own notes and instructions where these enter a prompt, are sent to the configured LLM
provider. Search queries and article identifiers are sent to the literature services. Account
identity is exchanged with ORCID when a User signs in with ORCID.

Where a User supplies their own provider key, the User's own contract with that provider
also governs what the provider does with the text.

## 6. The Evidence bank

A statement extracted from a publication, with its verbatim span and the identifier of the
User who validated or rejected it, becomes visible to every approved User of this instance,
including where it was produced inside a private project. These entries are kept after the
project is deleted and after the account is closed, with the attribution pseudonymised.

**[COUNSEL]** This retention is the point of greatest tension with the right to erasure
(GDPR Article 17). State the ground relied on, which is expected to be Article 17(3)(d),
scientific research, and confirm that the pseudonymisation rule (OD-06) is sufficient.

## 7. Transfers outside the EU and the EEA

**[COUNSEL]** Recipients named in the register may process data outside the EU and the EEA.
The transfer mechanism for each recipient, which may be an adequacy decision, Standard
Contractual Clauses, or an EU-region endpoint, must be confirmed against that recipient's
current terms and recorded in the register. No transfer position is asserted in this draft.

## 8. Automated decision-making

Ponder uses a large language model to draft assessments of scientific literature. It makes no
automated decision about a person and performs no profiling of Users. Approval of an account
is decided by a human administrator.

## 9. Rights of the data subject

Subject to the conditions in the GDPR, a User may request access to their personal data,
rectification, erasure, restriction of processing, portability, and may object to processing
based on legitimate interests. A User may also lodge a complaint with a supervisory
authority.

**[COUNSEL]** Name the competent supervisory authority, which follows the Operator's seat,
give the address for requests, and state the response time. Set out the limits that clause 6
and the audit log place on erasure.

## 10. Security

**[COUNSEL]** Describe only the measures in force on the day of publication. At the date of
this draft the open items include encryption of stored provider keys, session-token hashing,
rate limiting and security headers.

## 11. Changes to this notice

A change is notified in the same way as a change to the terms, with the same notice period,
and a new version requires acceptance.
