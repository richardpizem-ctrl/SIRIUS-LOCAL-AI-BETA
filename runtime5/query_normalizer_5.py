import re

class QueryNormalizer5:
    """
    Normalizuje vstupné dotazy pre Parser D a ReasoningEngine5.
    Odstraňuje domény, úvodzovky, URL prefixy a zjednocuje entity.
    """

    def __init__(self):
        pass

    def normalize(self, text: str) -> str:
        if not text:
            return ""

        t = text.strip().lower()

        # odstránenie úvodzoviek
        t = t.replace('"', '').replace("'", "")

        # odstránenie URL prefixov
        t = re.sub(r"https?://", "", t)
        t = re.sub(r"www\.", "", t)

        # ⭐ OPRAVA: odstránenie domén kdekoľvek v texte, nie len na konci
        t = re.sub(r"\.(com|org|sk|net|io|cz|de|uk|us|info|biz|co)\b", "", t)

        # odstránenie interpunkcie
        t = re.sub(r"[^\w\s\-]", " ", t)

        # zjednotenie whitespace
        t = re.sub(r"\s+", " ", t).strip()

        return t
