"""Run RAGAS metrics against a JSONL set of question/answer/context examples."""

import argparse
import asyncio
import json
from pathlib import Path
from typing import Any

from sentence_transformers import SentenceTransformer

REQUIRED_FIELDS = {"question", "answer", "contexts", "ground_truth"}


class LocalEmbeddings:
    """Local sentence-transformers embeddings wrapped for RAGAS 0.4.x."""

    def __init__(self, model_name: str = "BAAI/bge-small-en-v1.5") -> None:
        self._model = SentenceTransformer(model_name)

    def embed_query(self, text: str) -> list[float]:
        return self._model.encode(text, normalize_embeddings=True).tolist()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._model.encode(texts, normalize_embeddings=True).tolist()

    async def aembed_query(self, text: str) -> list[float]:
        return await asyncio.to_thread(self.embed_query, text)

    async def aembed_documents(self, texts: list[str]) -> list[list[float]]:
        return await asyncio.to_thread(self.embed_documents, texts)


def load_dataset(path: Path) -> list[dict[str, Any]]:
    """Load and validate one JSON object per line."""
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as dataset_file:
        for line_number, line in enumerate(dataset_file, start=1):
            if not line.strip():
                continue
            row = json.loads(line)
            missing = REQUIRED_FIELDS.difference(row)
            if missing:
                raise ValueError(
                    f"{path}:{line_number} is missing: {', '.join(sorted(missing))}"
                )
            if not row["contexts"]:
                raise ValueError(
                    f"{path}:{line_number} must include at least one context"
                )
            rows.append(row)
    if not rows:
        raise ValueError(f"No evaluation examples found in {path}")
    return rows


def main() -> None:
    """Evaluate the provided answer/context records and print metric scores."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset",
        type=Path,
        default=Path(__file__).with_name("dataset.jsonl"),
        help="JSONL file with question, answer, contexts, and ground_truth fields",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional path to save the resulting metric values as JSON",
    )
    args = parser.parse_args()
    rows = load_dataset(args.dataset)

    from app.config import get_settings
    from datasets import Dataset
    from openai import OpenAI
    from ragas import evaluate
    from ragas.llms import llm_factory
    from ragas.metrics import (
        answer_relevancy,
        context_precision,
        context_recall,
        faithfulness,
    )

    settings = get_settings()
    if settings.llm_provider == "groq":
        api_key = settings.groq_api_key.get_secret_value()
        if not api_key:
            raise RuntimeError("GROQ_API_KEY is required for a Groq evaluation judge")
        base_url = "https://api.groq.com/openai/v1"
        model_name = settings.groq_model
    else:
        api_key = "ollama"
        base_url = f"{settings.ollama_base_url.rstrip('/')}/v1"
        model_name = settings.ollama_model

    judge_client = OpenAI(api_key=api_key, base_url=base_url)
    judge_llm = llm_factory(model=model_name, client=judge_client)
    embeddings = LocalEmbeddings(model_name=settings.embedding_model)

    dataset = Dataset.from_list(rows)
    result = evaluate(
        dataset,
        metrics=[faithfulness, answer_relevancy, context_precision, context_recall],
        llm=judge_llm,
        embeddings=embeddings,
    )

    df = result.to_pandas()
    metric_names = [
        "faithfulness",
        "answer_relevancy",
        "context_precision",
        "context_recall",
    ]
    scores = {
        name: float(df[name].mean())
        for name in metric_names
        if name in df.columns
    }

    output = {"examples": len(rows), "metrics": scores}
    print(json.dumps(output, indent=2))
    if args.output:
        args.output.write_text(
            json.dumps(output, indent=2) + "\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()