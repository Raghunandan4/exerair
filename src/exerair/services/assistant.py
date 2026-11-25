SUGGESTIONS = (
    "How do daily goals work?",
    "My core won't connect",
    "What can I share with a doctor?",
    "How do I connect with a clinic?",
)

URGENT = (
    "chest pain", "can't breathe", "cannot breathe", "trouble breathing", "struggling to breathe",
    "blue lips", "faint", "passing out", "emergency", "severe",
)

RULES = (
    # ---- clinic features (added with the clinic update)
    (("find a clinic", "search for a clinic", "connect with a clinic", "connect to a clinic", "connect a clinic",
      "clinician", "clinicians"),
     "Open Consult a clinic. Your two doctors are at the top. Below them, under Clinicians, tap Find a clinic and "
     "search by name or email. Pick what to share (Live training and one results range), then tap Connect and share. "
     "Tap Update on the clinic's card to change it later."),
    (("is online", "is offline", "clinic online", "clinic offline", "online status", "shows online"),
     "A clinic shows ONLINE while its ExerAir clinician app is open and signed in. It checks in every couple of "
     "seconds and turns OFFLINE shortly after the app closes. You can still connect with an offline clinic. "
     "They will see what you shared the next time they sign in."),
    (("clinic request", "wants to connect", "clinic wants", "clinic asked", "a request", "approve", "deny",
      "not now", "pop-up", "popup"),
     "When a clinic asks to see your training, a Clinic request pop-up appears on whatever screen you are on "
     "(not during the game). Approve gives access, Deny says no, and Not now hides it for a while. The Clinics "
     "bar in Consult a clinic shows how many new requests are waiting, so you can answer later."),
    (("take back", "stop sharing", "revoke", "remove access", "cut off"),
     "You can take access back any time. Open Consult a clinic, tap the Clinics bar and press Take back next to "
     "what you shared, or press Stop sharing on the clinic's card. It works right away, and a clinic watching "
     "live loses the connection."),
    (("who looked", "who can see", "who has seen", "access log", "who viewed"),
     "Open the Clinics bar in Consult a clinic. Clinics with access lists who can see what, and Who looked at "
     "what shows the time, the clinic and what they opened."),
    (("live training", "watch me", "watch my", "watch live", "real time", "real-time"),
     "If you share Live training, a connected clinic can watch your session as it happens: your target, your "
     "pressure, and when you start and stop. They see nothing live unless you are training, and you can end it "
     "any time by taking access back."),
    (("results range", "how far back", "weekly data", "monthly data", "yearly data", "all-time data", "all time data",
      "what can the clinic see", "what does the clinic see", "clinic see my history"),
     "When you connect you choose a results range: Weekly (last 7 days), Monthly (30 days), Yearly (365 days), "
     "All time, or no results. The clinic sees your own History screen limited to that window, so the numbers "
     "match what you see. Pick a shorter range to share less."),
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
