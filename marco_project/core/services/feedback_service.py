import json
import re
import logging
# from django.apps import apps
from .llm_service import get_model
from .prompt_templates import prompt_template
from core.models import Conversation, Feedback


def generate_feedback(conversation_id: int):
    try:
        # Import models dynamically to avoid circular imports
        # Conversation = apps.get_model('django_conversion', 'Conversation')
        # Feedback = apps.get_model('django_conversion', 'Feedback')
        
        conversation = Conversation.objects.select_related('scenario').get(id=conversation_id)
        
        # Format transcript
        transcript_text = "\n".join(
            f"{msg['speaker']}: {msg['text']}"
            for msg in conversation.transcription
        )
        
        # Get scenario language
        scenario_language = (
            conversation.scenario.language[0]
            if conversation.scenario.language else "english"
        )
        
        # Build prompt
        final_prompt = prompt_template.format(
            feedback_prompt=conversation.scenario.feedback_prompt,
            transcript=transcript_text,
            scenario_language=scenario_language,
            call_time=conversation.call_time
        )
        
        # Generate feedback with LLM (LAZY LOAD)
        model = get_model()
        response = model.invoke(final_prompt)
        raw_output = response.content.strip()
        
        # Extract JSON
        match = re.search(r"\{[\s\S]*\}", raw_output)
        if not match:
            logging.error(f"Invalid model output: {raw_output}")
            return {"summary": "Error generating feedback", "scores": {}}
        
        feedback_data = json.loads(match.group(0))
        
        summary = feedback_data.get("summary", "")
        scores = feedback_data.get("scores", {})
        
        # Save feedback
        Feedback.objects.create(
            conversation=conversation,
            summary=summary,
            scores=scores
        )
        
        return {"summary": summary, "scores": scores}
    
    except Exception as e:
        logging.error(f"Error generating feedback: {e}")
        return {"summary": "Error generating feedback", "scores": {}}

