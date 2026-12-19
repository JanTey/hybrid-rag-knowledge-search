import gradio as gr

from embeddings import load_model
from search import COURSE_DOCS, search

model = load_model()
vectors = model.encode(COURSE_DOCS, convert_to_tensor=True)


def find_documents(question: str) -> str:
    if not question.strip():
        return "Введите вопрос"
    hits = search(model, COURSE_DOCS, vectors, question)
    return "\n".join(doc for doc, score in hits)


demo = gr.Interface(find_documents, inputs="text", outputs="text")

if __name__ == "__main__":
    demo.launch()
