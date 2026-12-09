some KERs that exists are not being found. Is the app only checking in the snapshot? Is it checking correctly? Is it checking in aop wiki via API?

The Confirm KER is showing some HTML code. 

The Evidence filters

Remove the Restrict to experimental papers only (in vitro, in vivo, in silico, ex vivo) option.
Remove the note "(Handbook §3G-i)".

When I select only experimental papers, I still get papers classified as systematic reviews.
Filters used are not described in the Review tab completely.

tier classification should not be used. Just describe the nature of the paper. I guess I already asked you for this.

#########################################################################




Run an audit to search and find coding inconsistencies. Missmathching things. Placeholders. Features that are implemented correctly and the ones that are not, features that could fail.

Major:

Manual KE entry. KerEntry.tsx:81 accepts only a numeric AOP-Wiki KER ID. Add an "advanced mode" to manually enter upstream/downstream KE names/IDs for KERs not in AOP-Wiki. This needs to be carefully implemented to correctly work with the app structure and LLMs agents. The query building LLM need to work with the user information provided.

Empirical Evidence subtopics — explicit split. Dose-response and temporal concordance are currently table columns within one topic, not separate first-class subtopics. The Handbook treats them as distinct evidence streams. Consider splitting into empirical_support_temporal and empirical_support_dose_response topics, or at minimum ensuring the table columns are prominently labelled in both report renderers.

Uncertainties and Inconsistencies as its own AOP-Wiki-format topic (Handbook §3G-iii). Not yet registered — there is no topic with key uncertainties_inconsistencies in topics.py. Currently uncertainties is only a per-topic field. The standalone topic must synthesise across the KER: read per-topic uncertainties + counter-evidence statements → produce the pathway-level account (methodological insensitivity, knowledge gaps with regulatory bearing). Do not fold or remove the per-topic field.

Evidence rationale in the report. LLM-generated explanation of why the rating was assigned — per topic, in the report.

Minor:

Supporting/counter counts in report. supporting_statement_ids and counter_statement_ids are stored on every ConsiderationResult and TopicResult, but neither the Markdown nor HTML report renders the counts. Add a sentence ("Grounded from N supporting and M counter statements") to each topic block.

KER confirmation page, remove KER description, keep only the relationship. KE -> KE.

Live phase icons exist in App.tsx:157–164 (○/spinner/✓) but are driven by regex matching on SSE log strings — not real backend completion events. Fix: emit structured step-complete events from the backend and consume them in the frontend.


#################################################################################

AOPs Referencing Relationship:

It is still not finding the AOPs. There is possibly a problem in the way you are tring to look at the information. Remember that in the AOP WIki JSON file there is an internal ID for all objects. They do not use the KER, KE or AOP id directly. There is an ID mapping section at the end of the JSON.

Do not add uncertainties to AOPs Referencing Relationship. It doesn't make sense.

Review page. Full papers evaluated now render more statements, which is good. But only a few papers are being evaluated. Is there any constrain that is impeding all the 60 retrieved papers of being evaluated?

Currently the documentations states "Grounding rate. Not all indexed papers yield grounded statements. Papers whose paragraphs score below retrieved passages in hybrid ranking are never retrieved by the grounding loop. This is expected but means some relevant evidence may not be captured.", but how can we still get these relevant passages and submit for human evaluation, whithout loosing transparency?

Currently the out of scope documentation states "Essentiality (KE manipulation evidence) — AOP-level, not KER-level". However, in the previous versions we were evaluating essentiality and assigning a rank as in biological plausibility for example. This makes sense at the KER level, although the handbook for AOP development guide for essentiality evaluation at the AOP level. I still want to keep the essentiality evaluation at the KER level and report as well, so this can help AOP developers to evaluate the global AOP. A search string should be done exclusively for essentiality, given that the type of experiments expected are different. Here are the guidance, which can be adapted for the KER-level essentiality rating and data collection:

"Assess the Essentiality of All KEs
An important aspect of assessing an AOP is evaluating the essentiality of its KEs. This normally entails assessment of the impact of manipulating a given KE (e.g., experimentally blocking or exacerbating the event) on the downstream sequence of KEs defined for the AOP. Consequently, evidence supporting essentiality is collated on the AOP page, rather than on the independent KE pages that are as stand-alone modular units that do not reference other KEs in the sequence. That said, such evidence can also be captured through the description of adjacent and non-adjacent KERs.

The nature of experimental evidence that is relevant to assessing essentiality relates to the impact on downstream KEs and the AO if upstream KEs are prevented or modified. This includes:

Direct evidence: directly measured experimental support that blocking or preventing a KE prevents or impacts downstream KEs in the pathway in the expected fashion. Depending on the nature of the KE, could also be evidence that overexpression of the object of the KE prevents or impacts the downstream KEs in a manner consistent with its causal, and essential, role in the pathway.
Indirect evidence: evidence that modulation or attenuation in the magnitude of impact on a specific KE (increased effect or decreased effect) is associated with corresponding changes (increases or decreases) in the magnitude or frequency of one or more downstream KEs.
When evaluating the overall support for essentiality of the KEs, authors may want to summarize their evaluation of relative levels of support in a tabular format (e.g., Table 5). The objective is to summarise briefly investigations in which the essentiality of KEs has been experimentally explored either directly or indirectly. In some cases, the impact of blocking or modifying an early KE on all downstream KEs in the pathway has been determined; in other cases, the impact only on a single adjacent or non-adjacent downstream KE has been measured.  

When assembling support for essentiality of the KEs, it is not necessary to repeat lengthy text on the design or results of relevant investigations that may appear in other parts of the AOP description (e.g., as biological plausibility or empirical support for a KER). Rather, the entries should briefly address the extent of the supporting and contradictory data through a short description of the nature of the direct or indirect evidence addressing essentiality, along with relevant references. The objective is to provide an overview of the extent and nature of supporting and inconsistent data on essentiality of the KEs in a format that will facilitate a “call” on the overall degree of support for essentiality across the AOP. Some examples of brief narratives addressing support for essentiality are included here.  The specific nature of these narratives necessarily vary, depending on the nature of key events in the AOP.  See https://aopwiki.org/info_pages/2/info_linked_pages/6 for additional examples:

For direct evidence:

Knock-out of KE1 or early KEs leads to blockage of all downstream KEs
Overexpression or underexpression of KE1 leads to effect on all downstream KEs
One or more downstream KEs is blocked or reversed by inhibiting (or allowing recovery of) upstream KEs
Overexpression or underexpression in repair enzyme for early KEs leads to decreased or increased incidence of downstream KEs
Antagonism or agonism of upstream KE leads to expected pattern of effects on downstream KEs
For indirect evidence:

Impact of a known modulating factor for early KEs leads to expected pattern of effects on later KEs
Table 5. Example of a Table Format for summarizing the relative evidence supporting the Essentiality of KEs in the pathway.

Event	Direct Evidence	Indirect Evidence	No experimental evidence	Contradicatory experimental evidence
MIE	****	**	 	 
KE1	*	****	 	 
KE2	 	 	****	 
KE3.....KEn	**	 	 	*
Uncertainties or Inconsistencies
In addition to outlining the evidence supporting essentiality, it is also important to identify inconsistencies or uncertainties. This could include, for example, evidence in specific studies that did not support that blockage or attenuation of an early KE impacted later KEs in the AOP. Discordance with the results of other studies should be considered based on evaluation of the adequacy of study design, taking into account, for example, the sensitivity of the detection of impact. It could also include, for example, gaps in knowledge concerning the essentiality of the MIE or particular KEs where there are data on essentiality only for one or a few. To the extent possible, inconsistencies and uncertainties should focus on data gaps important for potential envisaged regulatory applications as a basis for indicating priorities for further research.

Based on the assembled evidence on essentiality for the KEs, confidence in the supporting data on essentiality is considered for the entire AOP, including KERs and KEs. This is commonly based on the extent of direct and/or indirect evidence for one, several or all of the KEs.

Confidence in the supporting data for essentiality of KEs within the AOP is considered:

High if there is direct evidence from specifically designed experimental studies illustrating prevention or corresponding impact on downstream KEs and/or the AO if upstream KEs are blocked or modified [e.g., via stop exposure/reversibility studies, antagonism, knock out models, etc.];
Moderate if there is indirect evidence that modification of one or more upstream KEs is associated with a corresponding (increase or decrease) in the magnitude or frequency of downstream KEs [e.g., augmentation of proliferative response (KEupstream) leading to increase in tumour formation (KEdownstream or AO)];
Low if there is no or contradictory experimental evidence that blocking or modulating/attenuating any of the KEs influences the KEs downstream or AO (Annex 1)."

