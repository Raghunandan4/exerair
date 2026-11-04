SUGGESTIONS = (
    "How do daily goals work?",
    "My core won't connect",
    "What can I share with a doctor?",
)

URGENT = (
    "chest pain", "can't breathe", "cannot breathe", "trouble breathing", "struggling to breathe",
    "blue lips", "faint", "passing out", "emergency", "severe",
)

RULES = (
    (("connect", "pair", "bluetooth", "core", "device"),
     "Make sure your ExerAir core is powered on and close to your phone. Open Inhale or Exhale "
     "training and tap the core in the middle of the rings. If it can't connect, move closer and "
     "tap it again. (This demo uses a simulated device.)"),
    (("goal", "ring", "daily"),
     "Each day you aim for 30 reps at your target pressure for inhale and 30 for exhale. Each ring "
     "fills as you complete reps. Closing both rings counts toward your monthly goal of 20 days and "
     "your yearly goal of 200 days."),
    (("trophy", "trophies", "achievement", "badge"),
     "Trophies unlock as you train: streaks, total reps, peak pressures and ring days. Bronze, "
     "silver and gold add points, and Breath Master (platinum) unlocks when you collect the rest. "
     "Find them in History, then the trophy icon."),
    (("share", "doctor", "clinic", "privacy", "data"),
     "In Consult, pick a doctor or clinic, then choose your topics and exactly which data to share "
     "and for how long. You can stop sharing any time under Active sharing. In this demo nothing "
     "leaves your device."),
    (("mip", "mep", "pressure"),
     "MIP is the strongest pressure you can create breathing in, and MEP is the strongest breathing "
     "out. ExerAir trains each one separately and tracks your best peaks in History."),
    (("streak",),
     "A streak counts the days in a row you finished at least one session. Missing a day resets it, "
     "but your best streak stays in your records."),
    (("password", "email", "profile", "name", "theme", "dark", "light"),
     "Tap your avatar on the dashboard to open your profile. You can edit your name, age group and "
     "details, change your email or password, and switch between light, dark or system appearance."),
)


def reply(text: str) -> str:
    t = (text or "").lower().strip()
    if not t:
        return "Ask me about connecting your core, goals, trophies or sharing data with a clinician."
    if any(k in t for k in URGENT):
        return ("This sounds urgent. If you have trouble breathing, chest pain, or feel faint, call 911 "
                "(or your local emergency number) now. I can't help with emergencies.")
    for keys, answer in RULES:
        if any(k in t for k in keys):
            return answer
    return ("I can help with connecting your core, daily goals, trophies, and sharing data with a "
            "clinician. For medical questions, please message one of the doctors in Consult.")
