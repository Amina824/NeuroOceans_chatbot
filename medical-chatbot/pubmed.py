import xml.etree.ElementTree as ET

import requests

import config

BASE_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"


def call(endpoint, params):
    params = {**params, "db": "pubmed", "tool": "medical_guidance_chatbot"}
    if config.NCBI_API_KEY:
        params["api_key"] = config.NCBI_API_KEY
    response = requests.get(f"{BASE_URL}/{endpoint}", params=params, timeout=20)
    response.raise_for_status()
    return response


def text_of(node):
    return "".join(node.itertext()).strip() if node is not None else ""


def parse_articles(xml_text):
    articles = []
    for item in ET.fromstring(xml_text).findall(".//PubmedArticle"):
        pmid = item.findtext(".//MedlineCitation/PMID", "")
        abstract = " ".join(text_of(part) for part in item.findall(".//Abstract/AbstractText"))
        year = item.findtext(".//JournalIssue/PubDate/Year") or item.findtext(
            ".//JournalIssue/PubDate/MedlineDate", ""
        )
        articles.append(
            {
                "pmid": pmid,
                "title": text_of(item.find(".//ArticleTitle")),
                "journal": item.findtext(".//Journal/Title", ""),
                "year": year[:4],
                "types": [t.text for t in item.findall(".//PublicationType")],
                "abstract": abstract[:1500] or "No abstract available.",
                "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
            }
        )
    return articles


def search(query, max_results=4):
    max_results = max(1, min(int(max_results), 8))
    found = call(
        "esearch.fcgi",
        {"term": query, "retmax": max_results, "retmode": "json", "sort": "relevance"},
    ).json()
    ids = found.get("esearchresult", {}).get("idlist", [])
    if not ids:
        return []
    return parse_articles(call("efetch.fcgi", {"id": ",".join(ids), "retmode": "xml"}).content)
