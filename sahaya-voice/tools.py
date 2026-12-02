"""Shared tool contract for Sahaya (voice and chat use the same functions).

STUB DATA: every record below is a SAMPLE for the prototype. Replace it with
officer-approved records from the knowledge base (Sasi) before any real use.
Do not treat these steps or documents as official requirements.
"""

from loguru import logger
from pipecat.adapters.llm.schemas.function_schema import FunctionSchema
from pipecat.adapters.llm.schemas.tools_schema import ToolsSchema
from pipecat.services.llm_service import FunctionCallParams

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
    """Find the approved Sri Lankan government service record (steps, documents, office, source) for a question.

    Always call this before stating any requirement. Shared by voice and WhatsApp chat.

    Args:
        query: The citizen's need in short English, e.g. "lost NIC replacement".
        lang: Language the citizen is using: "si" (Sinhala), "ta" (Tamil) or "en" (English).
    """
    q = query.lower()
    for key, record in SAMPLE_RECORDS.items():
        if any(k.lower() in q for k in record["keywords"]):
            return {"found": True, "record_id": key, **{k: v for k, v in record.items() if k != "keywords"}}
    return {
        "found": False,
        "message": "No approved record for this question. Refer the caller to their Divisional Secretariat.",
    }


async def _search_gov_kb_handler(params: FunctionCallParams):
    query = params.arguments.get("query", "")
    lang = params.arguments.get("lang", "en")
    result = search_gov_kb(query, lang)
    logger.info(f"search_gov_kb(query={query!r}, lang={lang!r}) -> found={result['found']}")
    await params.result_callback(result)


search_gov_kb_schema = FunctionSchema(
    name="search_gov_kb",
    description=(
        "Look up the approved Sri Lankan government service record (steps, documents, office, source) "
        "for the caller's question. Always call this before stating any requirement."
    ),
    properties={
        "query": {
            "type": "string",
            "description": "The caller's need in short English, e.g. 'lost NIC replacement'.",
        },
        "lang": {
            "type": "string",
            "enum": ["si", "ta", "en"],
            "description": "Language the caller is speaking: si=Sinhala, ta=Tamil, en=English.",
        },
    },
    required=["query", "lang"],
    handler=_search_gov_kb_handler,
)

TOOLS = ToolsSchema(standard_tools=[search_gov_kb_schema])
