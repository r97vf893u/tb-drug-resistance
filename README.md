# TB Drug-Resistance Decision Support System

[![tests](https://github.com/r97vf893u/tb-drug-resistance/actions/workflows/tests.yml/badge.svg)](https://github.com/r97vf893u/tb-drug-resistance/actions/workflows/tests.yml)
[![CI](https://github.com/r97vf893u/tb-drug-resistance/actions/workflows/ci.yml/badge.svg)](https://github.com/r97vf893u/tb-drug-resistance/actions/workflows/ci.yml)
![python](https://img.shields.io/badge/python-3.10%20to%203.14-blue)
![license](https://img.shields.io/badge/license-MIT-green)

This project is a hybrid decision-support prototype for *Mycobacterium tuberculosis* drug resistance. It combines a knowledge graph grounded in the World Health Organization (WHO) mutation catalog, a symbolic rule engine, case-based reasoning over synthetic patient cases, and a natural-language query layer driven by a large language model.

## Objective

The system was developed as a graduate course project to show how several methods work together as one pipeline. The knowledge graph supplies the evidence, the rule engine produces transparent classifications and treatment recommendations, case-based reasoning adds evidence from similar patients, and the natural-language layer translates questions into graph queries.

Healthcare was a deliberate choice of domain because its data is often conflicting or incomplete. In the data used here, two laboratory sources disagree on about 5 percent of the isolates they share, treatment outcomes are not recorded, and the evidence linking a mutation to resistance is graded by confidence. A system working under these conditions has to show its reasoning. Each classification of multidrug-resistant or above therefore names the rule that produced it, and each mutation from the WHO catalog keeps its confidence grade.

## Overview

The system works with tuberculosis isolates, which are bacterial samples taken from patients, and assigns each one to a tier based on the drugs it resists.

| Tier | Resistance |
| --- | --- |
| Below-MDR | anything short of multidrug-resistant |
| Multidrug-resistant (MDR) | both isoniazid and rifampin |
| Pre-extensively drug-resistant (pre-XDR) | MDR and either a fluoroquinolone or an injectable drug |
| Extensively drug-resistant (XDR) | MDR and both a fluoroquinolone and an injectable drug |

These tiers follow the WHO definitions used before 2021, for reasons given in Limitations.

## Interactive demo

The project includes a Streamlit application that answers questions written in English and shows the reasoning behind each answer. The example below asks, "What treatment should patient P003 receive?" The response appears in four tabs, the answer, the rule trace, the similar cases, and the generated query in Cypher, which is the language of the graph database.

![The app answering a treatment query for patient P003, showing the diagnosis, the XDR classification, and the contraindicated drugs beside the mutation or class rule that excludes each one](assets/query-results.png)

From the screenshot, the question asks about treatment, and the engine works backward from that goal and checks only the rules needed for proof of confirmation. Patient P003 carries strain TB011, which rule RC002 classifies as XDR, and that classification leads TS003 to select the BPaL regimen of bedaquiline, pretomanid, and linezolid. There are five rules that apply here where forward chaining would reach six, since proving XDR never requires the pre-XDR rule.

![The Expert System tab for strain TB011, showing the XDR classification with its rule and source, the five rules applied, the BPaL regimen with its duration, and the bedaquiline and linezolid indications from rules TS004 and TS005](assets/expert-system.png)

The Case-Based Reasoning tab answers the same question from similar synthetic cases. The success rate is the share of retrieved cases that ended in treatment success, which is smoothed to avoid values of exactly zero or one. Here, confidence combines the number and closeness of the similar cases, the agreement among their outcomes, and the support for the top regimen. For patient P003, 80 cases give a success rate of 48.8 percent and a moderate confidence score of 0.57.

![The Case-Based Reasoning tab for patient P003, showing the XDR patient profile, the retrieved neighbors, the smoothed success rate, and the confidence band](assets/cbr.png)

### Running the demo

Complete the installation in [DEPLOYME.md](DEPLOYME.md), then run these commands.

```bash
docker run -d -p 7687:7687 -p 7444:7444 --name memgraph memgraph/memgraph-mage:3.9.0
python src/tb_ontology.py
streamlit run src/app.py
```

Enter an Anthropic API key in the sidebar and click Initialize CBR to load the 1,000 synthetic cases. The large datasets are optional, because the demo can run on the seed strains and patients included in the code.

## Architecture

The design separates an evidence-based platform from a patient layer that can be replaced.

- **Knowledge graph.** A Memgraph database holds 1,295 mutation nodes. Of the 48,152 variant and drug pairs in the WHO catalog, the graph loads the 1,383 graded 1 or 2, the grades that indicate an association with resistance. The variants linked to several drugs share one node, which reduces those pairs to 1,291 nodes. The other four are seed mutations outside the loaded grades. The `neo4j` package is the driver that connects to Memgraph, not a second database.


- **Rule engine.** A symbolic engine classifies strains, applies cross-resistance within a drug class, and selects BPaL or BPaLM, which adds moxifloxacin. It supports forward and backward chaining. On treatment questions, the test suite confirms that both modes reach the same recommendations for every combination of resistance flags, although the list of rules applied can differ.


- **Case-based reasoning.** The engine compares a patient with 1,000 synthetic cases using seven manually set similarity weights. From the 80 nearest cases, it returns suggested regimens, a success rate, and a confidence level.


- **Natural-language interface.** An Anthropic model converts questions into Cypher. A keyword filter blocks write attempts before they reach the database, and each query then runs in a read transaction.

The figure below follows strain TB011 from its mutations to the genes and drugs they affect. The rule engine reads the drugs linked to each mutation and determines the classification through its own rules, without using the stored profile.

![Strain TB011 traced through the knowledge graph, from its four mutations to the genes and drugs they affect and on to its XDR resistance profile](assets/knowledge_graph.png)

## Results

The scores below come from `evaluation/validation_results.json`, written by the commands in [DEPLOYME.md](DEPLOYME.md) section 6. The full per-tier and per-drug results are in [EVALUATION.md](EVALUATION.md).

| Scoring arm | Measure | Score | Baseline | Reference |
| --- | --- | ---: | ---: | ---: |
| Tier classification | accuracy against phenotype | 83.4% | 73.3% majority | 83.5% WHO catalog |
| Tier classification | balanced accuracy | 67.4% | 25.0% chance | 67.9% WHO catalog |
| Regimen retrieval | exact match | 78.6% | 79.3% majority | 79.8% ceiling |
| Outcome probability | area under the curve | 0.644 | 0.500 chance | 0.668 ceiling |
| Query translation | execution match | 90.9% | | |

A ceiling is the highest score achievable from the features the method can read. The rule engine performs within a point of the catalog it encodes. The regimen retrieval falls 0.7 points below its majority baseline, and its ceiling is only half a point above that baseline, which means the synthetic cases leave little room for any method to improve. The outcome probability captures 85.3 percent of the discrimination available above chance.

![Grouped bar chart of per-tier sensitivity against measured phenotype, rule engine versus WHO catalog, across below-MDR, MDR, pre-XDR, and XDR. The two systems are within a point of each other on every tier, and sensitivity declines from 92% on below-MDR to 55% on XDR as the tiers grow rarer.](assets/cryptic_tier_sensitivity.png)

## Data

The platform is built on the [WHO mutation catalog, second edition](https://www.who.int/publications/i/item/9789240082410). A [third edition](https://www.who.int/publications/i/item/9789240124653) has since been published, but the second is used here because it is the edition that grades the variants in the validation data.

The validation uses [CRyPTIC release 3.4.0](https://doi.org/10.5281/zenodo.15680920), which pairs graded whole-genome variants with laboratory phenotypes. All 65,588 isolates with a usable drug-susceptibility result are scored. Of these, 53,735 also carry genomic data. The other 11,853 do not use any rule and are classified below-MDR for lack of input.

The release includes two sources of phenotype. The drug susceptibility testing (DST) supplies the reference labels, and the UKMYC plate is a laboratory assay that tests a fixed panel of drugs. They agree on 94.8 percent of the 21,568 isolates measured by both. In all 1,117 disagreements, the UKMYC profile is the less resistant of the two. Much of that gap reflects coverage instead of contradiction. Of the 2,808 resistance calls UKMYC did not match, 1,442 name a drug its panel never tested, and the other 1,366 name a drug it tested and read as susceptible.

Mutations of uncertain significance and those that failed quality control are treated as not conferring resistance, in both the engine and the catalog comparison.

The synthetic patient cases are generated in code and reproduce exactly under a fixed seed.

## Evaluation

```bash
python evaluation/validation.py       # tier, expert-system, and case-based scoring arms
python evaluation/metrics.py          # per-drug scoring arm
python -m pytest tests/ -q            # 133 tests, without the database, API, or datasets
```

The rule engine and the WHO catalog are scored on the same isolates, and every comparison between them uses a paired test. The tier arm reads the catalog profile from `PREDICTIONS.parquet`, while the per-drug arm reads it from `EFFECTS.parquet`. The figures are comparable within one arm and not across the two result files.

The CRyPTIC and per-drug arms are deterministic, and the case-based arm uses a fixed seed of 42. The expert-system arm calls a live model, which makes it the one score expected to change between runs.

The notebook at [eda/eda.ipynb](eda/eda.ipynb) documents the data work behind the design, including the agreement between the two phenotype sources, the baselines for the case-based layer, and the coverage gap between the PREDICTIONS and EFFECTS tables.

## Limitations

- **Synthetic patients.** The case base is synthetic, because an open dataset linking genotype, regimen, and outcome was not available at the scale this layer needs. The measured ceilings come from the same generator that produced the cases, which means they describe the simulation and not real patients. The accuracy on resistant profiles is weak, at 42.2 percent for MDR and 40.0 percent for XDR.


- **Regimen scoring.** Retrieval is scored by exact match to the labeled regimen, not by treatment outcome. The case generator selects a regimen from the profile and the year, but the year is not a similarity feature. CRyPTIC carries no treatment outcomes, which leaves this layer unvalidated on real data.


- **Untested drugs.** An untested drug reads as susceptible, and only 59.0 percent of the cohort carries both a fluoroquinolone and an injectable result. A correct call above MDR can therefore count as a false positive. Restricting the score to isolates tested for both raises pre-XDR precision from 0.483 to 0.616 and XDR precision from 0.482 to 0.629.


- **Missing genotypes.** Of the 17,523 isolates measured at MDR or above, 3,562 carry no graded mutation, which limits pooled sensitivity to 79.7 percent. On the 53,735 sequenced isolates, that limit rises to 97.3 percent and balanced accuracy rises from 67.4 to 78.8 percent.


- **Pre-2021 definitions.** The current WHO definitions of pre-XDR and XDR do not use injectable resistance, and the current MDR tier also admits rifampin resistance by itself. They were not adopted because XDR now depends on bedaquiline or linezolid resistance, where genotypic sensitivity is only 40.0 and 23.3 percent. Levofloxacin and moxifloxacin reach 65.5 and 70.2 percent.


- **Scope of the rules.** A regimen is a guideline recommendation and not a prescription. When an isolate resists a component drug, the regimen is kept and the drug is listed as contraindicated, since choosing a replacement is a clinical judgment. The cross-resistance between isoniazid and ethionamide through the `inhA` gene is not modeled.


- **Injectable cross-resistance.** The engine applies resistance to one injectable drug across the whole class, which lowers precision on amikacin to 0.518, where the catalog reaches 0.834. The tiers are unaffected.


- **Query translation.** Eleven questions give a 95 percent interval of 62.3 to 98.4 percent around the reported 90.9 percent.

## Future work

- **Real outcomes.** Validating the case-based layer on the TB Portals dataset, which carries treatment outcomes, would replace the synthetic cohort where real evidence is most needed.


- **Outcome-based scoring.** Scoring regimens against outcome instead of the labeled regimen would measure what the layer is designed to support.


- **Deferral.** Passing a patient with few similar cases to the rule engine, and reporting coverage beside accuracy, would make the scarcity of rare classes explicit.


- **Gene-level cross-resistance.** Tying the injectable rule to the gene, with `rrs` affecting the whole class and `eis` favoring kanamycin, could recover precision without changing any tier.


- **Broader genotype features.** A model trained on the genome-wide variant table and minimum inhibitory concentrations would test how much of the remaining mismatch can be explained beyond the catalog.

## References

### Case-Based Reasoning

1. Kolodner, J. L. (1992). An Introduction to Case-Based Reasoning. *Artificial Intelligence Review*, 6(1), 3-34.
2. Main, J., Dillon, T. S., & Shiu, S. C. K. (2001). A Tutorial on Case-Based Reasoning. *Soft Computing in Case Based Reasoning*, 1-28.
3. Goel, A. K., & Diaz-Agudo, B. (2017). What's Hot in Case-Based Reasoning. *Proceedings of AAAI-17*.
4. Das, R., Godbole, A., Dhuliawala, S., Zaheer, M., & McCallum, A. (2020). A Simple Approach to Case-Based Reasoning in Knowledge Bases. *Automated Knowledge Base Construction (AKBC)*.

### WHO Guidelines

5. *Catalogue of mutations in Mycobacterium tuberculosis complex and their association with drug resistance, second edition*. Geneva: World Health Organization; 2023. Licence: CC BY-NC-SA 3.0 IGO. (the catalog the graph and both comparison arms grade against)
6. *WHO consolidated guidelines on tuberculosis. Module 4, drug-resistant tuberculosis treatment, 2022 update*. Geneva: World Health Organization; 2022. Licence: CC BY-NC-SA 3.0 IGO. (the source the treatment rules cite)
7. *WHO consolidated guidelines on tuberculosis. Module 4, treatment and care*. Geneva: World Health Organization; 2025. Licence: CC BY-NC-SA 3.0 IGO.
8. Walker, T. M., et al. (2022). The 2021 WHO catalogue of Mycobacterium tuberculosis complex mutations. *The Lancet Microbe*, 3(4), e265-e273.

### Calibration

9. Guo, C., Pleiss, G., Sun, Y., & Weinberger, K. Q. (2017). On Calibration of Modern Neural Networks. *Proceedings of the 34th International Conference on Machine Learning (ICML)*, PMLR 70, 1321-1330.

### Treatment Evidence

10. Nyang'wa, B.-T., et al. (2022). A 24-Week, All-Oral Regimen for Rifampin-Resistant Tuberculosis. *New England Journal of Medicine*, 387(25), 2331-2343. (TB-PRACTECAL; BPaLM)
11. Conradie, F., et al. (2020). Treatment of Highly Drug-Resistant Pulmonary Tuberculosis. *New England Journal of Medicine*, 382(10), 893-902. (Nix-TB; BPaL)

### Datasets

12. The CRyPTIC Consortium. (2025). *CRyPTIC data release 3.4.0* [Data set]. Zenodo. doi:10.5281/zenodo.15680920. License: CC BY 4.0. (the release the reported figures are computed on)
13. The CRyPTIC Consortium. (2022). A data compendium associating the genomes of 12,289 *Mycobacterium tuberculosis* isolates with quantitative resistance phenotypes to 13 antibiotics. *PLOS Biology*, 20(8), e3001721.
14. Rosenthal, A., et al. (2017). The TB Portals, an Open-Access, Web-Based Platform for Global Drug-Resistant-Tuberculosis Data Sharing and Analysis. *Journal of Clinical Microbiology*, 55(11). doi:10.1128/JCM.01013-17.

## License

The code is released under the MIT License. The source datasets are not included here and carry their own terms, with CRyPTIC release 3.4.0 under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) and the WHO catalog, second edition, under [CC BY-NC-SA 3.0 IGO](https://creativecommons.org/licenses/by-nc-sa/3.0/igo/). Both require attribution, which References supplies, and [DEPLOYME.md](DEPLOYME.md) section 4 describes how to obtain each one.

The committed result files carry one extract of the CRyPTIC release, the 98 isolates where the catalog is right and the engine is not, each with its identifier, measured tier and graded mutations. CC BY 4.0 permits that extract under attribution. Summary counts from the WHO catalog appear in this document, in the deployment guide and in the exploratory notebook, covering how many variant and drug pairs the catalog holds and how its gradings fall across the grading groups. That material stays under CC BY-NC-SA 3.0 IGO, which asks for attribution, restricts commercial use, and requires an adaptation to carry the same terms. Reference 5 supplies the citation WHO prescribes. The workbook is not redistributed, and no variant entry or per-variant grading from it appears here.

This work was not created by the World Health Organization (WHO). WHO is not responsible for its content or accuracy, and the original catalogue is the binding and authentic edition.
