# prompt_templates.py
from langchain_core.prompts import PromptTemplate

 # PipelinePromptTemplate no longer used

LANGUAGE_INSTRUCTION = """
⚠️ IMPORTANT:
You MUST write the entire JSON response in **{scenario_language}**.
Only the JSON structure stays English — but all values must be written in the target language.
"""

CALL_TIME_RULE = """
⏱️ CALL TIME RULE (EXTREMELY IMPORTANT):
- The total call time is **{call_time} seconds**.
- If call_time is **less than 120 seconds (2 minutes)**:
    👉 You MUST NOT give recommendations.
    👉 The "recommendations" field MUST be exactly:
       "No recommendations are provided because the call duration was below 2 minutes."
    👉 DO NOT provide any advice, suggestions, or recommendations.
- If call_time is **120 seconds or more**, generate normal recommendations.
"""

STATIC_FEEDBACK_SUFFIX = """

🗣️ Conversation Transcript:
{transcript}

Remember: Your response MUST be ONLY valid JSON, with no text or explanation outside the JSON block.
"""

prompt_template = PromptTemplate(
    template=LANGUAGE_INSTRUCTION + CALL_TIME_RULE + "\n\n" + "{feedback_prompt}" + STATIC_FEEDBACK_SUFFIX,
    input_variables=["feedback_prompt", "transcript", "scenario_language", "call_time"]
)

rag_prompt_template = """
You are an assistant. Use the following document chunks to answer the question.
If you don't know, just say "I do not know". Don't make up information.

Question: {question}

Context:
{context}

Answer:
"""

rag_prompt = PromptTemplate(
    input_variables=["question", "context"],
    template=rag_prompt_template
)
