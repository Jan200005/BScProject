# Cross-national PRR framing on Twitter, 2022-2026

Code, codebook, hand-coded gold standard, and chapter sources for the thesis.

## What's in here

```
.
├── codebook.md             the locked codebook used for LLM coding
├── coding/                 LLM frame-extraction pipeline
├── irr/                    intercoder reliability + the 250-tweet gold standard
├── engagement_edges/       §5.3 analyses (frame match, lag, country network)
├── text_similarity/        §5.3.3 multilingual text-similarity test
├── lib.py                  shared helpers (canonical universe, edge query)
└── requirements.txt
```


## Setup

```bash
git clone <repo-url> prr-thesis
cd prr-thesis

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt


```

If you want to re-run the LLM coding step, also set:

```bash
export DEEPSEEK_API_KEY=...
```

## Running things

All commands below are run from the repo root.

**Intercoder reliability (Table 4.1) and LLM-vs-human (Table 4.2)**

```bash
cd irr
python compute_irr.py --gold-me gold_coder_a.csv --gold-co gold_coder_b.csv
# add --db ../tweets.db include-llm for the LLM-vs-human comparison
```

**LLM frame coding** (only needed if you want to re-code the corpus)

```bash
python coding/extract_frames.py setup    --db tweets.db
python coding/extract_frames.py validate --db tweets.db \
    --gold-me irr/gold_coder_a.csv --gold-co irr/gold_coder_b.csv
python coding/extract_frames.py run      --db tweets.db --concurrency 30
python coding/extract_frames.py status   --db tweets.db
```

**Engagement-edge analyses (§5.3.1, §5.3.2, §5.3.4)**

```bash
python engagement_edges/01_frame_match_test.py
python engagement_edges/02_lag_distribution.py
python engagement_edges/03_country_network.py
# each writes CSV + PNG + findings.md to engagement_edges/output/
```

**Text-similarity test (§5.3.3)**

```bash
python text_similarity/16_text_similarity.py
# writes CSV + PNG to text_similarity/outputs/
```

The text-similarity script downloads `paraphrase-multilingual-MiniLM-L12-v2` from Hugging Face on first run. It needs roughly 500 MB of disk and a working internet connection.

## Notes

* `lib.py` defines the canonical analytical universe and the engagement-edge query. Change it there and everything downstream stays consistent.
* The engagement-edge scripts open the database read-only. They will not modify `tweets.db`.
* The hand-coded gold standard (`gold_coder_a.csv`, `gold_coder_b.csv`) is the 250-tweet sample described in §4.2 of the thesis.
