import json

import pubmed
import retriever


def search_health_knowledge(query):
    hits = retriever.search(query)
    return hits if hits else {"message": "Nothing found. The knowledge base may be empty."}


def search_pubmed(query, max_results=4):
    articles = pubmed.search(query, max_results)
    return articles if articles else {"message": "No papers found. Try broader terms."}


def calculate_bmi(weight_kg, height_cm):
    if not (20 <= weight_kg <= 400 and 100 <= height_cm <= 250):
        raise ValueError("enter an adult weight in kg and height in cm")
    bmi = round(weight_kg / (height_cm / 100) ** 2, 1)
    if bmi < 18.5:
        category = "underweight"
    elif bmi < 25:
        category = "normal range"
    elif bmi < 30:
        category = "overweight"
    else:
        category = "obesity"
    return {
        "bmi": bmi,
        "who_category": category,
        "note": "For adults only. People of South Asian origin have higher health risk from a BMI of 23.",
    }


FUNCTIONS = {
    "search_health_knowledge": search_health_knowledge,
    "search_pubmed": search_pubmed,
    "calculate_bmi": calculate_bmi,
}


def schema(name, description, properties, required):
    return {
        "type": "function",
        "name": name,
        "description": description,
        "strict": False,
        "parameters": {"type": "object", "properties": properties, "required": required},
    }


SCHEMAS = [
    schema(
        "search_health_knowledge",
        "Search the local health knowledge base.",
        {"query": {"type": "string"}},
        ["query"],
    ),
    schema(
        "search_pubmed",
        "Search PubMed for medical research papers. Use short English keywords and never include personal details.",
        {"query": {"type": "string"}, "max_results": {"type": "integer"}},
        ["query"],
    ),
    schema(
        "calculate_bmi",
        "Calculate body mass index for an adult.",
        {"weight_kg": {"type": "number"}, "height_cm": {"type": "number"}},
        ["weight_kg", "height_cm"],
    ),
]


def run_tool(name, arguments):
    args = {}
    try:
        args = json.loads(arguments or "{}")
        return FUNCTIONS[name](**args), args
    except Exception as error:
        return {"error": str(error)}, args
