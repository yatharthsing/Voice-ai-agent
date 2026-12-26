"""RAG: answer from our FAQ and price list, or admit that we do not know."""
import re
from pathlib import Path

from fastembed import TextEmbedding
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import InMemoryVectorStore
from langsmith import traceable

from agent import config

DATA = Path(__file__).parent.parent / "data"
TOP_K = 3
MIN_SCORE = 0.35  # chosen with scripts/check_retrieval.py


class LocalEmbeddings(Embeddings):
    """Small multilingual model that runs on the CPU, so retrieval needs no API key."""

    def __init__(self):
        self._model = TextEmbedding(config.EMBEDDING_MODEL)

    def embed_documents(self, texts):
        return [v.tolist() for v in self._model.embed(texts)]

    def embed_query(self, text):
        return self.embed_documents([text])[0]


def load_chunks() -> list[Document]:
    """One chunk per '## heading', so each chunk is one complete question or price."""
    chunks = []
    for file in ("faq.md", "price_list.md"):
        for section in re.split(r"^## ", (DATA / file).read_text(), flags=re.M)[1:]:
            title = section.splitlines()[0].strip()
            chunks.append(Document(section.strip(), metadata={"source": f"{file}#{title}"}))
    return chunks


class KnowledgeBase:
    def __init__(self, brain):
        self.brain = brain
        self.store = InMemoryVectorStore(LocalEmbeddings())
        self.store.add_documents(load_chunks())

    @traceable(run_type="retriever", name="retrieve")
    def retrieve(self, question: str) -> list[tuple[Document, float]]:
        return self.store.similarity_search_with_score(question, k=TOP_K)

    def answer(self, question: str) -> dict:
        """Two gates. Either one can say 'not in our documents'."""
        hits = self.retrieve(question)
        best = hits[0][1]
        if best < MIN_SCORE:                                   # gate 1: nothing similar
            return {"found": False, "why": f"best match {best:.2f} is below {MIN_SCORE}"}
        context = "\n\n".join(doc.page_content for doc, _ in hits)
        result = self.brain.answer(question, context)          # gate 2: similar, but no answer
        if not result.answerable or not result.answer:
            return {"found": False, "why": "retrieved text does not contain the answer"}
        return {"found": True, "answer": result.answer,
                "sources": [doc.metadata["source"] for doc, _ in hits]}
