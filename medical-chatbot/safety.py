import re

import config

EMERGENCY_PATTERNS = [
    r"chest (pain|pressure|tightness)",
    r"(can'?t|cannot|difficulty|trouble|struggling to) breath",
    r"short(ness)? of breath",
    r"unconscious|not breathing|passed out|unresponsive",
    r"severe bleeding|bleeding (heavily|a lot|won'?t stop)",
    r"seizure|convulsion",
    r"face (is )?droop|slurred speech|stroke",
    r"suicid|kill myself|end my life|self[- ]?harm|want to die",
    r"overdose|poison|swallowed (bleach|chemical)",
    r"anaphyla|throat (is )?(swelling|closing)",
    r"seene (mein|main) dard|saans (nahi|nahin)|behosh",
]


def is_urgent(text):
    text = text.lower().replace("’", "'")
    return any(re.search(pattern, text) for pattern in EMERGENCY_PATTERNS)


def urgent_message():
    return (
        f"This may be an emergency. Call {config.EMERGENCY_NUMBER} or go to the nearest "
        "emergency department now. Do not wait for a chatbot reply. If you can, ask "
        "someone near you to stay with you."
    )
