from django.test import TestCase

from .models import Conversation, Feedback, Scenario, User, Voice


class CoreModelsTestCase(TestCase):
    """Unit tests for Inbound Call Agent core models."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="marco_user",
            email="marco@example.com",
            password="securepassword123",
        )
        self.scenario = Scenario.objects.create(
            card_category="Sales",
            card_title="Cold Call Intro",
            description="Practice introductory sales call.",
            prompt="You are a prospect.",
            feedback_prompt="Score clarity and tone.",
        )

    def test_voice_and_scenario_str(self):
        voice = Voice.objects.create(name="alloy")
        self.assertEqual(str(voice), "alloy")
        self.assertEqual(str(self.scenario), "Cold Call Intro")
        self.assertTrue(self.scenario.is_active)

    def test_conversation_and_feedback_creation(self):
        convo = Conversation.objects.create(user=self.user, scenario=self.scenario)
        feedback = Feedback.objects.create(
            conversation=convo,
            summary="Clear introduction and pacing.",
            scores={"clarity": 9, "tone": 8},
        )
        self.assertEqual(str(convo), f"Conversation {convo.id} - marco_user")
        self.assertEqual(str(feedback), f"Feedback for Conversation {convo.id}")
