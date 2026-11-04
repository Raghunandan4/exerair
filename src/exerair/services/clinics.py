from dataclasses import dataclass


@dataclass(frozen=True)
class Contact:
    id: str
    name: str
    kind: str        # "doctor" | "clinic"
    role: str
    org: str
    status: str      # "available" | "busy" | "offline"
    color: str
    blurb: str


# DEMO directory. Replace with a real provider/clinic API later.
CONTACTS = (
    Contact("dr-chen", "Dr. Maya Chen", "doctor", "Pulmonologist", "Demo clinic", "available",
            "#2E86AB", "Reviews breathing test results and training plans."),
    Contact("dr-hassan", "Dr. Omar Hassan", "doctor", "Respiratory therapist", "Demo clinic", "busy",
            "#7C4DFF", "Helps adjust resistance and daily goals."),
    Contact("dr-nair", "Dr. Priya Nair", "doctor", "Physical therapist", "Demo clinic", "available",
            "#0F766E", "Supports posture, effort and recovery questions."),
    Contact("desert-breath", "Desert Breath Clinic", "clinic", "Pulmonary clinic", "Demo clinic", "available",
            "#8C1D40", "Front desk and care team for general questions."),
    Contact("valley-rehab", "Valley Rehab Center", "clinic", "Rehabilitation center", "Demo clinic", "offline",
            "#E4572E", "Rehabilitation team. Leave a message after hours."),
)


def list_contacts() -> tuple:
    return CONTACTS


def get_contact(contact_id: str) -> Contact:
    for c in CONTACTS:
        if c.id == contact_id:
            return c
    raise KeyError(contact_id)
