import re
from urllib.parse import urlparse

class KGNormalizer5:

    def normalize(self, text: str) -> str:
        if not text:
            return ""

        # 1. Lowercase
        t = text.strip().lower()

        # 2. Remove quotes
        t = t.replace('"', '').replace("'", "")

        # 3. If it's a URL → extract domain
        if t.startswith("http://") or t.startswith("https://") or t.startswith("www."):
            parsed = urlparse(t if "://" in t else "https://" + t)
            domain = parsed.netloc

            # remove www.
            if domain.startswith("www."):
                domain = domain[4:]

            # remove TLD (.org, .com, .sk, .net, .info)
            domain = re.sub(r"\.[a-z]{2,4}$", "", domain)

            return domain

        # 4. Remove trailing slashes
        t = t.rstrip("/")

        # 5. Remove file extensions (.txt, .pdf, .jpg, .html…)
        t = re.sub(r"\.[a-z0-9]{1,4}$", "", t)

        # 6. Collapse multiple spaces
        t = re.sub(r"\s+", " ", t)

        return t
