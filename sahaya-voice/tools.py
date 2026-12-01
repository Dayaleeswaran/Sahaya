"""Shared tool contract for Sahaya (voice and chat use the same functions).

STUB DATA: every record below is a SAMPLE for the prototype. Replace it with
officer-approved records from the knowledge base (Sasi) before any real use.
Do not treat these steps or documents as official requirements.
"""

SAMPLE_RECORDS = {
    "nic_replacement": {
        "service": "Replace a lost National Identity Card (NIC)",
        "keywords": ["nic", "identity card", "id card", "හැඳුනුම්පත", "அடையாள அட்டை", "lost"],
        "steps": [
            "Report the lost card at your local police station and keep the police report.",
            "Get the application form and have it certified by your Grama Niladhari.",
            "Hand in the application at your Divisional Secretariat with the documents below.",
        ],
        "documents": [
            "Police report about the lost NIC",
            "Birth certificate (original or certified copy)",
            "Recent photographs as stated on the application form",
            "Grama Niladhari certification on the form",
        ],
        "office": "Divisional Secretariat (forwarded to the Department for Registration of Persons)",
        "source": "SAMPLE record — awaiting officer approval",
    },
    "birth_certificate_copy": {
        "service": "Get a copy of a birth certificate",
        "keywords": ["birth", "certificate", "උප්පැන්න", "பிறப்பு"],
        "steps": [
            "Fill in the request form for a certified copy.",
            "Submit it at the Divisional Secretariat where the birth was registered.",
        ],
        "documents": [
            "Name, date and place of birth",
            "Parents' names as registered",
            "Your NIC",
        ],
        "office": "Divisional Secretariat (Registrar of Births)",
        "source": "SAMPLE record — awaiting officer approval",
    },
    "business_registration": {
        "service": "Register a sole-proprietor business",
        "keywords": ["business", "registration", "ව්‍යාපාර", "வணிக"],
        "steps": [
            "Check the business name is available at the Divisional Secretariat.",
            "Fill in the business registration form.",
            "Submit the form with the documents below.",
        ],
        "documents": [
            "Owner's NIC",
            "Proof of business address",
            "Grama Niladhari certificate for the business premises",
        ],
        "office": "Divisional Secretariat",
        "source": "SAMPLE record — awaiting officer approval",
    },
}


def search_gov_kb(query: str, lang: str = "en") -> dict:
    """Find the approved service record that matches a citizen's question.

    Plain function so the chat side (Habi) can import and reuse it.
    """
    q = query.lower()
    for key, record in SAMPLE_RECORDS.items():
        if any(k.lower() in q for k in record["keywords"]):
            return {"found": True, "record_id": key, **{k: v for k, v in record.items() if k != "keywords"}}
    return {
        "found": False,
        "message": "No approved record for this question. Refer the caller to their Divisional Secretariat.",
    }

