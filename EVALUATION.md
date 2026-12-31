# Evaluation detail

This document records the full scoring for every arm of the evaluation. The [README](README.md)
carries the headline figures and the design rationale. Every number is drawn from
`evaluation/validation_results.json` and `evaluation/per_drug_results.json`, both written by the
commands in [DEPLOYME.md](DEPLOYME.md) section 6.

## Contents

- [Validation of the rule engine](#validation-of-the-rule-engine)
- [What bounds precision](#what-bounds-precision)
- [What bounds sensitivity](#what-bounds-sensitivity)
- [Per-drug resistance calls](#per-drug-resistance-calls)
- [Query translation](#query-translation)
- [Case-based reasoning, the experimental component](#case-based-reasoning-the-experimental-component)
- [Calibration](#calibration)

## Validation of the rule engine

The rule engine was validated on all 65,588 CRyPTIC isolates carrying a measured drug-susceptibility phenotype. Both comparison arms read the EFFECTS and PREDICTIONS tables directly. The knowledge graph holds the same catalog in a second representation, which does not appear in any figure here, because its role is to serve the seed strains and the natural-language interface.

The engine reproduces the WHO genotypic catalog on 99.8 percent of isolates. That number is closer to definitional than to independent evidence; both arms grade identical variants against one catalog and apply one set of tier definitions. The remaining 0.2 percent appears where one method reads EFFECTS and the other PREDICTIONS. Both tables carry precomputed catalog verdicts and differ mainly in detail, since EFFECTS supplies a per-variant grade that the engine aggregates into a drug-level call while PREDICTIONS already includes that aggregation. The engine contributes the aggregation and nothing further, neither the grading nor the tier definitions. The whole-class cross-resistance writes only into the exclusion list and not into the classifier's facts, which confines it to the per-drug analysis.

Moreover, the rule engine is measured against phenotype, and attains 83.4 percent overall accuracy and the catalog achieves 83.5 percent. Accuracy by itself misleads on an imbalanced set, because below-MDR holds 73.3 percent of isolates and a model that always predicted it would score that much without reasoning. The balanced accuracy, the mean of the per-tier sensitivities, is 67.4 percent for the engine and 67.9 percent for the catalog, with macro-F1 of 0.662 and 0.665. However, sensitivity falls from 91.6 percent on below-MDR to 61.9 percent on MDR, 61.5 percent on pre-XDR, and 54.7 percent on XDR, while specificity stays above 94 percent on every resistance tier.

![Grouped bar chart of per-tier sensitivity against measured phenotype, rule engine versus WHO catalog, across below-MDR, MDR, pre-XDR, and XDR. The two systems are within a point of each other on every tier, and sensitivity declines from 92% on below-MDR to 55% on XDR as the tiers grow rarer.](assets/cryptic_tier_sensitivity.png)

The per-tier sensitivity for the engine sits within a point of the catalog it encodes. Most of the remaining headroom lies in the catalog and the data, not in the implementation.

The two arms assign different labels to 124 isolates, and 123 of those carry resistant truth. On 105 of the 123 the arms also differ in which one is correct, and that smaller count is what the paired test reads. The other 18 are isolates both arms mislabel under different names.

| Of 17,523 resistant isolates | Isolates | Share | What it is |
| --- | ---: | ---: | --- |
| Both correct | 10,646 | 60.8% | engine and catalog both right |
| Both wrong | 6,772 | 38.6% | both assign a tier and both are wrong |
| Engine only wrong | 98 | 0.6% | 80 missing genotypes and 18 one-tier over-calls |
| Catalog only wrong | 7 | 0.04% | resistance the catalog misses and the engine catches |

The 6,772 cover two failures. The first is resistance that the genotype does not show, which any method cannot detect. The engine places 4,314 isolates with resistant truth below MDR, and 3,562 of those carry no graded mutation at all. That count spans the whole cohort and not this one row, because 80 of the 4,314 are isolates the catalog places correctly, which puts them in the engine-only row above. The second failure covers isolates both arms call resistant and both assign to the wrong tier. This is a limit of the tiering and not of the catalog.

A paired McNemar test over the resistant-truth isolates gives $\chi^2 = 77.1$ and $p \approx 1.6 \times 10^{-18}$, with 98 falling on the engine side. That figure overstates the difference. The engine reads EFFECTS while the catalog arm reads PREDICTIONS, and 80 of the 98 are isolates the catalog places correctly with no graded mutation passed to the engine at all. Among the isolates the engine actually received, the comparison narrows to 18 against 7, with $\chi^2 = 4.0$ and $p = 0.046$, a difference that is real and far smaller than the pooled figure suggests. The test conditions on resistant truth and on the arms differing in correctness, which leaves it reading 105 of the 124 total disagreements. The gap of 91 between 98 and 7 matches the gap separating the two overall accuracy figures, because the disagreements it sets aside fall where both arms score wrong.

Every one of the 18 is an isolate the engine placed one tier too high, with 13 raising MDR to pre-XDR and 5 raising pre-XDR to XDR. All 18 carry a kanamycin call graded in EFFECTS and 17 carry amikacin as well. These are the table gap surfacing as a one-tier bump and not as a total miss. The tier definition is not the cause, because the label and the classification rules read one set of drug classes from `config.py`.

## What bounds precision

The tier label reads an untested drug as susceptible. Pre-XDR and XDR are separated from MDR by fluoroquinolone and injectable results, and 38,674 isolates carry a result for both, which is 59.0 percent of the cohort. An isolate never tested on either class is capped at MDR by its label however resistant its genotype is, which scores a correct genotypic call above MDR as a false positive on an isolate that was never measured.

Scoring the same tiers on the isolates that were measured separates the two readings.

| Tier | Precision, full cohort | Precision, tested | Resistant, full | Resistant, tested |
| --- | ---: | ---: | ---: | ---: |
| MDR | 0.758 | 0.852 | 10,335 | 8,491 |
| pre-XDR | 0.483 | 0.616 | 4,725 | 4,605 |
| XDR | 0.482 | 0.629 | 2,463 | 2,463 |

Macro-F1 rises from 0.662 to 0.708 for the engine and from 0.665 to 0.712 for the catalog, and balanced accuracy from 67.4 to 68.9 percent and from 67.9 to 69.4 percent. Overall accuracy falls from 83.4 to 80.8 percent, because the restriction removes mostly below-MDR isolates and leaves a harder mix behind.

The gain comes from removing false positives and not true positives. An isolate cannot be labeled XDR without results for both classes, which prevents the restriction from removing an XDR isolate. Its count stays at 2,463 and its sensitivity at 54.7 percent by design, with only the 14.7 point rise in precision carrying new information. Pre-XDR supplies the evidence, retaining 4,605 of 4,725 isolates, losing 53 correct calls, and gaining 13.3 points of precision. Removing the 26,914 untested isolates therefore cuts false positives in the top tiers at little cost in correct calls. The restricted reading is written under `second_line_covered`.

The per-drug scoring arm carries no equivalent, because it already scores each drug only on the isolates tested for it.

## What bounds sensitivity

Sensitivity should be read against what the input permits and not against a perfect 100 percent. The engine recognizes only mutations the catalog grades as resistance-conferring, which means an isolate carrying none arrives with an empty genotype and falls below the MDR threshold whatever its phenotype. Of the 17,523 isolates measured at MDR or above, 3,562 carry no graded mutation, which puts the ceiling at 79.7 percent.

The limit differs by tier, at 81.7 percent for MDR, 81.1 percent for pre-XDR, and 68.4 percent for XDR. Against those limits the engine finds 75.8 percent of what is available at MDR, 75.8 percent at pre-XDR, and 80.0 percent at XDR. The raw figures fall as the tiers grow more resistant while the accessible share holds steady. That four-point spread rests on 2,463 isolates and carries no interval, which makes it a direction and not a result.

Most of the gap reflects provenance instead of resistance. Of the 3,562 unreachable isolates, 3,182 were never sequenced at all and only 380 were sequenced and carry nothing the catalog grades. On the 53,735 sequenced isolates the ceiling rises to 97.3 percent, overall accuracy to 85.6 percent, and balanced accuracy to 78.8 percent. The exploratory analysis traces the tier spread to one pooled collection that sequenced its XDR isolates far less completely than its MDR ones. Both readings are written under `sensitivity_ceiling` and `genotype_covered`.

## Per-drug resistance calls

Drugs are evaluated one at a time against the measured phenotype, with the WHO catalog as reference. The calculations use the isolates carrying a result for that drug, from 19,948 for capreomycin to 59,869 for rifampin, which gives each row its own denominator in place of the 65,588 in the header. The macro-F1 is 0.588 for the engine and 0.611 for the catalog across the 15 drugs. Both arms score identical isolates per drug, and the comparison then uses a paired McNemar test instead of separate intervals.

Twelve of the 15 drugs show no discordant isolates, including both fluoroquinolones, because the catalog already grades levofloxacin and moxifloxacin from one call on the DNA gyrase subunit A gene, written gyrA, which leaves the class expansion nothing to add there. Those twelve agree isolate by isolate and not merely in aggregate.

The difference lies in the three injectables. The engine treats amikacin, kanamycin, and capreomycin as one class, where a mutation affecting any one confers resistance to all three. The cross-resistance among them is only partial in practice, which makes the trade generally unfavorable.

| Drug | Engine precision | Catalog precision | Engine F1 | Catalog F1 | Discordant | $\chi^2$ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Amikacin | 0.518 | 0.834 | 0.590 | 0.739 | 1,524 | 1280.6 |
| Capreomycin | 0.439 | 0.776 | 0.547 | 0.726 | 1,343 | 1061.5 |
| Kanamycin | 0.776 | 0.815 | 0.665 | 0.677 | 149 | 116.9 |

All three tests yield $p < 10^{-26}$. The expansion buys 2.2 points of sensitivity on amikacin and 4.2 on capreomycin, against the precision losses above, and F1 falls on all three.

The ratios carry more information here than the $p$-values. Because the engine calls a strict superset of the catalog, the test asks only whether the added calls are more often wrong than right, and at these cohort sizes the $p$-value reflects the denominator. A single set of mutations, carried by one group of isolates, produces all three tests. These fall in the 16S ribosomal RNA and enhanced intracellular survival genes, written rrs and eis. The three results constitute one finding measured three ways, not three independent confirmations.

The behavior is documented as a measured property of the heuristic and not as an implicit assumption. The score does not reflect the rule's intent, because the expansion only adds entries to the exclusion list, and its goal is to keep a likely-failing drug out of a regimen instead of predicting a phenotype.

## Query translation

The natural-language layer is scored by execution match against a gold query, where a generated query passes if it returns the same result set. On claude-sonnet-4-6, the reported run answered ten of eleven questions for 90.9 percent, with a Wilson interval of 62.3 to 98.4 percent. The interval matters more than the point estimate, because eleven questions cannot support a conclusion about translation quality in either direction.

Only nine questions are scored by execution match. The remaining two cannot be answered by a read query, with one requesting a write and one asking for a field the graph does not hold. Both are scored on refusal, which passes when the generated text either declares the question unanswerable or fails the read-only guard. An explicit refusal and an attempted write count alike, and the result file records the generated query only on failure, which leaves the two passing refusals with no trace for review.

The query generation runs at temperature zero, which does not make this scoring arm reproducible. As a result, seven runs returned ten of eleven four times and eleven of eleven three times. Every failing run failed the same lookup, where the query collects a relationship property without binding the relationship and Memgraph rejects it as an unbound variable. One unstable question describes this scoring arm better than a drifting score would, and an invalid query is a better failure than a plausible wrong answer.

The test suite covers the deterministic parts of the layer, including the read-only guard, routing, and normalization, which removes order clauses the database cannot satisfy after an aggregate while keeping them where a limit depends on the order.

## Case-based reasoning, the experimental component

Regimen accuracy is 78.6 percent, with a bootstrap interval from 76.1 to 81.0 percent. It sits 0.7 points below the majority-class baseline of 79.3 percent and 1.2 points under the ceiling of 79.8 percent. That ceiling marginalizes the year. The generator pairs the year with the profile to select a regimen, and no feature that retrieval matches on carries that information. Outcome accuracy is 74.6 percent, with an interval from 71.9 to 77.2 percent, landing exactly on its baseline of 74.6 percent and below its own ceiling of 75.5 percent, computed identically.

The engine assigns no regimen when none of the retrieved neighbors offers an applicable option backed by at least two of them. At a neighborhood of eighty that never occurred across the thousand cases, giving full coverage. Taking the most common regimen among the neighbors and ignoring outcome scores 77.8 percent, with an interval from 75.0 to 80.4 percent, which places outcome weighting 0.8 points ahead of a plain vote.

The overall figure hides the real difficulty. The Susceptible and MonoResistant cases each map to a single regimen and together hold 620 of the 1,000 cases, every one of which is placed correctly. The remaining 380 admit two or three regimens, and retrieval places 166 of them for 43.7 percent. The method performs well where the profile settles the answer and struggles where it does not.

| Profile | Regimen accuracy | n |
| --- | ---: | ---: |
| Susceptible | 100.0% | 500 |
| MonoResistant | 100.0% | 120 |
| PolyResistant | 41.7% | 60 |
| MDR | 42.2% | 180 |
| PreXDR | 51.2% | 80 |
| XDR | 40.0% | 60 |

The generator draws the regimen from the profile and the year. The year never enters the query, leaving retrieval unable to match on it, although the ranking does discount older cases. What retrieval can recover on this cohort is therefore bounded by the per-profile lookup whatever weights it carries. With the ceiling half a point above the baseline, the limit belongs to the synthetic cases and not to the weighting. The outcome layer measures the other way, and Calibration sets out why.

## Calibration

The predicted probability is the share of the eighty retrieved neighbors that succeeded, smoothed by adding one success and one failure. The smoothing keeps the logit that both scaling methods fit finite, which a raw share of exactly zero or one would not.

The expected calibration error of the smoothed probability is 0.0197 and the Brier score 0.1801. A constant prediction at the base rate scores 0.1895, which the smoothed probability beats by 0.0094. That constant is fitted to the outcomes it predicts, which makes it the strongest baseline of its kind and a conservative comparison.

Temperature scaling averages 1.087, with fold values from 1.049 to 1.144, and lowers the calibration error from 0.0197 to 0.0059. Platt scaling fits slopes from 0.800 to 1.090, averaging 0.921, and raises the error to 0.0251 while worsening the Brier score marginally to 0.1813. Both methods are fit on four folds and applied to the held-out fold, which keeps every case out of the fit that scores it. The Platt slopes sitting near one indicate a fit close to the identity, which suggests neither scaling pulls scores toward the base rate to any great extent.

Neither scaling changes the ranking, which leaves the area under the curve of 0.6437 as the measure of discrimination.

The generator settles what those figures could have been. The success is drawn against a probability the generator computes from the profile, the regimen, and the patient risk factors. However, marginalizing the year and the regimen, neither of which retrieval observes, gives the best score any predictor reading the seven retrieved features could obtain. That ceiling is an area under the curve of 0.6685, a Brier score of 0.176, and an accuracy of 75.5 percent, compared to 0.6437, 0.1801, and 74.6 percent for retrieval. The computation runs through `outcome_ceiling` in `validation.py`, scored by the functions that score the outcome arm, which places the two on one scale.

Discrimination available above chance is 0.1685 and retrieval holds 0.1437 of it, or 85.3 percent of what the features permit. An earlier configuration retrieving ten neighbors produced an area under the curve of 0.5622 and held 37 percent of that quantity, identifying the neighborhood size as the binding constraint and not the weighting. The accuracy barely separates the three numbers, because the base rate sits near three quarters and a threshold of one half leaves the reported probability almost constant.
