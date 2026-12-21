Add a report a bug button. 
In the footer and in the main page somewhere, add a link to a card or a page with the team information.
Prompt manager goes to user and admin console. (Done 2026-12-21: console tab for all users, read-only.)
Work on feedback forms.
Work on loud failures with logs for easier debugging.
Platform buttom goes to admin console.
If Ponder displays AOP-Wiki content, the CC BY-SA licence requires visible attribution in the UI footer.
LLM API Keys: For a public URL, this MUST be mandatory — you cannot bill every test user's API calls to your own keys. Add this as a first step in the console.
Counter-evidence candidates. Your disconfirming-search obligation is currently dead code under the shipped configuration
CURIE identity for key events. GILDA grounding gives KEs stable identifiers (HGNC / FamPlex / CHEBI / GO / MeSH).
Method catalog per KE. (link to alternatives)

Combining INDRA and VMH into a drug reporposing machine, could be powerfull (and maybe NeKo). https://www.vmh.life/toolbox

Terms of Use & Liability
A public URL is "communication to the public" — you need:
Clear terms of use for test users
Data privacy statement (GDPR/LGPD if international users)
Disclaimer that this is a testing/prototype phase
Statement of data retention/deletion

Data Controller Duties (GDPR)
If EU users test it, Ponder collects user emails, project data, evaluations
You need a Data Processing Agreement (DPA) if using cloud services
Your institution's Data Protection Officer (DPO) should review



Operational Checklist for Testing
 Network: Verify office network allows outbound tunnels; get IT approval if needed
 Uptime: Disable desktop sleep, schedule updates off-hours
 Database: Set up daily backups to USB or cloud storage
 Monitoring: Enable Ponder's logs; monitor disk space, CPU during testing
 API Keys: Implement per-user API key enforcement before sharing the URL
 Attribution: Verify AOP-Wiki CC BY-SA footer is visible
 Terms: Draft & post a simple test terms of use on a landing page
 DNS/Networking: Document the public URL for test users (or bind a custom domain)




How to deal with non-adjacent KERs?

Review the explorer.
Add how much information was completed using Ponder, based on app usage status and approved reports.

consider adding pumed mcp

https://mcpservers.org/pt-BR/servers/aeghnnsw/pubmed-mcp

Rework how statements are created. Now, they are interpretation or rewriting of a quote. Investigate to use ASD-STE100 to build statements. Or investigate other streuctured ways of doing it, maybe by AOP page topic, so statements feed directly into the topics.
Check AskChem.

consider adding europepmc mcp
consider adding aop mcp
remove github link from footbar
correct the favicon
add a license
cryptograph API keys from everyone

Correct and improve the exports as pdf, and AOP-wiki compliant xml (other data types?).

Run full audit: computer scientist, AOP-wiki, data steward, llm engineer, ux specialist, toxicologist.

Implement generation and review of KE page as well, I'm already assessing the KER, taking from there to the KE is easier
Implement build AOP KER by KER

Develop and implement a pipeline for usage of the App in developing/assessing an AOP.

Stress test the tool against fully assessed AOPs and KERs and KE pages.

Build an example Report to showcase the the tool outputs.




A. Blockers (7 items) — what must be true before the URL is shared: strip api_key from the job payload, owner-check the three job routes, fix the stale policy.py comment, make BYOK mandatory for non-admins, confirm PONDER_AUTH isn't off, create tester accounts yourself, serve the built frontend instead of --reload.
B. Concurrency ceiling (7 items) — single uvicorn worker, the shared DuckDB connection decision, an explicit tester cap, per-user job limit, the destructive SSE drain, the snapshot-refresh collision.
C. Desktop operations (8 items) — IT clearance for the tunnel, service manager, sleep/updates, backups and a restore test, saturation monitoring, written recovery procedure.
D. Public-URL obligations (5 items) — AOP-Wiki CC BY-SA footer, terms, privacy notice and DPO, retention, end-of-phase disposition.
E. Cloud trigger — one line, so you revisit hosting instead of hardening the desktop further.











___________________________________________________________________
correct scoring
correct references
export graph as image
export report as formated pdf
correct AOP wiki ids in the report
check for latest AOP and OECD references for app refinement


override rating should have a spot for entering references (doi or pmid - app builds the APA astyle reference) as optional.
Any user entry should also go into the report.
Remove my name from the reports. Keep it only in the About section.
There are inconsistencies in the information of the search and the numbers of papers in the prisma workflow displayed in the app and in the reports.
Wherever stated "OECD Bradford Hill", write "OECD Bradford Hill helper"
The search queries are better than before, but are taking 
In the prisma workflow, would be nice to have it as in the full prisma protocols and workflow, stating the number of papers excluded from evaluation at each phase and why.
Still, too litle papers and statements goes until the end for evaluation.
Based on the conversation, lets remove the counter evidence condition for rating, but still find and present the counter evidence available.

Lets implement the evidence collection strategy in the app as recomended by the aop wiki developers handbook, but restricting to papers only.

For reference:
"Evidence Collection Strategy
Include a description of the approach for identification and assembly of the evidence base for the KER.  For the literature searches and surveys, include, for example:  

Sources and dates of information consulted including expert knowledge, databases searched and associated search terms/strings,
Study screening criteria and methodology (e.g., inclusion/exclusion criteria, specialized software tools, number of reviewers); any constraints on the search.
Study quality assessment considerations including links to existing resources (e.g., existing tools applied).
Data extraction strategy, specialized software tools and/or data management strategy, and
Links to any repositories/databases of relevant references
Tabular summaries and links to relevant supporting documentation are encouraged, wherever possible.

Alternatives to literature search-based approaches include, but are not limited to, novel experimentation, application of biologically-based models, identification of sources of canonical knowledge, etc."

Cannonical interaction should be spotted in review papers. We can incldue review papers back to the queries.

The queries should be about the relationship itself. Sometimes, the search strategy described in the AOP wiki file considers the broad aop context, such as organ, cell types, which might restrict the broader scope of the KER that can happen anywhere. As KERs are modules and can be reused in other contexts, I want the query to capture the mechanism of the KER, so the LLM step for generating the search query should consider this. Use the information from the file as a first draft, but do not use it as it is. Consider the context first, then write the query.

We should increase the number of papers analised, and the number of statements per domain. 

The about page should be concisier. Lets create a Docs page (open in a new tab) with the app documentation explaining how each decision is taken, how the processes work, and how every classification is done (for example, the evidence level classification is not explained yet)


Next steps
Scale for multiple KERs
Scale to full AOPs and AOP network
Test scale with different KERs from AOP Wiki
Build the database
Compare the app outputs with KERs evaluated in AOP Wiki (OECD endorsed?)
Run a user testing in a workshop/hackathon.
Write a paper.



Next refinements:

Add confirmation steps in between steps
Correct assessment phases icons to update live as they are done
Expert action should come after uncertainties for every topic in the report. References from expert action should also be added to the Reference list.
Roll up rationale (evaluation and text) should be updated to consider user override. 
The evidence rationale should also be described in the report, generated by the LLM model.
The documentation describes:
"5. Evidence confidence (orthogonal to rating)
Each consideration also carries an evidence_confidence value describing the quantity/quality of the underlying evidence — a separate axis from the strength of the causal linkage (Collier 2003).

Level	Criteria
High	Multiple independent OA sources, consistent, low risk of bias
Moderate	Some sources, partial consistency or moderate risk of bias
Low	Single source or notable inconsistency / high risk of bias
Insufficient	Fewer admissible sources than the independence threshold; thin evidence"
This should be described in the report and in the app after uncertainties.

The number of evidence suporting or counter per topic should be stated in the report as well.


Expand to AOP level evaluation.


Run a small validation on a buch of KERs from OECD endorced AOPs.
Runs small examples on underreported KERs

Get funding to evaluate the whole AOP-Wiki. Maybe PARC would be interested?

make database tyder

Ponder
PonderDB

Add option to enter KEs up and down by hand, to get evaluation for a new KER that is not on AOP Wiki

PRISMA agent. inclusion and exclusion criteria. Evaluation of the evidence quality. 
Run papers on reference assessment for halucinated references.

Uncertainty assessment and quantification agent.
VVUQ module for causal KER? Does it make sense?

Manter através da ESTIV

Empirical evidence should contain subtopics:
    Temporal Evidence: 
    Dose-Response Evidence:

New topic to comply with AOP Wiki format
    Uncertainties and Inconsistencies

Add all the elements from AOP wiki KER page in the app and report
First menu, make it able to check and choose what to evaluate and what to skip
Menu to give options after first evaluation
    Relax search query?
    Relax or tighten exclusion criteria
    ...

Create a footer in the app.
Add github link to the footer.

Whenever a full text is not found, add this to the report of the review, and add one more paper (next in the relevance ranked from Europe PMC), so all the times, the model tries to get the number of papers set in the set up phase. 

Correct AOP Wiki API access