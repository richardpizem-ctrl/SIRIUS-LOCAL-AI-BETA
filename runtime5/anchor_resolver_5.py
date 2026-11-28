class AnchorResolver5:
    """
    Prekladá normalizovaný text na:
    - source entitu
    - relation (normalizovaný)
    - target entitu
    """

    def __init__(self, kg):
        self.kg = kg

        # synonymá relačných fráz → hlavná fráza
        self.relation_synonyms = {
            # sklada sa z
            "sklada sa z": "sklada sa z",
            "je zlozene z": "sklada sa z",
            "pozostava z": "sklada sa z",

            # patri do
            "patri do": "patri do",
            "spada pod": "patri do",
            "je sucastou": "patri do",

            # je druh
            "je druh": "je druh",
            "je typ": "je druh",
            "patri medzi": "je druh",

            # nachadza sa v
            "nachadza sa v": "nachadza sa v",
            "je v": "nachadza sa v",
            "lezi v": "nachadza sa v"
        }

        # normalizované relačné frázy → KG názvy
        self.relation_map = {
            "sklada sa z": "sklada_sa_z",
            "patri do": "patri_do",
            "je druh": "je_druh",
            "nachadza sa v": "nachadza_sa_v",

            # priamy mapping pre underscore formy (ako v normalized inpute)
            "sklada_sa_z": "sklada_sa_z",
            "patri_do": "patri_do",
            "je_druh": "je_druh",
            "nachadza_sa_v": "nachadza_sa_v"
        }

        # runtime príkazy, ktoré ignorujeme
        self.command_prefixes = {
            "kg", "relate", "add", "query", "remove", "delete", "set"
        }

        # predložky a šumové slová
        self.noise_words = {
            "v", "vo", "z", "zo", "do", "na", "sa", "pod", "nad", "pri", "medzi"
        }

    def clean_entity(self, text: str) -> str:
        """
        Odstráni len šumové slová (predložky a 'sa'),
        ale nekrája koncovky – entita ostáva tak, ako ju zadáš.
        """
        if not text:
            return text

        # odstráni noise slová
        parts = [p for p in text.split() if p not in self.noise_words]
        if not parts:
            return ""

        cleaned = " ".join(parts).strip()

        # špeciálne mapovania (ak chceš opraviť historické chyby)
        special_map = {
            "polick": "policka",
            "policke": "policka",
            "mori": "more"
        }

        if cleaned in special_map:
            return special_map[cleaned]

        return cleaned

    def resolve(self, text: str) -> dict:
        tokens = text.split()

        # ERROR: prázdny vstup
        if len(tokens) == 0:
            return {
                "source": None,
                "relation": None,
                "target": None,
                "error": "Empty input"
            }

        # odstrániť runtime príkazy
        filtered = [t for t in tokens if t not in self.command_prefixes]

        # ERROR: po odfiltrovaní nič nezostalo
        if len(filtered) == 0:
            return {
                "source": None,
                "relation": None,
                "target": None,
                "error": "No content after removing commands"
            }

        relation = None
        relation_index = -1
        relation_length = 0

        # 3-slovné synonymá (longest match)
        for i in range(len(filtered) - 2):
            phrase = filtered[i] + " " + filtered[i+1] + " " + filtered[i+2]
            if phrase in self.relation_synonyms:
                main = self.relation_synonyms[phrase]
                relation = self.relation_map[main]
                relation_index = i
                relation_length = 3
                break

        # 2-slovné synonymá
        if relation is None:
            for i in range(len(filtered) - 1):
                phrase = filtered[i] + " " + filtered[i+1]
                if phrase in self.relation_synonyms:
                    main = self.relation_synonyms[phrase]
                    relation = self.relation_map[main]
                    relation_index = i
                    relation_length = 2
                    break

        # 1-slovné synonymá (textová forma)
        if relation is None:
            for i, t in enumerate(filtered):
                if t in self.relation_synonyms:
                    main = self.relation_synonyms[t]
                    relation = self.relation_map[main]
                    relation_index = i
                    relation_length = 1
                    break

        # 1-slovné relačné tokeny s underscore (ako v normalized inpute)
        if relation is None:
            for i, t in enumerate(filtered):
                if t in self.relation_map:
                    relation = self.relation_map[t]
                    relation_index = i
                    relation_length = 1
                    break

        # ERROR: žiadny vzťah nenájdený
        if relation is None:
            return {
                "source": None,
                "relation": None,
                "target": None,
                "error": "Missing relation"
            }

        # extrakcia source / target
        source_tokens = filtered[:relation_index]
        target_tokens = filtered[relation_index + relation_length:]

        source_raw = " ".join(source_tokens).strip()
        target_raw = " ".join(target_tokens).strip()

        # CLEAN
        source = self.clean_entity(source_raw)
        target = self.clean_entity(target_raw)

        # ERROR: chýba source
        if not source:
            return {
                "source": None,
                "relation": relation,
                "target": None,
                "error": "Missing source"
            }

        # ERROR: chýba target
        if not target:
            return {
                "source": source,
                "relation": relation,
                "target": None,
                "error": "Missing target"
            }

        # fallback: ak entita neexistuje, KG ju vytvorí
        if source and not self.kg.exists(source):
            self.kg.add_entity(source)

        if target and not self.kg.exists(target):
            self.kg.add_entity(target)

        return {
            "source": source,
            "relation": relation,
            "target": target
        }
