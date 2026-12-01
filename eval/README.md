# RAG evaluation

The JSONL sample set includes ten questions and reference answers grounded in
[`sample_docs/sample.txt`](../sample_docs/sample.txt). Each line contains
`question`, a candidate `answer`, retrieved `contexts`, and `ground_truth`.

Install the optional evaluation dependencies and start the configured Ollama
model (or configure Groq credentials in `.env`) for the LLM judge:

```bash
python -m pip install -e "backend[eval]"
# Default judge uses OLLAMA_BASE_URL and OLLAMA_MODEL from .env.
python eval/run_ragas.py
python eval/run_ragas.py --output eval-results.json
```

To use Groq as the evaluation judge, set `LLM_PROVIDER=groq` and `GROQ_API_KEY`.
RAGAS uses the same local BGE embedding model configured for retrieval.

The checked-in answer/context pairs are an evaluation smoke-test fixture, not a
measured run of the live retrieval pipeline. For a meaningful project score,
replace `answer` and `contexts` with outputs from the system on a representative
held-out dataset. Do not report the fixture run as a production benchmark.

The runner reports faithfulness, answer relevancy, context precision, and
context recall. Each metric depends on judge behavior and dataset quality;
compare runs using the same dataset and evaluator configuration.
