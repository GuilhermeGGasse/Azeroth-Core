
import sys
import asyncio
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.core.config import settings
from app.ingestion.embeddings.embedding_generator import EmbeddingGenerator
from app.orchestrate.retrieval.vector_retriever import VectorRetriever


QUESTIONS = [
    {
        "id": "varian_001",
        "question": (
            "What were the major events in Varian Wrynn's "
            "life and reign as King of Stormwind?"
        ),
        "relevance": {
            "f77684b1-dfe4-4025-a3e6-983d8bd9dbe2": 1,
            "07dfb91a-4b4d-4b4c-8b8b-c765c5594cbb": 2,
            "a2e0809e-6872-45b8-9d88-0d31cea008c2": 2,
            "4baf52d0-b47a-4b07-8762-a3b0632da39a": 2,
            "bdc3f574-e6b8-4c0b-81c9-4c391f883e0c": 2,
            "65e00ee6-e277-4c5a-85d7-e3a282b8e5a9": 2,
            "b9cab0b2-09fe-4417-89c2-4a5ca7fce8b5": 2,
            "9e17d669-283a-4c9d-ade3-2764d32019e1": 1,
            "6f3f9958-9d6a-470d-91a4-ec15416a73f2": 1,
            "e58bb760-498f-4192-ab76-1160b2f51273": 1,
        }
    },
    {
        "id": "varian_002",
        "question": (
            "What happened to Varian Wrynn after he disappeared "
            "during the Defias Brotherhood conflict?"
        ),
        "relevance": {
            "689b4a6a-7540-4b7a-9b66-2a7f756e77db": 2,
            "b9cab0b2-09fe-4417-89c2-4a5ca7fce8b5": 2,
            "a2e0809e-6872-45b8-9d88-0d31cea008c2": 1,
            "e9e62386-2a30-454c-a7a4-559d304751c8": 2,
            "f77684b1-dfe4-4025-a3e6-983d8bd9dbe2": 0,
            "afd7f414-406f-4ecb-8abc-f0ec8979e794": 2,
            "07dfb91a-4b4d-4b4c-8b8b-c765c5594cbb": 1,
            "c5456284-eecc-43c5-9fca-2d3fcca8dbcf": 0,
            "e2578bb6-2b08-4033-b53f-83457633015a": 1,
            "fa180f30-d995-4704-884b-1b787a2d3cb6": 0,
        }
    },
    {
        "id": "varian_003",
        "question": (
            "What was Varian Wrynn's role in the conflict "
            "between the Alliance and the Horde?"
        ),
        "relevance": {
            "a2e0809e-6872-45b8-9d88-0d31cea008c2": 1,
            "b9cab0b2-09fe-4417-89c2-4a5ca7fce8b5": 2,
            "68549220-9dab-4650-b59f-89b2caad508d": 0,
            "f77684b1-dfe4-4025-a3e6-983d8bd9dbe2": 1,
            "c4773987-bcdd-4e7c-af57-66c59bcbab50": 2,
            "ec01f0b9-7392-4350-af66-620216c6e024": 2,
            "d3f02735-e9a9-4a89-aa7b-ef80a14efebe": 0,
            "6d6886df-7db5-4fcc-b92b-f8eb480ceb2a": 1,
            "07dfb91a-4b4d-4b4c-8b8b-c765c5594cbb": 0,
            "6f3f9958-9d6a-470d-91a4-ec15416a73f2": 2,
        }
    },
    {
        "id": "varian_004",
        "question": (
            "How did Varian Wrynn die, and what were "
            "the circumstances surrounding his death?"
        ),
        "relevance": {
            "d3f02735-e9a9-4a89-aa7b-ef80a14efebe": 1,
            "ca962fe4-1582-4562-b6d4-6e959337756a": 0,
            "4fa4e236-3510-4064-b6dc-92ad9d97f9d3": 1,
            "a2e0809e-6872-45b8-9d88-0d31cea008c2": 0,
            "b5f3f74d-971c-447b-a9d7-df35639b61b3": 2,
            "7a993e73-40d8-4681-947d-248580bff126": 0,
            "b9cab0b2-09fe-4417-89c2-4a5ca7fce8b5": 0,
            "689b4a6a-7540-4b7a-9b66-2a7f756e77db": 0,
            "fd2b1113-c44c-4dd8-8b2f-82cdcca0dd0c": 2,
            "233af0f4-269f-415f-a874-c2cd4e6bbe3e": 0,
        }
    }
]


CONFIGURATIONS = {
    "A - Default (Top 5)": {
        "top_k": 5,
        "min_similarity": 0.40,
    },
    "B - Default (Top 10)": {
        "top_k": 10,
        "min_similarity": 0.40,
    },
    "C - Broad (Top 10)": {
        "top_k": 10,
        "min_similarity": 0.0,
    },
}


def calculate_metrics(results, relevance):
    retrieved_ids = [
        str(chunk.chunk_id)
        for chunk in results
    ]

    # Scores 1 and 2 are considered relevant.
    relevant_ids = {
        chunk_id
        for chunk_id, score in relevance.items()
        if score >= 1
    }

    # Precision@5
    top_5 = retrieved_ids[:5]

    precision_at_5 = sum(
        1
        for chunk_id in top_5
        if relevance.get(chunk_id, 0) >= 1
    ) / 5

    # Recall@10
    top_10 = retrieved_ids[:10]

    recall_at_10 = (
        len(set(top_10) & relevant_ids) / len(relevant_ids)
        if relevant_ids
        else 0.0
    )

    # MRR: reciprocal rank of the first relevant result.
    reciprocal_rank = 0.0

    for rank, chunk_id in enumerate(retrieved_ids, start=1):
        if relevance.get(chunk_id, 0) >= 1:
            reciprocal_rank = 1 / rank
            break

    return {
        "precision_at_5": precision_at_5,
        "recall_at_10": recall_at_10,
        "mrr": reciprocal_rank,
    }


async def main():
    if not settings.TEST_DATABASE_URL:
        raise RuntimeError("TEST_DATABASE_URL is not configured.")

    engine = create_engine(
        settings.TEST_DATABASE_URL,
        pool_pre_ping=True,
    )

    SessionFactory = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )

    session = SessionFactory()
    embedding_generator = EmbeddingGenerator()

    # Stores metrics for the final averages.
    aggregate_metrics = {
        config_name: {
            "precision_at_5": [],
            "recall_at_10": [],
            "mrr": [],
        }
        for config_name in CONFIGURATIONS
    }

    try:
        database_name = session.execute(
            text("SELECT current_database()")
        ).scalar_one()

        print(f"DATABASE: {database_name}")

        if database_name != "warcraft_lore_test":
            raise RuntimeError(
                f"Unexpected database: {database_name}"
            )

        for question_index, question in enumerate(QUESTIONS, start=1):
            question_text = question["question"]
            relevance = question["relevance"]

            print("\n" + "=" * 100)
            print(
                f"QUESTION {question_index} "
                f"[{question['id']}]: {question_text}"
            )
            print("=" * 100)

            # Generate the embedding only once per question.
            query_embedding = await embedding_generator.generate_query(
                question_text
            )

            for config_name, config in CONFIGURATIONS.items():
                retriever = VectorRetriever(
                    session=session,
                    **config,
                )

                results = retriever.retrieve(list(query_embedding))

                metrics = calculate_metrics(
                    results=results,
                    relevance=relevance,
                )

                print(f"\n{config_name}")
                print(f"TOP_K: {config['top_k']}")
                print(f"MIN_SIMILARITY: {config['min_similarity']}")
                print(f"RETRIEVED: {len(results)}")

                for rank, chunk in enumerate(results, start=1):
                    print(
                        f"\n{rank}. "
                        f"ID: {chunk.chunk_id} | "
                        f"SIMILARITY: {chunk.similarity:.4f} | "
                        f"RELEVANCE: "
                        f"{relevance.get(str(chunk.chunk_id), 'UNJUDGED')}"
                    )

                    print(
                        f"SECTION: {' > '.join(chunk.section_path)}"
                    )
                    print(f"TITLE: {chunk.source_title}")
                    print(f"CONTENT: {chunk.content}")

                print("\nMETRICS:")
                print(
                    f"Precision@5: "
                    f"{metrics['precision_at_5']:.4f}"
                )

                print(
                    f"MRR@{config['top_k']}: "
                    f"{metrics['mrr']:.4f}"
                )

                aggregate_metrics[config_name][
                    "precision_at_5"
                ].append(metrics["precision_at_5"])

                aggregate_metrics[config_name][
                    "mrr"
                ].append(metrics["mrr"])

                if config["top_k"] >= 10:
                    print(
                        f"Recall@10: "
                        f"{metrics['recall_at_10']:.4f}"
                    )

                    aggregate_metrics[config_name][
                        "recall_at_10"
                    ].append(metrics["recall_at_10"])

        # Final averages across all questions.
        print("\n" + "=" * 100)
        print("FINAL AVERAGES")
        print("=" * 100)

        for config_name, metrics in aggregate_metrics.items():
            print(f"\n{config_name}")

            avg_precision = (
                sum(metrics["precision_at_5"])
                / len(metrics["precision_at_5"])
            )

            avg_mrr = (
                sum(metrics["mrr"])
                / len(metrics["mrr"])
            )

            print(f"Mean Precision@5: {avg_precision:.4f}")
            print(f"Mean MRR: {avg_mrr:.4f}")

            if metrics["recall_at_10"]:
                avg_recall = (
                    sum(metrics["recall_at_10"])
                    / len(metrics["recall_at_10"])
                )

                print(f"Mean Recall@10: {avg_recall:.4f}")

    finally:
        await embedding_generator.close()
        session.close()
        engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
