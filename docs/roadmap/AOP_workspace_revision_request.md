# AOP workspace revision: the owner's request (verbatim), 2026-12-21

Written for: the agent team that plans, builds, reviews and browser-tests the change. Work happens in
the `ponder-dev` worktree on branch `ker-workspace`.

The numbering below is the owner's. Where the request says "the three workspaces" it means the AOP,
KER and KE workspaces.

---

AOP page:

Work in the dev branch. Take the team of agents to develop and implement these changes.
And let's work on the AOP workspace pages.

When opening an AOP, first page to open should be the AOP overview.

Remove Coaches completely, Remove References from the overview, removed the Point of contact, Remove Contributors.

Development strategy should have a buttom which trigger an LLM call to draft its Context and Strategy subtopics based on the information on its KER assessments. Development strategy should be a free text field for the user to fill in. The llm call only drafts it based on KERs only when all KER are assessed; if one is missing, a sign saying that that action needs assessment of all KER first appears.

The Open in AOP-wiki needs to be renamed to 'Open AOP-Wiki version'. If it is an author-created entry, name it 'User created entry'. This sign only appears next to the edit buttom in the left panel, in all three workspaces (AOP, KER and KE).

The OECD status and OECD project statements need to go as a disclaimer only at the AOP overview panel, saying that this assessments are based on the pathway structure of AOP [Number] which has OECD status X under project Y... Remove from other places it might appear.

In the Pathway and biological levels panel:

1 - only one colour to adjacent, and non adjacent (grey); remove the 'Heavier line: skips two levels or more' completely.

2 - in the KE cards - remove the color line in the left side of the card. Remove the anchored cards by default. Add an edit buttom in the cards, which opens a right side panel for KE annotation edition, these editions should be reflects in the KE entries. If a KE is not from AOP wiki, add a statement as 'User-created KE' in the place there there is a list to AOP wiki. The right panel should only edit annotations, not textual content. Remove the level drop-down menu from the card; this can be edited by dragging the KE to another level or in the new right panel.
KE cards should have a button to open its KE workspace page from them.

3 - improve the pathway visualization system, not its graphical aspect, but the technical implementation to make it more user friendly. Make a transparent grid, in which the user can move the KEs to different places inside a lane. Increate a bit spaces between lanes.

4 - in the lane names, remove the 'level 1 of 12, 1 relationship crosses below' -like statements. This is irrelevant.

5 - Review the Pathway and biological levels text: 'One lane per level of biological organisation, in the order the AOP-Wiki schema defines. Drag a key event to another lane to correct its level, or move the focused card with the arrow keys. Your placement is recorded as yours and travels into the reports and exports. The molecular initiating event and the adverse outcome are anchored to their levels: those two are what the pathway is defined between.' to make it correct with the page changes.

6 - In the Key event relationships below the pathway and biological levels: Correct the placement of the ratings and pill buttons of ratings. Correct the Assess buttom and include Open, when the KER entry exists.

Remove completely the Relationship graph which appears when triggering an assessment via the AOP workspace.

All KER assessments starting from the AOP workspace must start as a New KER assessment following same evaluation steps.

7 - Cancel buttom is not working to cancel an assessment.

8 - In the left panel of the AOP workspace, remove the 'load another AOP', Remove the KER level and Key events from the left panel.

9 - Implement the Pathway diagram export in svg and PNG, scripted, not as llm call. Diagram should contain a disclaimer about Ponder.

10 - Overall assessment: organize exactly as in the AOP wiki page order: Domain of applicability; Essentiality of the Key Events; Evidence assessment (Concordance of dose-response relationship; Temporal concordance among the MIE, KEs and AO.; Strength, consistency, and specificity of association of AO and MIE.; Weight of Evidence (WoE); Biological plausibility, coherence, and consistency of the experimental evidence.; Empirical support. Uncertainties and Inconsistencies - here main points as bulletpoints; Temporal concordance across the AOP; Known Modulating Factors; Quantitative Understanding; Summary of the proposed Key Events in this AOP:; Limitations and uncertainties. This is overall assessment page. I checked it against the published AOP 3 page, which might have author entered topics, so check the schema and other AOP pages to see what stays.

11 - Create the AOP page new section, which mirrors the AOP wiki structure of an AOP page in the order of the topics. Here goes the topics and all its contents, Summary of the AOP with all its subtopics, the Considerations for Potential Applications of the AOP (optional), the References.

In the AOP related assessments, there should have no other query. The assessment rests on the evidence collected for its KER individual assessments. If needed the system can download papers again, if they are not cached.

AOP page should not repeat content from other the other pages, so should not include the development strategy, abstract and graphical representation.

12 - Textual entries on the AOP workspace should be backed up by evidence statements, in the name way as the KERs. So all evidence checked and validated also reflects here. So add an evidence tab in the left panel, and the validation right panel should also work here.

13 - add an export tab to the left panel, just below the evidence panel. In the KER workspace left panel, export should come below evidence as well.

Take the relevant specialists to review and test the new functionalities in a real browser.
