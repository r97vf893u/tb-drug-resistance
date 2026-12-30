# Deployment

Memgraph runs in Docker, and the application and evaluation scripts run on the host. The project is a local portfolio prototype and requires nothing in the cloud beyond an Anthropic API key.

## Prerequisites

- Python 3.10 through 3.14, the versions covered by the test workflow
- Docker
- Git
- An Anthropic API key for the application and the expert-system scoring arm

## 1. Start Memgraph

```bash
docker run -d -p 7687:7687 -p 7444:7444 --name memgraph memgraph/memgraph-mage:3.9.0
```

Port 7687 carries the Bolt connection the code uses, and port 7444 streams logs to Memgraph Lab. To keep the graph after the container is removed, add `-v mg_lib:/var/lib/memgraph` before `--name`.

The container can be stopped, resumed, or removed by name.

```bash
docker stop memgraph     # stop without removing
docker start memgraph    # resume the same container
docker rm memgraph       # remove once stopped
```

## 2. Memgraph Lab, optional

Memgraph Lab is the visual interface for browsing the graph. Install the desktop app, or run the container below and open `localhost:3000`. The host address shown applies to Docker Desktop, including on macOS.

```bash
docker run -p 3000:3000 -e QUICK_CONNECT_MG_HOST=host.docker.internal memgraph/lab
```

## 3. Clone and install

```bash
git clone https://github.com/r97vf893u/tb-drug-resistance.git
cd tb-drug-resistance
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

The development file installs the runtime dependencies and adds `pytest`. Install `requirements.txt` instead if you do not intend to run the tests.

## 4. Datasets

The demo runs without the datasets. The full evaluation needs six files, about 44 MB in total, in a `Datasets/` folder at the project root.

| File | Contents |
| --- | --- |
| `WHO-UCN-TB-2023.7-eng.xlsx` | World Health Organization (WHO) mutation catalog |
| `EFFECTS.parquet` | catalog-graded mutations |
| `PREDICTIONS.parquet` | catalog genotypic calls |
| `DST_MEASUREMENTS.parquet` | measured drug-susceptibility testing (DST) phenotypes |
| `UKMYC_PHENOTYPES.parquet` | measured UKMYC plate phenotypes |
| `DRUG_CODES.csv` | three-letter drug code map |

The workbook comes from the [WHO catalog, second edition](https://www.who.int/publications/i/item/9789240082410), and the reader also accepts `2023_7` in its name. The other five files come from [CRyPTIC release 3.4.0](https://doi.org/10.5281/zenodo.15680920). That release also includes `MUTATIONS.parquet`, which is about 1 GB, and `DATA_SCHEMA.pdf`. The code reads neither one.

The first run that needs the isolate labels builds `Datasets/cryptic_features.parquet` from the DST, UKMYC, prediction, and drug code files. This cache rebuilds whenever one of those four files, `feature_engineering.py`, or `config.py` is newer than the cached copy.

## 5. Environment

The application does not use a `.env` file, because it takes the API key from its sidebar. Only `evaluation/validation.py` loads `.env`, and it needs `ANTHROPIC_API_KEY` for the expert-system scoring arm.

```bash
cp .env.example .env
```

Values in `.env` override the shell during validation, including any left blank. The defaults connect to `bolt://localhost:7687` without authentication, which matches the container in section 1. To reach a different database from the application or `src/tb_ontology.py`, export `NEO4J_URI`, `NEO4J_USER`, and `NEO4J_PASSWORD` in the shell.

## 6. Build the graph and score the system

Follow section 6.1 for the application only, or section 6.2 to reproduce the scores. Both clear the graph before rebuilding it.

### 6.1 Demo only

```bash
python src/tb_ontology.py
```

This applies the schema, loads the seed strains and patients, and merges the WHO catalog. The merge reads the 1,383 rows graded 1 or 2 and produces 1,291 mutation nodes. If the workbook is absent, the script prints a note and keeps the seed graph. A completed build ends with `Database initialized successfully`.

### 6.2 Full run

Section 6.1 is unnecessary here, because the validation script performs the same rebuild. The order below places the inexpensive checks first.

```bash
python src/who_catalog.py           # parses the catalog, writes nothing
python src/cbr_cases.py             # generates the synthetic cases, writes nothing
python src/feature_engineering.py   # rebuilds the label cache, prints the DST and UKMYC concordance
python -m pytest tests/ -q          # 133 tests
python evaluation/metrics.py        # writes evaluation/per_drug_results.json
python evaluation/validation.py     # writes evaluation/validation_results.json
```

Only the last command uses the database and the API. It runs three scoring arms, and an arm that cannot run is skipped without stopping the others.

| Scoring arm | Requires |
| --- | --- |
| Expert system | Memgraph and the API key |
| Case-based reasoning | nothing beyond the installed packages |
| CRyPTIC classification | the CRyPTIC files |

Both result files replace the committed copies. In the validation report, a skipped arm keeps its previous result, and the `arms_this_run` field lists the arms that were recomputed. The expert-system arm calls a live model, and its score can therefore change between runs.

If the expert-system arm is interrupted or a question fails on the API or the database, the next run resumes from `evaluation/.expert_checkpoint.json`. Changing the model, the schema, or the prompt examples discards that progress automatically. To discard it by hand, add `--fresh` to the validation command.

## 7. Run the application

```bash
streamlit run src/app.py
```

Enter the Anthropic API key in the sidebar, then click Initialize CBR to activate case-based reasoning. The first click imports 1,000 synthetic cases into the graph. Later browser sessions need one click to read them back.

Each question returns four tabs.

- **Query Results** gives the answer in plain English.
- **Expert System** shows the rules applied and their recommendations.
- **Case-Based Reasoning** shows similar cases and a success rate, for treatment questions about a patient.
- **Technical Details** shows the generated Cypher query, and the error if the query failed.

## 8. Run the tests

```bash
python -m pytest tests/ -q
```

The 133 tests run without the database, an API key, or the datasets. Continuous integration runs them on Python 3.10 through 3.14 for every push to main and every pull request into main.

## Troubleshooting

- **The application cannot reach the database.** Confirm that the container is running with port 7687 mapped, and that any exported `NEO4J_URI` points to it.
- **Memgraph fails to start.** Check `vm.max_map_count` against the [Memgraph system configuration guide](https://memgraph.com/docs/configuration/system-configuration).
- **The expert-system arm is skipped or reports errors.** Confirm that Memgraph is running and that `.env` holds a valid API key. The graph is cleared and rebuilt even when the key is missing.
- **Scores do not change after a dataset is replaced.** The new file may have kept an older modification time than the cache. Run `python src/feature_engineering.py` to rebuild it.
- **The application reports missing cases after a rebuild.** Section 6 cleared them from the graph. Click Initialize CBR to import them again.
