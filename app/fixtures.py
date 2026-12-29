from .engine import Extraction

SAMPLES = {
    "english": {
        "transcript": "I need to submit my lab report tomorrow, revise DSA today and wash my gym clothes. I might go to the movies if I get time.",
        "language": "en-IN",
        "tasks": [
            {"title": "Submit lab report", "evidence": "submit my lab report tomorrow", "deadline_quote": "tomorrow", "urgency": "high", "minutes": 60, "first_step": "Open the lab report and list the missing sections.", "needs_clarification": False, "question": ""},
            {"title": "Revise DSA", "evidence": "revise DSA today", "deadline_quote": "today", "urgency": "high", "minutes": 45, "first_step": "Solve one previously attempted DSA problem.", "needs_clarification": False, "question": ""},
            {"title": "Wash gym clothes", "evidence": "wash my gym clothes", "deadline_quote": "", "urgency": "normal", "minutes": 15, "first_step": "Put the clothes in the laundry basket.", "needs_clarification": False, "question": ""}
        ],
        "reply": "Let's start with the tasks you mentioned. Review the draft and choose a small first step."
    },
    "tamil": {
        "transcript": "இன்று DSA revise பண்ணனும், நாளை lab report submit பண்ணனும். Gym clothes wash பண்ணனும். Movie போகலாம், time இருந்தா.",
        "language": "ta-IN",
        "tasks": [
            {"title": "Revise DSA", "evidence": "இன்று DSA revise பண்ணனும்", "deadline_quote": "இன்று", "urgency": "high", "minutes": 45, "first_step": "Attempt one DSA question.", "needs_clarification": False, "question": ""},
            {"title": "Submit lab report", "evidence": "நாளை lab report submit பண்ணனும்", "deadline_quote": "நாளை", "urgency": "high", "minutes": 60, "first_step": "Open your draft and check the required sections.", "needs_clarification": False, "question": ""},
            {"title": "Wash gym clothes", "evidence": "Gym clothes wash பண்ணனும்", "deadline_quote": "", "urgency": "normal", "minutes": 15, "first_step": "Gather the clothes for laundry.", "needs_clarification": False, "question": ""}
        ],
        "reply": "நீங்கள் சொன்ன வேலைகளைச் சரிபார்த்து, முதலில் ஒரு சிறிய படியைத் தேர்ந்தெடுங்கள்."
    },
    "hindi": {
        "transcript": "आज assignment पूरा करना है, कल Rahul को call करना है. पुरानी meeting cancel है.",
        "language": "hi-IN",
        "tasks": [
            {"title": "Complete assignment", "evidence": "आज assignment पूरा करना है", "deadline_quote": "आज", "urgency": "high", "minutes": 60, "first_step": "Read the first assignment question.", "needs_clarification": False, "question": ""},
            {"title": "Call Rahul", "evidence": "कल Rahul को call करना है", "deadline_quote": "कल", "urgency": "normal", "minutes": 10, "first_step": "Check Rahul's availability.", "needs_clarification": True, "question": "Which day and time should the call be?"}
        ],
        "reply": "अपने कामों की सूची जाँचें और एक छोटा कदम चुनें।"
    },
}


def sample(key: str) -> tuple[str, str, Extraction]:
    item = SAMPLES[key]
    return item["transcript"], item["language"], Extraction.model_validate({
        "tasks": item["tasks"], "reply": item["reply"]
    })
