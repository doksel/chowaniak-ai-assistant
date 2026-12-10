from typing import Literal

from pydantic import BaseModel, ValidationError

from app.llm import complete

Intent = Literal["question", "greeting", "off_topic", "unclear"]

ROUTER_PROMPT = """Classify the user's message for the website assistant of an education center in Kraków \
(Polish courses, state and TELC exams, university admissions, sworn translations).

Return JSON: {"intent": "<intent>"} where intent is one of:
- "question": asks anything about the center, its courses, exams, prices, documents, admissions, translations or contacts
- "greeting": hello, thanks or small talk without a question
- "off_topic": a clear question not related to the center
- "unclear": gibberish, a single random word, test input
If the message could be about studying, exams or living in Poland, choose "question": \
the assistant will search the website and hand over to a manager if nothing is found."""


class RouterDecision(BaseModel):
    intent: Intent


async def classify(message: str) -> Intent:
    raw = (await complete(ROUTER_PROMPT, message, max_tokens=20, json_mode=True)).text
    try:
        return RouterDecision.model_validate_json(raw).intent
    except ValidationError:
        return "question"  # fail-open: лучше попробовать ответить, чем отказать