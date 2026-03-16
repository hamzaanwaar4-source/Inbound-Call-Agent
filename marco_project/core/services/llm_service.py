import os
from langchain_openai import ChatOpenAI
from .prompt_templates import rag_prompt   

def get_model():
    """
    Lazily create and return a ChatOpenAI model instance.
    Requires OPENAI_API_KEY to be set in the environment.
    """
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("Missing OPENAI_API_KEY environment variable")

    return ChatOpenAI(
        temperature=0,
        model="gpt-4o-mini",
        openai_api_key=api_key,
    )


def generate_llm_response(query: str, docs):
    """
    Generate final LLM response using query + docs.
    `docs` should be a list of objects with a `page_content` attribute,
    OR you can pass list of strings and adapt below.
    """
    if not docs:
        return "I do not know"

    # Combine chunks into one string
    # If docs are plain strings, replace doc.page_content with doc
    context = "\n\n".join(
        [getattr(doc, "page_content", str(doc)) for doc in docs]
    )

    # Build prompt using LangChain PromptTemplate
    final_prompt = rag_prompt.format(
        question=query,
        context=context,
    )

    model = get_model()
    response = model.invoke(final_prompt)
    return response.content
