
import sys
import asyncio
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.core.config import settings
from app.orchestrate.rag_service import RAGService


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

    rag = RAGService(
        session=session,
        top_k=10,
        min_similarity=0.0,
    )

    questions = [
        "What was Theramore Isle, and where was it located?",
        "What were the major historical events involving Theramore Isle?",
        "What led to the destruction of Theramore Isle, and who was involved?",
        "Why was Theramore Isle strategically important in Kalimdor?",
        "What was the exact population of Theramore immediately before its destruction?",
    ]

    try:
        database_name = session.execute(
            text("SELECT current_database()")
        ).scalar_one()

        print(f"DATABASE: {database_name}")
        print(f"TOP_K: {rag.vector_retriever.top_k}")
        print(f"MIN_SIMILARITY: {rag.vector_retriever.min_similarity}")

        if database_name != "warcraft_lore_test":
            raise RuntimeError(
                f"Unexpected database: {database_name}"
            )

        for question in questions:
            print("\n" + "=" * 100)
            print(f"QUESTION: {question}")
            print("=" * 100)

            answer, retrieved_chunks = (
                await rag.answer_with_diagnostics(question)
            )

            print("\nRETRIEVED CHUNKS:")
            print(f"TOTAL: {len(retrieved_chunks)}")

            if not retrieved_chunks:
                print("No chunks were retrieved.")

            for index, chunk in enumerate(retrieved_chunks, start=1):
                print("\n" + "-" * 100)
                print(f"CHUNK: {index}")
                print(f"CHUNK ID: {chunk.chunk_id}")
                print(f"REVISION ID: {chunk.revision_id}")
                print(f"SIMILARITY: {chunk.similarity:.4f}")
                print(f"SOURCE TITLE: {chunk.source_title}")
                print(f"SOURCE KEY: {chunk.source_key}")
                print(
                    "SECTION: "
                    + (
                        " > ".join(chunk.section_path)
                        if chunk.section_path
                        else "Not specified"
                    )
                )
                print(f"URL: {chunk.source_url or 'Not available'}")

                print("\nCONTENT:")
                print(chunk.content)

            print("\n" + "=" * 100)
            print("GENERATED ANSWER:")
            print("=" * 100)
            print(answer)

    finally:
        await rag.close()
        session.close()
        engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
