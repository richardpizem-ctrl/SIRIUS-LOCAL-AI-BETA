# runtime5/runtime_core_5.py
import glob
import json
import os
import re
import shlex
import socket
import unicodedata
from datetime import datetime
from .anchor_resolver_5 import AnchorResolver5
from .behavior_filter_5 import BehaviorFilter5
from .contextual_behavior_engine_5 import ContextualBehaviorEngine5
from .envoy_client_5 import EnvoyClient5
from .envoy_execution_layer_5 import EnvoyExecutionLayer5
from .envoy_normalizer_5 import EnvoyNormalizer5, complete_article_excerpt, strip_article_navigation
from .envoy_permission_layer_5 import PermissionLayer5
from .envoy_quarantine_5 import EnvoyQuarantine5
from .health_monitor_5 import HealthMonitor5
from .input_parser_5 import InputParser5
from .kg_core import KnowledgeGraph
from .kg_light_5 import KGLight5
from .kg_query import KGQuery
from .kg_reasoner import KGReasoner
from .kg_router import KGRouter
from .logging_5 import log5
from .query_normalizer_5 import QueryNormalizer5
from .reasoning_engine_5 import ReasoningEngine5
from .reasoning_rules_engine_5 import ReasoningRulesEngine5
from .security.family_safety_rules_5_x import FamilySafetyRules5_x
from .security.identity_engine_3_1 import IdentityEngine3_1
from .security.security_family_5_x import SecurityFamily5_x as SecurityFamily5
from .self_repair_5 import SelfRepair5
from .system_agent_5 import SystemAgent5
from .system_hooks_5 import SystemHooks5
from .workflow_engine_5 import WorkflowEngine5


class OfflineFallbackController:
    def __init__(self, queue_file: str = "offline_missing_queries.json"):
        self.queue_file = queue_file

    def is_online(self, host: str = "1.1.1.1", port: int = 53, timeout: float = 0.5) -> bool:
        try:
            socket.setdefaulttimeout(timeout)
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.connect((host, port))
            return True
        except (socket.TimeoutError, OSError):
            return False

    def log_missing_offline_query(self, entity: str, query_type: str = "entity_fact"):
        try:
            records = []
            if os.path.exists(self.queue_file):
                with open(self.queue_file, "r", encoding="utf-8") as f:
                    records = json.load(f)

            if not any(r.get("entity") == entity for r in records):
                records.append({
                    "entity": entity,
                    "query_type": query_type,
                    "timestamp": datetime.now().isoformat()
                })
                with open(self.queue_file, "w", encoding="utf-8") as f:
                    json.dump(records, f, ensure_ascii=False, indent=2)
                log5(f"[OfflineFallback] Entity '{entity}' buffered to {self.queue_file}")
        except Exception as e:
            log5(f"[OfflineFallback] Buffer logging failed: {e}")

    def evaluate_offline_gap(self, entity: str, clean_input: str, is_en: bool = False) -> str:
        self.log_missing_offline_query(entity=entity, query_type="unknown_gap")
        conditional_markers = ["ak ", "pokiaľ ", "kedže ", "if ", "suppose "]
        if any(marker in clean_input.lower() for marker in conditional_markers):
            if not is_en:
                return (
                    "SIRIUS [Offline Režim]: Pojem nemám v grafe, avšak podľa "
                    "konštrukcie zadania vyhodnocujem vzťah priamo zo zadanej podmienky."
                )
            else:
                return (
                    "SIRIUS [Offline Mode]: Entity is missing from graph, "
                    "evaluating structure from input condition directly."
                )

        if not is_en:
            return (
                f"SIRIUS [Offline Režim]: Pojem '{entity.upper()}' sa nenachádza v lokálnej "
                f"pamäti grafu. Envoy je nedostupný (bez siete). Uložené do offline fronty."
            )
        else:
            return (
                f"SIRIUS [Offline Mode]: Term '{entity.upper()}' is not present in local graph. "
                f"Envoy is offline. Request has been buffered locally."
            )


class RuntimeCore:
    SLOVAK_DIACRITICS_MAP = {
        "jablko": "Jablko", "pomaranc": "Pomaranč", "banan": "Banán", "hruska": "Hruška",
        "hrozno": "Hrozno", "jahoda": "Jahoda", "malina": "Malina", "slivka": "Slivka",
        "ceresna": "Čerešňa", "vysna": "Višňa", "cucoriedka": "Čučoriedka", "mandarinka": "Mandarínka",
        "egres": "Egreš", "broskyna": "Broskyňa", "marhula": "Marhuľa",
        "mrkva": "Mrkva", "zeler": "Zeler", "petrzlen": "Petržlen", "kalerab": "Kaleráb",
        "uhorka": "Uhorka", "paprika": "Paprika", "cibula": "Cibuľa", "cesnak": "Cesnak",
        "salat": "Šalát", "por": "Pór", "kapusta": "Kapusta", "kel": "Kel",
        "brokolica": "Brokolica", "karfiol": "Karfiol", "paradajka": "Paradajka", "rajcina": "Rajčina",
        "spenat": "Špenát", "hrach": "Hrach", "sosovica": "Šošovica", "fazula": "Fazuľa",
        "cicer": "Cícer", "soja": "Sója", "stolar": "Stolár", "tesar": "Tesár",
        "pekar": "Pekár", "kovac": "Kováč", "maliar": "Maliar", "lekar": "Lekár", "zubar": "Zubár",
        "hrnciar": "Hrnčiar", "freza": "Fréza", "frezu": "Fréza", "hoblik": "Hoblík", "hoblikom": "Hoblík",
        "pila": "Píla", "pilu": "Píla", "kladivo": "Kladivo", "kladivom": "Kladivo",
        "klieste": "Kliešte", "skrutkovac": "Skrutkovač", "vrtacka": "Vŕtačka", "vrtacku": "Vŕtačka",
        "bruska": "Brúska", "brusku": "Brúska", "dlato": "Dláto", "dlatom": "Dláto",
        "sekera": "Sekera", "sekeru": "Sekera", "meter": "Meter", "vodovaha": "Vodováha",
        "vodovahu": "Vodováha", "stetec": "Štetec", "stetoskop": "Stetoskop", "chlieb": "Chlieb",
        "podkova": "Podkova", "podkovu": "Podkova", "brana": "Brána", "branu": "Brána",
        "naradie": "Náradie", "nastroj": "Nástroj", "nastroje": "Nástroje",
        "keramika": "Keramika", "keramiku": "Keramika", "dzban": "Džbán", "dzbany": "Džbán",
        "miska": "Miska", "misky": "Miska",
        "stol": "Stôl", "stolicka": "Stolička",
        "stolicku": "Stolička", "skrina": "Skriňa", "skrinu": "Skriňa", "okno": "Okno",
        "okna": "Okná", "schodisko": "Schodisko", "schodiska": "Schodiská", "nabytok": "Nábytok",
        "dvere": "Dvere", "zelenina": "Zelenina", "ovocie": "Ovocie", "strukovina": "Strukovina",
        "kov": "Kov", "kovu": "Kov", "drevo": "Drevo", "dreva": "Drevo", "plech": "Plech", "plechu": "Plech",
        "beton": "Betón", "betonu": "Betón", "plast": "Plast", "plastu": "Plast", "ocel": "Oceľ", "ocele": "Oceľ",
        "hlinik": "Hliník", "hliniku": "Hliník", "kamen": "Kameň", "kamena": "Kameň", "sklo": "Sklo", "skla": "Sklo",
        "lan": "Ľan", "lanu": "Ľan", "ľan": "Ľan", "ľanu": "Ľan", "textil": "Textil", "hodvab": "Hodváb",
        "mys": "Myš", "myš": "Myš", "kon": "Kôň", "kôň": "Kôň", "macka": "Mačka", "mačka": "Mačka", "pes": "Pes",
        "fizika": "Fyzika", "fizyka": "Fyzika", "fyzika": "Fyzika", "fyzyka": "Fyzika",
        "bicykel": "Bicykel", "bicikel": "Bicykel",
        "elektrika": "Elektrika", "elektriku": "Elektrika", "krvacanie": "Krvácanie", "krvácanie": "Krvácanie"
    }

    PLURAL_DISPLAY_MAP_SK = {
        "skrina": "Skrine", "skrinu": "Skrine", "stolicka": "Stoličky", "stolicku": "Stoličky",
        "stol": "Stoly", "okno": "Okná", "okna": "Okná", "schodisko": "Schodiská",
        "schodiska": "Schodiská", "dvere": "Dvere", "nabytok": "Nábytok", "pila": "Píly",
        "hoblik": "Hoblíky", "freza": "Frézy", "frezu": "Frézy", "vrtacka": "Vŕtačky",
        "vrtacku": "Vŕtačky", "bruska": "Brúsky", "brusku": "Brúsky", "dlato": "Dláta",
        "kladivo": "Kladivá", "klieste": "Kliešte", "skrutkovac": "Skrutkovače",
        "dzban": "Džbány", "miska": "Misky", "podkova": "Podkovy", "brana": "Brány"
    }

    PLURAL_DISPLAY_MAP_EN = {
        "table": "Tables", "chair": "Chairs", "closet": "Closets", "cabinet": "Cabinets",
        "wardrobe": "Wardrobes", "window": "Windows", "door": "Doors", "furniture": "Furniture",
        "saw": "Saws", "plane": "Planes", "router": "Routers", "drill": "Drills",
        "grinder": "Grinders", "chisel": "Chisels", "hammer": "Hammers"
    }

    ENGLISH_CANONICAL_MAP = {
        "carpenter": "Carpenter", "baker": "Baker", "blacksmith": "Blacksmith", "painter": "Painter",
        "doctor": "Doctor", "dentist": "Dentist", "saw": "Saw", "plane": "Plane",
        "router": "Router", "milling cutter": "Milling Cutter", "hammer": "Hammer", "pliers": "Pliers",
        "screwdriver": "Screwdriver", "drill": "Drill", "grinder": "Grinder", "chisel": "Chisel",
        "axe": "Axe", "table": "Table", "chair": "Chair", "closet": "Closet",
        "cabinet": "Cabinet", "wardrobe": "Wardrobe", "bread": "Bread", "horseshoe": "Horseshoe",
        "fruit": "Fruit", "vegetable": "Vegetable", "legume": "Legume"
    }

    PROCEDURAL_GUIDES = {
        ("postavit", "dom"): [
            "1. Výber pozemku a projektová dokumentácia (architektonický návrh, inžinierske siete).",
            "2. Územné a stavebné povolenie.",
            "3. Výkopové práce a uloženie ležatej kanalizácie.",
            "4. Základové pásy a železobetónová základová doska s hydroizoláciou.",
            "5. Hrubá stavba (murovanie obvodových stien, nosných priečok a stropu).",
            "6. Krov, latovanie, strešná krytina a klampiarske prvky.",
            "7. Montáž okien a vchodových dverí (uzatvorenie stavby).",
            "8. Rozvody elektroinštalácie, vody, odpadu a podlahového kúrenia.",
            "9. Vnútorné omietky a liate podlahové potery.",
            "10. Kontaktný zatepľovací systém (fasáda) a finálna omietka.",
            "11. Dokončovacie práce (sadrokartóny, obklady, dlažby, sanita, interiérové dvere, maľovanie).",
            "12. Revízie systémov a kolaudácia stavby."
        ],
        ("postaviť", "dom"): [
            "1. Výber pozemku a projektová dokumentácia (architektonický návrh, inžinierske siete).",
            "2. Územné a stavebné povolenie.",
            "3. Výkopové práce a uloženie ležatej kanalizácie.",
            "4. Základové pásy a železobetónová základová doska s hydroizoláciou.",
            "5. Hrubá stavba (murovanie obvodových stien, nosných priečok a stropu).",
            "6. Krov, latovanie, strešná krytina a klampiarske prvky.",
            "7. Montáž okien a vchodových dverí (uzatvorenie stavby).",
            "8. Rozvody elektroinštalácie, vody, odpadu a podlahového kúrenia.",
            "9. Vnútorné omietky a liate podlahové potery.",
            "10. Kontaktný zatepľovací systém (fasáda) a finálna omietka.",
            "11. Dokončovacie práce (sadrokartóny, obklady, dlažby, sanita, interiérové dvere, maľovanie).",
            "12. Revízie systémov a kolaudácia stavby."
        ],
        ("build", "house"): [
            "1. Land survey and architectural blueprints (engineering and utilities planning).",
            "2. Building permits and legal approvals.",
            "3. Earthworks and trench excavation for utilities.",
            "4. Foundation footings, sub-slab plumbing, and reinforced concrete slab.",
            "5. Structural framing/masonry (exterior walls, interior load-bearing walls, floor decks).",
            "6. Roof framing, underlayment, shingles/tiles, and flashing.",
            "7. Exterior doors and windows installation (weatherproofing the envelope).",
            "8. Rough-in MEP (mechanical, electrical, plumbing, and HVAC routing).",
            "9. Interior drywall, plastering, and floor screeds.",
            "10. Exterior insulation (EIFS) and siding/stucco application.",
            "11. Interior finishes (tiling, flooring, painting, fixtures, and cabinetry).",
            "12. Final inspections and certificate of occupancy."
        ],
        ("zaviest", "vodovod do domu"): [
            "1. Projektová dokumentácia a súhlas vodární (žiadosť o pripojenie na verejný vodovod).",
            "2. Vytýčenie trasy výkopu a podzemných inžinierskych sietí.",
            "3. Výkopové práce v nezamŕzajúcej hĺbke (1,0 až 1,3 m pod terénom).",
            "4. Osadenie vodomernej šachty (betónová alebo plastová šachta na hranici pozemku).",
            "5. Montáž potrubia PE-HD (položenie do pieskového lôžka s trasovacím vodičom a modrou výstražnou fóliou).",
            "6. Napojenie na verejný vodovodný rad (navrtávacím pásom cez oprávnenú firmu / vodárne).",
            "7. Prestup do objektu cez základový pás (vloženie do chráničky s plynotesným a vodotesným utesnením).",
            "8. Montáž hlavného uzáveru vody, filtra mechanických nečistôt a vodomernej zostavy.",
            "9. Tlaková skúška tesnosti potrubia a preplach.",
            "10. Zásyp ryhy zeminou so zhutnením a osadenie úradného vodomeru správcom siete."
        ],
        ("zaviesť", "vodovod do domu"): [
            "1. Projektová dokumentácia a súhlas vodární (žiadosť o pripojenie na verejný vodovod).",
            "2. Vytýčenie trasy výkopu a podzemných inžinierskych sietí.",
            "3. Výkopové práce v nezamŕzajúcej hĺbke (1,0 až 1,3 m pod terénom).",
            "4. Osadenie vodomernej šachty (betónová alebo plastová šachta na hranici pozemku).",
            "5. Montáž potrubia PE-HD (položenie do pieskového lôžka s trasovacím vodičom a modrou výstražnou fóliou).",
            "6. Napojenie na verejný vodovodný rad (navrtávacím pásom cez oprávnenú firmu / vodárne).",
            "7. Prestup do objektu cez základový pás (vloženie do chráničky s plynotesným a vodotesným utesnením).",
            "8. Montáž hlavného uzáveru vody, filtra mechanických nečistôt a vodomernej zostavy.",
            "9. Tlaková skúška tesnosti potrubia a preplach.",
            "10. Zásyp ryhy zeminou so zhutnením a osadenie úradného vodomeru správcom siete."
        ],
        ("opravit", "elektriku"): [
            "1. Vypnúť hlavný istič v domovom/bytovom rozvádzači a zaistiť ho proti opätovnému zapnutiu.",
            "2. Dvojpólovou skúšačkou napätia (Vadaskou) overiť beznapäťový stav na fázovom vodiči (L voči N aj PE).",
            "3. Používať výhradne certifikované náradie s izoláciou do 1000 V.",
            "4. Skontrolovať správnosť pripojenia vodičov: L (čierna/hnedá fáza), N (svetlomodrý neutrál), PE (žlto-zelený ochranný).",
            "5. Dotiahnuť všetky skrutkové spoje na svorkách, skontrolovať krytie a až potom zapnúť istič."
        ],
        ("opraviť", "elektriku"): [
            "1. Vypnúť hlavný istič v domovom/bytovom rozvádzači a zaistiť ho proti opätovnému zapnutiu.",
            "2. Dvojpólovou skúšačkou napätia (Vadaskou) overiť beznapäťový stav na fázovom vodiči (L voči N aj PE).",
            "3. Používať výhradne certifikované náradie s izoláciou do 1000 V.",
            "4. Skontrolovať správnosť pripojenia vodičov: L (čierna/hnedá fáza), N (svetlomodrý neutrál), PE (žlto-zelený ochranný).",
            "5. Dotiahnuť všetky skrutkové spoje na svorkách, skontrolovať krytie a až potom zapnúť istič."
        ],
        ("zapojit", "elektriku"): [
            "1. Vypnúť hlavný prívod napätia a vyvesiť varovnú tabuľku.",
            "2. Overiť beznapäťový stav meracím prístrojom na všetkých svorkách.",
            "3. Zapojiť fázový vodič L (hnedý/čierny), neutrálny N (modrý) a ochranný vodič PE (žltozelený).",
            "4. Pevne dotiahnuť svorky a zaistiť správne mechanické odľahčenie káblov.",
            "5. Uzavrieť kryt elektroinštalácie a vykonať funkčnú skúšku."
        ],
        ("zastavit", "krvacanie z nosa"): [
            "1. Posadiť sa a mierne predkloniť hlavu dopredu (hlavu nikdy nezakláňať dozadu, aby krv nezatekala do hltana).",
            "2. Pevne stlačiť mäkkú časť nosových krídel prstami nepretržite na 10 minút.",
            "3. Dýchať ústami a na zátylok alebo čelo priložiť studený obklad.",
            "4. Ak krvácanie neprestáva ani po 20 minútach intenzívneho tlaku, vyhľadať lekársku pomoc."
        ],
        ("zastaviť", "krvácanie z nosa"): [
            "1. Posadiť sa a mierne predkloniť hlavu dopredu (hlavu nikdy nezakláňať dozadu, aby krv nezatekala do hltana).",
            "2. Pevne stlačiť mäkkú časť nosových krídel prstami nepretržite na 10 minút.",
            "3. Dýchať ústami a na zátylok alebo čelo priložiť studený obklad.",
            "4. Ak krvácanie neprestáva ani po 20 minútach intenzívneho tlaku, vyhľadať lekársku pomoc."
        ],
        ("zastavit", "krvacanie"): [
            "1. Bezodkladne vyvinúť priamy manuálny tlak priamo v rane cez čistú gázu alebo tkaninu.",
            "2. Naložiť sterilný tlakový obväz a ranu pevne obviazať.",
            "3. Pri masívnom tepnovom (striekajúcom) krvácaní priložiť škrtidlo / turniket nad ranu smerom k srdcu.",
            "4. Postihnutého uložiť do polohy proti šoku (nohy mierne nahor), zaistiť tepelný komfort a okamžite volať 155."
        ],
        ("zastaviť", "krvácanie"): [
            "1. Bezodkladne vyvinúť priamy manuálny tlak priamo v rane cez čistú gázu alebo tkaninu.",
            "2. Naložiť sterilný tlakový obväz a ranu pevne obviazať.",
            "3. Pri masívnom tepnovom (striekajúcom) krvácaní priložiť škrtidlo / turniket nad ranu smerom k srdcu.",
            "4. Postihnutého uložiť do polohy proti šoku (nohy mierne nahor), zaistiť tepelný komfort a okamžite volať 155."
        ],
        ("resuscitovat", "cloveka"): [
            "1. Skontrolovať bezpečnosť prostredia a overiť vedomie (oslovenie, zatrasenie ramenami).",
            "2. Zakloniť hlavu postihnutého, zdvihnúť bradu a 10 sekúnd kontrolovať prítomnosť normálneho dýchania.",
            "3. Okamžite privolať záchrannú zdravotnú službu (155 alebo 112) a dať telefón na hlasitý odposluch.",
            "4. Umiestniť pätu dlane do stredu hrudníka a začať stláčanie hrudníka (hĺbka 5–6 cm, tempo 100–120/min).",
            "5. Pokračovať nepretržite v pomere 30 stlačení ku 2 záchranným vdychom až do príchodu záchranárov."
        ],
        ("resuscitovať", "človeka"): [
            "1. Skontrolovať bezpečnosť prostredia a overiť vedomie (oslovenie, zatrasenie ramenami).",
            "2. Zakloniť hlavu postihnutého, zdvihnúť bradu a 10 sekúnd kontrolovať prítomnosť normálneho dýchania.",
            "3. Okamžite privolať záchrannú zdravotnú službu (155 alebo 112) a dať telefón na hlasitý odposluch.",
            "4. Umiestniť pätu dlane do stredu hrudníka a začať stláčanie hrudníka (hĺbka 5–6 cm, tempo 100–120/min).",
            "5. Pokračovať nepretržite v pomere 30 stlačení ku 2 záchranným vdychom až do príchodu záchranárov."
        ],
        ("poskytnut", "prvu pomoc"): [
            "1. Zaistiť bezpečnosť záchrancu aj postihnutého na mieste udalosti.",
            "2. Skontrolovať životné funkcie: vedomie a voľnosť dýchacích ciest.",
            "3. V prípade bezvedomia a zástavy dýchania zahájiť KPR (stláčanie hrudníka 30:2) a volať 155.",
            "4. Pri masívnom krvácaní prioritne stlačiť ranu a naložiť tlakový obväz.",
            "5. Zabezpečiť tepelný manažment (zabrániť podchladeniu) a monitorovať stav do príchodu ZZS."
        ]
    }

    def __init__(self, kg: KnowledgeGraph = None):
        log5("[RuntimeCore] Initializing Runtime 5.x")
        # Writable KG location for frozen EXE
        if getattr(__import__("sys"), "frozen", False):
            from sirius_paths import DATA_ROOT, BUNDLE_ROOT
            from shutil import copy2
            DATA_ROOT.mkdir(parents=True, exist_ok=True)
            for kg_name in ("autosave_kg.json", "autosave_kg_en.json"):
                destination = DATA_ROOT / kg_name
                if not destination.exists():
                    source = BUNDLE_ROOT / kg_name
                    if not source.is_file():
                        raise FileNotFoundError(f"Missing initial KG: {source}")
                    copy2(source, destination)
            self.base_dir = str(DATA_ROOT)
        else:
            self.base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        self.sk_file = os.path.join(self.base_dir, "autosave_kg.json")
        self.en_file = os.path.join(self.base_dir, "autosave_kg_en.json")

        self.permission_layer = PermissionLayer5()
        self.kg_sk = kg if kg is not None else KnowledgeGraph()
        self.kg_en = KnowledgeGraph()
        self.kg = self.kg_sk
        self.last_queried_entity = None
        self.last_queried_raw_input = None
        self.last_queried_attribute = None
        self._awaiting_envoy_confirmation = False
        self.fallback_ctrl = OfflineFallbackController(queue_file="offline_missing_queries.json")

        from .kg_flowerpot_repair import repair_flowerpot

        try:
            if repair_flowerpot(self.sk_file):
                log5("[RuntimeCore] Repaired historical flowerpot alias in SK graph.")
        except (OSError, ValueError) as error:
            log5(f"[RuntimeCore] Flowerpot alias repair skipped: {error}")
        self._safe_autoload_graph(self.kg_sk, self.sk_file, "autosave_kg_backup_*.json", "SK")
        self._safe_autoload_graph(self.kg_en, self.en_file, "autosave_kg_en_backup_*.json", "EN")
        
        # AUTOMATICKÁ POISTKA: Ak by sa v SK grafe predsa len nachádzali anglické relácie, okamžite ich vyfiltrujeme!
        self._sanitize_sk_graph_filter()

        self.kg_query = KGQuery(self.kg)
        self.rre = ReasoningRulesEngine5(self)
        self.kg_reasoner = KGReasoner(self.kg, self.kg_query, self.rre)
        self.kg_router = KGRouter(self.kg, self.kg_reasoner)
        self.kg_light = KGLight5(self.kg)
        self.quarantine = EnvoyQuarantine5()
        self.envoy_client = EnvoyClient5()
        self.envoy_normalizer = EnvoyNormalizer5(runtime=self)
        self.envoy_execution_layer = EnvoyExecutionLayer5(self)
        self.health = HealthMonitor5()
        self.workflow = WorkflowEngine5(self)
        self.self_repair = SelfRepair5()
        self.system_agent = SystemAgent5(kg=self.kg, quarantine=self.quarantine)
        self.system_agent.runtime = self
        self.reasoner = ReasoningEngine5(kg=self.kg, reasoner=self.kg_reasoner)
        self.parser = InputParser5()
        self.security = SecurityFamily5("config/security_identity.json")
        self.identity_engine = IdentityEngine3_1("config/security_identity.json")
        self.behavior_filter = BehaviorFilter5()
        self.family_safety = FamilySafetyRules5_x()
        self.context_engine = ContextualBehaviorEngine5()
        self.query_normalizer = QueryNormalizer5()
        self.anchor_resolver = AnchorResolver5(self.kg)
        from inspektor_general import InspectorGeneral
        self._inspektor_general = InspectorGeneral(self)

        log5(
            f"[RuntimeCore] Initialization complete "
            f"(SK entities: {len(getattr(self.kg_sk, 'entities', {}))}, "
            f"EN entities: {len(getattr(self.kg_en, 'entities', {}))})"
        )

    def _sanitize_sk_graph_filter(self):
        """Automaticky prefiltruje slovenský graf a vyhádže z neho omylom zanesené anglické relácie."""
        try:
            english_markers = {"bird", "apple", "car", "wheels", "animal", "fruit", "wings"}
            rels = getattr(self.kg_sk, "relations", [])
            if not rels:
                return
            
            clean_rels = []
            removed_count = 0
            for r in rels:
                src = str(r.get("source", "")).strip().lower()
                tgt = str(r.get("target", "")).strip().lower()
                if src in english_markers or tgt in english_markers:
                    removed_count += 1
                else:
                    clean_rels.append(r)
            
            if removed_count > 0:
                self.kg_sk.relations = clean_rels
                from .kg_export_import_5 import KGExportImport5
                KGExportImport5(self.kg_sk).export_to_file(self.sk_file)
                log5(f"[RuntimeCore] [SANITIZER] Automaticky odstránených {removed_count} anglických relácií zo slovenského grafu.")
        except Exception as e:
            log5(f"[RuntimeCore] [SANITIZER ERROR] {e}")

    def _safe_autoload_graph(self, target_kg: KnowledgeGraph, primary_path: str, backup_pattern: str, label: str):
        from .kg_export_import_5 import KGExportImport5
        loader = KGExportImport5(target_kg)

        backup_candidates = glob.glob(os.path.join(self.base_dir, backup_pattern))
        best_backup = None
        best_backup_size = 0
        for b_path in backup_candidates:
            try:
                sz = os.path.getsize(b_path)
                if sz > best_backup_size:
                    best_backup_size = sz
                    best_backup = b_path
            except OSError:
                pass

        primary_size = os.path.getsize(primary_path) if os.path.exists(primary_path) else 0

        if best_backup and best_backup_size > 20480 and primary_size < 5120:
            try:
                log5(f"[RuntimeCore] [SELF-REPAIR {label}] Primary file ({primary_size} B) is smaller than backup ({best_backup_size} B). Restoring from {os.path.basename(best_backup)}!")
                loader.import_from_file(best_backup)
                loader.export_to_file(primary_path)
                return
            except Exception as e:
                log5(f"[RuntimeCore] [SELF-REPAIR {label}] Backup restore failed: {e}")

        try:
            if not os.path.exists(primary_path):
                with open(primary_path, "w", encoding="utf-8") as f:
                    json.dump({"entities": {}, "relations": []}, f)
            loader.import_from_file(primary_path)
        except Exception as e:
            log5(f"[RuntimeCore] AUTOLOAD {label} error: {e}")
            if best_backup:
                try:
                    loader.import_from_file(best_backup)
                    log5(f"[RuntimeCore] Fallback loaded {label} from backup: {best_backup}")
                except Exception:
                    pass

    def _switch_active_kg(self, is_en: bool):
        self.kg = self.kg_en if is_en else self.kg_sk
        self.anchor_resolver.kg = self.kg
        self.kg_query.kg = self.kg
        self.kg_reasoner.kg = self.kg
        self.kg_router.kg = self.kg
        self.kg_light.kg = self.kg
        self.reasoner.kg = self.kg
        self.system_agent.kg = self.kg

        if hasattr(self.workflow, "steps") and isinstance(self.workflow.steps, dict):
            for step_obj in self.workflow.steps.values():
                if hasattr(step_obj, "kg"):
                    step_obj.kg = self.kg

    def _color_log(self, msg: str):
        GREEN = "\033[92m"
        RESET = "\033[0m"
        print(f"{GREEN}[ODPOVEĎ PRE PANEL] >>> {msg}{RESET}")

    @staticmethod
    def _strip_accents(text: str) -> str:
        if not text:
            return ""
        return "".join(
            c for c in unicodedata.normalize("NFD", str(text))
            if unicodedata.category(c) != "Mn"
        ).lower().strip()

    @classmethod
    def _phonetic_iy_key(cls, text: str) -> str:
        return cls._strip_accents(text).replace("y", "i")

    def _canonicalize_slovak_case(self, norm_key: str) -> str:
        if not norm_key:
            return ""

        typo_fixes = {
            "fizyka": "fyzika", "fizika": "fyzika", "fyzyka": "fyzika",
            "bicikel": "bicykel", "b&ycikel": "bicykel",
            "chemija": "chémia", "biologija": "biológia", "geometrija": "geometria"
        }
        if norm_key in typo_fixes:
            return typo_fixes[norm_key]

        neut_map = {
            "dreva": "drevo", "skla": "sklo", "zeleza": "železo", "zlata": "zlato",
            "striebra": "striebro", "plastu": "plast", "kovu": "kov", "kova": "kov",
            "lanu": "ľan", "lan": "ľan", "ľanu": "ľan", "ľan": "ľan", "plechu": "plech",
            "betonu": "beton", "kamena": "kamen", "piesku": "piesok", "cementu": "cement",
            "papiera": "papier", "profilu": "profil", "textilu": "textil", "kone": "kôň",
            "kona": "kôň", "koňa": "kôň", "elektriku": "elektrika", "krvacanie": "krvácanie"
        }
        if norm_key in neut_map:
            return neut_map[norm_key]

        if norm_key.endswith("e") and len(norm_key) >= 4:
            cand_fem = norm_key[:-1] + "a"
            if cand_fem in self.SLOVAK_DIACRITICS_MAP or (hasattr(self.kg, "entities") and cand_fem in self.kg.entities):
                return cand_fem

        if norm_key.endswith("u") and len(norm_key) >= 4:
            base = norm_key[:-1]
            if base in {"kov", "plech", "beton", "krov", "plast", "papier", "kamen", "piesok", "cement", "profil", "parapet", "zlab", "odkvap", "lan", "textil", "elektrik"}:
                if base == "elektrik":
                    return "elektrika"
                return self.SLOVAK_DIACRITICS_MAP.get(base, base).lower()
            if base.endswith(("ch", "t", "m", "n", "k", "v", "l", "r")):
                return base

        if norm_key.endswith("om") and len(norm_key) >= 5:
            cand1 = norm_key[:-2]
            if cand1 in self.SLOVAK_DIACRITICS_MAP:
                return cand1
            cand2 = norm_key[:-2] + "o"
            if cand2 in self.SLOVAK_DIACRITICS_MAP:
                return cand2

        return norm_key

    def _restore_slovak_accents(self, text: str) -> str:
        if not text:
            return ""
        norm_key = self.parser._normalize(text.strip().lower()) if hasattr(self.parser, "_normalize") else text.strip().lower()
        if norm_key in self.SLOVAK_DIACRITICS_MAP:
            return self.SLOVAK_DIACRITICS_MAP[norm_key]
        base_cand = self._canonicalize_slovak_case(norm_key)
        if base_cand in self.SLOVAK_DIACRITICS_MAP:
            return self.SLOVAK_DIACRITICS_MAP[base_cand]
        return text.strip().capitalize()

    def _format_english_term(self, text: str) -> str:
        if not text:
            return ""
        clean = text.strip().lower()
        if clean in self.ENGLISH_CANONICAL_MAP:
            return self.ENGLISH_CANONICAL_MAP[clean]
        return clean.capitalize()

    def _get_display_name(self, entity_key: str, is_en: bool = False) -> str:
        if not entity_key:
            return ""
        resolved = self._resolve_alias(entity_key.strip().lower())
        attrs = self.kg.get_attributes(resolved) or self.kg.get_attributes(entity_key.strip().lower()) or {}
        nazov = attrs.get("nazov")
        if is_en:
            return self._format_english_term(nazov) if nazov else self._format_english_term(resolved)
        if nazov and any(c in nazov for c in "áäčďéíĺľňóôŕšťúýžÁÄČĎÉÍĹĽŇÓÔŔŠŤÚÝŽ"):
            return nazov
        return self._restore_slovak_accents(nazov) if nazov else self._restore_slovak_accents(resolved)

    def _get_plural_display_name(self, entity_key: str, is_en: bool = False) -> str:
        if not entity_key:
            return ""
        resolved = self._resolve_alias(entity_key.strip().lower())
        norm = self.parser._normalize(resolved) if hasattr(self.parser, "_normalize") else resolved.lower()
        if is_en:
            return self.PLURAL_DISPLAY_MAP_EN.get(norm, self._get_display_name(resolved, is_en=True))
        return self.PLURAL_DISPLAY_MAP_SK.get(norm, self._get_display_name(resolved, is_en=False))

    def _clean_phrase_noise(self, phrase: str, preserve_brackets: bool = True) -> str:
        if not phrase:
            return ""
        text = phrase.strip()
        text = re.sub(r"[\[\]\{\}\<\>\"\']", "", text) if preserve_brackets else re.sub(r"[\(\)\[\]\{\}\<\>\"\']", "", text)
        return re.sub(r"\s+", " ", text).strip()

    def _strip_leading_articles(self, phrase: str) -> str:
        if not phrase:
            return ""
        p = phrase.strip()
        for art in ("a ", "an ", "the "):
            if p.lower().startswith(art):
                return p[len(art):].strip()
        return p

    def _strip_fillers(self, phrase: str) -> str:
        if not phrase:
            return ""
        return re.sub(r"^(?:aj|tiez|tiež|zaroven|zaroveň|also|as\s+well\s+as)\s+", "", phrase.strip(), flags=re.IGNORECASE).strip()

    def _resolve_alias(self, entity_name: str) -> str:
        if not entity_name:
            return entity_name
        curr = self._strip_leading_articles(entity_name.strip().lower())
        if hasattr(self.parser, "KNOWN_ENTITY_FIXES") and curr in self.parser.KNOWN_ENTITY_FIXES:
            curr = self.parser.KNOWN_ENTITY_FIXES[curr]
        curr = self._canonicalize_slovak_case(curr)
        
        if not hasattr(self, "_alias_dict_cache") or self._alias_dict_cache is None:
            self._alias_dict_cache = {}
            all_relations = getattr(self.kg, "relations", []) or (self.kg.get_all_relations() if hasattr(self.kg, "get_all_relations") else [])
            for r in all_relations:
                rel = str(r.get("relation", "")).strip().lower()
                tgt = str(r.get("target", "")).strip().lower()
                src = str(r.get("source", "")).strip().lower()
                if rel in {"alias", "synonymum", "canonical"}:
                    self._alias_dict_cache[src] = tgt
                elif rel == "je" and tgt.startswith("alias "):
                    self._alias_dict_cache[src] = tgt.replace("alias ", "").strip()
                elif rel == "je" and tgt.startswith("synonymum pre "):
                    self._alias_dict_cache[src] = tgt.replace("synonymum pre ", "").strip()
                    
        visited = set()
        while curr not in visited:
            visited.add(curr)
            if curr in self._alias_dict_cache:
                curr = self._alias_dict_cache[curr]
            else:
                break
        return curr

    @staticmethod
    def _format_local_fact_response(
        *, summary=None, disp_name="", clean_is=(), clean_other=(), is_en=False
    ) -> str:
        if summary is not None:
            return f"SIRIUS: {summary}"

        verb = "is" if is_en else "je"
        if clean_is and clean_other:
            is_text = ", ".join(clean_is)
            rel_text = " a ".join(clean_other)
            connector = "which" if is_en else "ktorý"
            return f"SIRIUS: {disp_name} {verb} {is_text}, {connector} {rel_text}."
        elif clean_is:
            is_text = " ".join(clean_is) if len(clean_is) == 2 and not is_en else ", ".join(clean_is)
            return f"SIRIUS: {disp_name} {verb} {is_text}."
        rel_text = " a ".join(clean_other)
        return f"SIRIUS: {disp_name} {rel_text}."

    def _lookup_local_entity_facts(self, raw_query_entity: str, is_en: bool = False) -> str | None:
        if not raw_query_entity:
            return None

        clean_q = self._strip_leading_articles(raw_query_entity.strip().lower().rstrip("?.,!;:'\""))
        if not is_en:
            clean_q = self._canonicalize_slovak_case(clean_q)

        resolved_q = self._resolve_alias(clean_q)
        restored_q = self._restore_slovak_accents(resolved_q).lower() if not is_en else resolved_q
        stripped_q = self._strip_accents(resolved_q)

        candidates_list = [resolved_q, clean_q, restored_q, stripped_q]
        if is_en:
            candidates_list.extend([f"the {clean_q}", f"a {clean_q}", f"an {clean_q}"])
        else:
            if clean_q == "okno":
                candidates_list.extend(["okna", "okná"])
            elif clean_q in ("okna", "okná"):
                candidates_list.append("okno")
            elif clean_q == "schodisko":
                candidates_list.extend(["schodiska", "schodiská"])

        candidates = [c for c in dict.fromkeys(candidates_list) if c]
        cand_iy_keys = {self._phonetic_iy_key(c) for c in candidates if len(c) >= 3}

        all_entities = getattr(self.kg, "entities", {}) or {}
        lower_ent_map = {}
        accent_free_map = {}
        iy_ent_map = {}

        for k in all_entities.keys():
            k_low = str(k).strip().lower()
            lower_ent_map[k_low] = k
            accent_free_map.setdefault(self._strip_accents(k_low), []).append(k)
            iy_ent_map[self._phonetic_iy_key(k_low)] = k

        matched_ent_keys = []
        for cand in candidates:
            actual_keys = [lower_ent_map.get(cand), *accent_free_map.get(self._strip_accents(cand), ())]
            if not any(actual_keys) and not is_en:
                actual_keys.append(iy_ent_map.get(self._phonetic_iy_key(cand)))
            for actual_key in actual_keys:
                if actual_key is None or actual_key in matched_ent_keys:
                    continue
                matched_ent_keys.append(actual_key)
                alias_target = self._resolve_alias(str(actual_key).lower())
                if alias_target in lower_ent_map and lower_ent_map[alias_target] not in matched_ent_keys:
                    matched_ent_keys.append(lower_ent_map[alias_target])

        for actual_key in matched_ent_keys:
            attrs = self.kg.get_attributes(actual_key) or {}
            summary = attrs.get("zhrnutie") or attrs.get("summary") or attrs.get("definition") or attrs.get("postup")
            if isinstance(summary, str) and attrs.get("stav") == "obohatené_cez_envoy":
                summary = strip_article_navigation(summary)
            if summary and len(str(summary).strip()) > 15:
                return self._format_local_fact_response(summary=summary)

        for actual_key in matched_ent_keys:
            descriptions = (self.kg.get_attributes(actual_key) or {}).get("popisy")
            if (not is_en and isinstance(descriptions, list) and descriptions
                    and all(isinstance(text, str) for text in descriptions)):
                return self._format_local_fact_response(summary=" ".join(descriptions))

        all_relations = getattr(self.kg, "relations", []) or (self.kg.get_all_relations() if hasattr(self.kg, "get_all_relations") else [])
        direct_is_targets = []
        other_rel_parts = []
        incoming_rel_parts = []

        cand_set = set(candidates) | {str(k).strip().lower() for k in matched_ent_keys}
        cand_stripped_set = {self._strip_accents(c) for c in cand_set}

        for r in all_relations:
            src_raw = str(r.get("source", "")).strip().lower()
            src_no_art = self._strip_leading_articles(src_raw)
            src_res = self._resolve_alias(src_no_art)
            rel_type = str(r.get("relation", "")).strip().lower()
            tgt_raw = str(r.get("target", "")).strip()

            if not tgt_raw or rel_type in {"alias", "synonymum", "canonical"}:
                continue

            is_source_match = (
                src_raw in cand_set
                or src_no_art in cand_set
                or src_res in cand_set
                or self._strip_accents(src_raw) in cand_stripped_set
                or (not is_en and self._phonetic_iy_key(src_raw) in cand_iy_keys)
            )

            if is_source_match:
                if rel_type in {"is", "je", "is_a", "are", "su", "sú"}:
                    direct_is_targets.append(tgt_raw)
                else:
                    other_rel_parts.append(f"{rel_type} {tgt_raw}")
                continue

            tgt_low = tgt_raw.lower()
            tgt_res = self._resolve_alias(tgt_low)
            is_target_match = (
                tgt_low in cand_set
                or tgt_res in cand_set
                or self._strip_accents(tgt_low) in cand_stripped_set
            )
            if is_target_match and len(src_raw) <= 35:
                src_disp = self._get_display_name(src_raw, is_en=is_en)
                rel_disp = rel_type.replace("_", " ")
                tgt_disp = self._get_display_name(tgt_low, is_en=is_en).lower()
                incoming_rel_parts.append(f"{src_disp} {rel_disp} {tgt_disp}")

        disp_name = self._get_display_name(matched_ent_keys[0] if matched_ent_keys else resolved_q, is_en=is_en)

        if direct_is_targets or other_rel_parts:
            noise_words = {"a", "i", "aj", "sa", "si", "zaobera", "mocovym", "cestam", "ustrojm", "tool", "ucel"}
            clean_is = []
            for t in dict.fromkeys(direct_is_targets):
                t_clean = t.replace("_", " ").strip().rstrip(".").rstrip()
                if len(t_clean) >= 2 and t_clean.lower() not in noise_words and t_clean not in clean_is:
                    clean_is.append(t_clean)
            if not is_en:
                incomplete_descriptions = {
                    "zariadenie " + target.removeprefix("zariadenie na ")
                    for target in clean_is if target.startswith("zariadenie na ")
                }
                clean_is = [target for target in clean_is if target not in incomplete_descriptions]
            if clean_is in (["medicinsky", "odbor"], ["medicínsky", "odbor"]):
                clean_is = ["medicínsky odbor"]

            clean_other = []
            for item in dict.fromkeys(other_rel_parts):
                if " " not in item:
                    continue
                rel_name, target_val = item.split(" ", 1)
                rel_clean = rel_name.replace("_", " ").strip()
                target_clean = target_val.replace("_", " ").strip()
                if len(target_clean) < 3 or target_clean.lower() in noise_words:
                    continue
                if rel_clean in {"sa zaobera", "zaobera sa", "sa zaoberá", "zaoberá sa"}:
                    phrase = f"sa zaoberá {target_clean}"
                else:
                    phrase = f"{rel_clean} {target_clean}"
                if phrase not in clean_other:
                    clean_other.append(phrase)

            if not clean_is and not clean_other:
                return None

            return self._format_local_fact_response(
                disp_name=disp_name, clean_is=clean_is, clean_other=clean_other, is_en=is_en
            )

        if incoming_rel_parts:
            unique_inc = ", ".join(list(dict.fromkeys(incoming_rel_parts))[:5])
            if unique_inc:
                return (
                    f"SIRIUS: {disp_name} is linked in local knowledge graph: {unique_inc}."
                    if is_en else
                    f"SIRIUS: {disp_name} má v lokálnom grafe zaznamenané väzby: {unique_inc}."
                )

        return None

    def _query_entity_habitat(self, entity_name: str, is_en: bool = False) -> tuple[str, bool]:
        raw_ent = self._strip_leading_articles(entity_name.strip().lower())
        resolved_ent = self._resolve_alias(raw_ent)
        all_entities = getattr(self.kg, "entities", {})
        target_key = resolved_ent if (isinstance(all_entities, dict) and resolved_ent in all_entities) else raw_ent
        if not is_en and target_key not in all_entities:
            accent_key = self._strip_accents(raw_ent)
            candidates = [key for key in all_entities if self._strip_accents(key) == accent_key]
            if len(candidates) == 1:
                target_key = self._resolve_alias(candidates[0])
        if not (isinstance(all_entities, dict) and target_key in all_entities):
            return None, False
        attrs = self.kg.get_attributes(target_key) or {}
        display_name = attrs.get("nazov") or self._get_display_name(target_key, is_en=is_en)
        habitat = attrs.get("vyskyt")
        if habitat and habitat not in ("neznámy", "unknown", "nešpecifikovaný"):
            en_hab = habitat.replace("Austrália", "Australia").replace("Nová Guinea", "New Guinea")
            return (f"{display_name} lives / is found in: {en_hab}." if is_en else
                    f"Výskyt ({display_name}): {habitat.rstrip('.')}."), True
        return (f"For '{display_name}' habitat is not recorded." if is_en else None), True

    def _handle_kg_delete_command(self, entity_name: str, is_en: bool) -> dict:
        ent_clean = self._resolve_alias(entity_name.strip().lower())
        all_entities = getattr(self.kg, "entities", {})
        if not isinstance(all_entities, dict) or ent_clean not in all_entities:
            msg = f"Entity '{entity_name}' not found in graph." if is_en else f"Entita '{entity_name}' nebola v grafe nájdená."
            self._color_log(msg)
            return {"status": "NOT_FOUND", "entity": ent_clean, "message": msg, "response": msg, "dispatcher_result": {"message": msg}}

        del all_entities[ent_clean]

        all_rels = getattr(self.kg, "relations", [])
        initial_len = len(all_rels)
        new_rels = [
            r for r in all_rels
            if self._resolve_alias(str(r.get("source", "")).strip().lower()) != ent_clean
            and self._resolve_alias(str(r.get("target", "")).strip().lower()) != ent_clean
        ]
        self.kg.relations = new_rels
        removed_rels_count = initial_len - len(new_rels)

        self.autosave_kg()
        msg = f"Entity '{entity_name}' and {removed_rels_count} related relations successfully deleted." if is_en else f"Entita '{entity_name}' a {removed_rels_count} súvisiacich relácií bolo úspešne vymazaných."
        self._color_log(msg)
        return {"status": "OK", "entity": ent_clean, "message": msg, "response": msg, "dispatcher_result": {"message": msg}}

    def _handle_kg_remove_relation_command(self, raw_input: str, is_en: bool) -> dict:
        try:
            tokens = shlex.split(raw_input)
        except Exception:
            tokens = raw_input.split()

        if len(tokens) >= 6 and tokens[0].lower() == "kg" and tokens[1].lower() == "remove" and tokens[2].lower() == "relation":
            src = tokens[3].strip()
            rel = tokens[4].strip()
            tgt = tokens[5].strip()
        else:
            msg = "Missing source/relation/target."
            self._color_log(msg)
            return {"status": "ERROR", "message": msg, "response": msg, "dispatcher_result": {"message": msg}}

        src_clean = self._resolve_alias(src.lower())
        rel_clean = rel.lower()
        tgt_clean = self._resolve_alias(tgt.lower())

        all_rels = getattr(self.kg, "relations", [])
        initial_len = len(all_rels)

        new_rels = [
            r for r in all_rels
            if not (
                self._resolve_alias(str(r.get("source", "")).strip().lower()) == src_clean
                and str(r.get("relation", "")).strip().lower() == rel_clean
                and (
                    self._resolve_alias(str(r.get("target", "")).strip().lower()) == tgt_clean
                    or str(r.get("target", "")).strip().lower() == tgt.lower()
                )
            )
        ]

        if len(new_rels) < initial_len:
            self.kg.relations = new_rels
            self.autosave_kg()
            msg = f"Relation '{src}' -[{rel}]-> '{tgt}' removed." if is_en else f"Vzťah '{src}' -[{rel}]-> '{tgt}' bol úspešne odstránený."
            self._color_log(msg)
            return {"status": "OK", "entity": src_clean, "message": msg, "response": msg, "dispatcher_result": {"message": msg}}
        else:
            msg = f"Relation '{src}' -[{rel}]-> '{tgt}' not found." if is_en else f"Vzťah '{src}' -[{rel}]-> '{tgt}' sa nenašiel."
            self._color_log(msg)
            return {"status": "NOT_FOUND", "entity": src_clean, "message": msg, "response": msg, "dispatcher_result": {"message": msg}}

    def _save_usage_fact(self, source, target, is_en=False):
        relation = "used for" if is_en else "používa sa"
        return self._save_learning_facts([(source, relation, target)], is_en)

    def _save_learning_facts(self, facts, is_en):
        from copy import deepcopy
        from tempfile import NamedTemporaryFile
        from .kg_export_import_5 import KGExportImport5

        graph_path = self.en_file if is_en else self.sk_file
        with self.kg.write_lock:
            new_facts = [fact for fact in facts if self.kg.find_relation(*fact) is None]
            if not new_facts:
                return "OK", "I already know this fact." if is_en else "Tento údaj už poznám."
            snapshot = deepcopy((self.kg.entities, self.kg.relations, self.kg.relation_index))
            temporary_path = None
            try:
                for fact in new_facts:
                    if not self.kg.add_relation(*fact):
                        raise ValueError("The graph rejected the relation")
                    self.kg.find_relation(*fact)["origin"] = "user" if is_en else "používateľ"
                with NamedTemporaryFile(dir=os.path.dirname(graph_path), delete=False) as stream:
                    temporary_path = stream.name
                result = KGExportImport5(self.kg).export_to_file(temporary_path)
                if result.get("status") != "ok":
                    raise OSError(result.get("error", "Graph export failed"))
                os.replace(temporary_path, graph_path)
            except (OSError, ValueError) as error:
                self.kg.entities, self.kg.relations, self.kg.relation_index = snapshot
                log5(f"[RuntimeCore] Fact save failed: {error}")
                return "ERROR", "Could not save the fact." if is_en else "Údaj sa nepodarilo uložiť."
            finally:
                if temporary_path and os.path.exists(temporary_path):
                    os.unlink(temporary_path)
        return "OK", "I saved the fact." if is_en else "Rozumiem, údaj som uložil."

    def _bind_learning_facts(self, facts, is_en, *, use_link=False):
        """Use conservative identity for writes; a graph alias is not consent."""
        from inspektor_general.explanation_contract import Request
        from inspektor_general.topic_resolution import (
            build_resolution, check_topic, exact, has_alias_edge, spelling_equivalent, surface,
        )
        from inspektor_general.question_answering import resolve_topic
        from runtime5.TECHNIC import _edges

        language = "EN" if is_en else "SK"
        if use_link:
            from runtime5.use_link_learning import bind_use_link

            source, _, target = facts[0]
            binding = bind_use_link(self.kg, source, target, language)
            return [binding] if binding else None
        edges = _edges(self.kg)
        self._alias_dict_cache = None  # The graph may have changed since preview.
        bound = []
        for source, relation, target in facts:
            requested = surface(source, language)
            candidate = self._resolve_alias(requested)
            matches = resolve_topic(requested, self.kg.entities, edges, language)
            if len(matches) > 1 or (not matches and has_alias_edge(requested, edges, language)):
                return None
            if matches and spelling_equivalent(requested, candidate):
                candidate = matches[0]
            # Read-only equivalence may allow a qualifier or a documented synonym.
            # A write never changes the meaning or follows such a redirect.
            resolution = build_resolution(requested, candidate, language)
            request = Request(language, candidate, ("learn", relation), resolution)
            if check_topic(request) or not spelling_equivalent(requested, candidate):
                return None
            bound.append((exact(candidate), relation, target))
        return bound

    @staticmethod
    def _learning_identity_refusal(source, is_en):
        message = (f"SIRIUS: I cannot safely identify ‘{source}’. No fact was saved. "
                   "Use the exact name of the intended topic." if is_en else
                   f"SIRIUS: Pojem „{source}“ neviem bezpečne priradiť. Nič som neuložil. "
                   "Použi presný názov pojmu, ktorý máš na mysli.")
        return {"status": "NEEDS_CLARIFICATION", "message": message, "response": message,
                "resolution_reason": "alias_topic_mismatch"}

    def _learning_facts(self, text, parsed, is_en):
        """Keep sentence learning on the same confirmation path in both interfaces."""
        from inspektor_general.topic_resolution import original_term

        intent = parsed.get("intent")
        if intent == "kg.learn_usage":
            args = parsed["args"]
            if args.get("english", False) != is_en:
                return []
            return [(original_term(text, args["source"]).casefold(),
                     "used for" if is_en else "používa sa", args["target"])]
        lower = " ".join(text.casefold().split())
        if ("?" in text or lower.startswith(("čo ", "co ", "kto ", "kde ", "kedy ",
                "ako ", "prečo ", "preco ", "what ", "who ", "where ", "when ", "how ",
                "why ", "does ", "do ", "is ", "are "))
                or intent in {"conversation.introduce", "kg.explore"}):
            return []
        if intent in {"kg.relate", "kg.learn_proposal"}:
            args = parsed.get("args", {})
            source = args.get("source") or parsed.get("source") or parsed.get("entity")
            relation = args.get("relation") or parsed.get("relation") or ("is" if is_en else "je")
            targets = parsed.get("targets") or args.get("targets") or args.get("target") or parsed.get("target")
            if isinstance(targets, str):
                targets = [part.strip() for part in re.split(r"[,;]", targets) if part.strip()]
            if source and isinstance(targets, list):
                return [(original_term(text, source).casefold(), relation, str(target).strip().rstrip(".!?"))
                        for target in targets if target]
        # Preserve the full target of declarations accepted by the former panel override.
        predicate = r"is a|is|are|has|have|deals with" if is_en else r"je|sú|su|má|ma|sa zaoberá|zaobera sa"
        match = re.fullmatch(rf"([\w -]+?)\s+({predicate})\s+(.+)", lower)
        if match and match[1] not in {"ja", "my", "ty", "on", "ona", "i", "we", "you", "it", "they"}:
            relation = "is" if match[2] == "is a" else match[2]
            target = ("a " if match[2] == "is a" else "") + match[3].rstrip(".!?")
            return [(match[1], relation, target)]
        return []

    def _propose_learning_facts(self, original, is_en, *, use_link=False):
        with self.kg.write_lock:
            facts = self._bind_learning_facts(original, is_en, use_link=use_link)
            if facts is None:
                return self._learning_refusal(original[0], is_en, use_link)
            return self._render_learning_proposal(original, facts, is_en, use_link=use_link)

    def _learning_refusal(self, fact, is_en, use_link):
        if not use_link:
            return self._learning_identity_refusal(fact[0], is_en)
        source, _, target = fact
        message = (f"SIRIUS: I cannot safely link ‘{source}’ and ‘{target}’. Nothing was saved. "
                   "Use the exact names, and make sure the second topic is already in the graph." if is_en else
                   f"SIRIUS: Pojmy „{source}“ a „{target}“ neviem bezpečne prepojiť. Nič som neuložil. "
                   "Použi presné názvy a over, že druhý pojem je už v grafe.")
        return {"status": "NEEDS_CLARIFICATION", "message": message, "response": message,
                "resolution_reason": "unresolved_use_link"}

    def _render_learning_proposal(self, original, facts, is_en, *, use_link=False):
        new_facts = [fact for fact in facts if self.kg.find_relation(*fact) is None]
        entity = facts[0][0]
        if not new_facts:
            message = "SIRIUS: I already know this fact." if is_en else "SIRIUS: Tento údaj už poznám."
            return {"status": "OK", "entity": entity, "message": message, "response": message}
        related = []
        for source, relation, target in new_facts:
            key = self.kg.relation_key(source, relation, target)
            rows = sorted(self.kg.relations, key=lambda row: self.kg.relation_key(
                row["source"], row["relation"], row["target"])[1] != key[1])
            for row in rows:
                if self.kg.relation_key(row["source"], row["relation"], row["target"])[0] == key[0]:
                    label = f"{row['source']} — {row['relation']} → {row['target']}"
                    if label not in related:
                        related.append(label)
        proposed = "\n".join(f"{source} — {relation} → {target}" for source, relation, target in new_facts)
        existing = "\n".join(related[:3])
        if related:
            message = (f"SIRIUS: I already have related facts, for example:\n{existing}\n"
                       f"Proposed additional fact:\n{proposed}\nSave it as additional knowledge? [YES/NO]" if is_en else
                       f"SIRIUS: Už mám súvisiace poznatky, napríklad:\n{existing}\n"
                       f"Navrhovaný ďalší poznatok:\n{proposed}\nUložiť ho ako ďalší poznatok? [ÁNO/NIE]")
        else:
            message = (f"SIRIUS: Save the following fact?\n{proposed}\n[YES/NO]" if is_en else
                       f"SIRIUS: Uložiť tento poznatok?\n{proposed}\n[ÁNO/NIE]")
        self._pending_knowledge_facts = new_facts, is_en, original, use_link
        return {"status": "pending_confirmation", "entity": entity, "message": message, "response": message}

    def _compare_local_topics(self, left, right, is_en=False):
        from .chemistry_reference import element_property

        lines = []
        for topic in (left, right):
            candidates = [topic]
            if not is_en:
                candidates.append(self._canonicalize_slovak_case(topic))
                if topic.endswith("om") and len(topic) > 3:
                    candidates.append(topic[:-2])
                if topic.endswith("ou") and len(topic) > 3:
                    candidates.append(topic[:-2] + "a")
            for name in dict.fromkeys(candidates):
                symbol = element_property(name, "znacka", english=is_en)
                if symbol["status"] == "OK":
                    atomic_number = element_property(name, "protonove_cislo", english=is_en)
                    lines.extend((symbol["message"], atomic_number["message"]))
                    break
                local_fact = self._lookup_local_entity_facts(name, is_en=is_en)
                if local_fact:
                    lines.append(local_fact.removeprefix("SIRIUS: "))
                    break
            else:
                lines.append(f"I have no local comparison data for '{topic}'." if is_en
                             else f"Pre „{topic}“ nemám lokálne údaje na porovnanie.")
        heading = "SIRIUS: Comparison using local information:" if is_en else "SIRIUS: Porovnanie podľa lokálnych údajov:"
        return heading + "\n" + "\n".join(lines)

    @property
    def inspektor_general(self):
        return self._inspektor_general

    def process(self, data: dict):
        result = self.inspektor_general.process(data)
        if isinstance(result, dict) and result.get("inspektor"):
            info = result["inspektor"]
            log5(f"[INSPEKTOR GENERAL] intent={info.get('intent')} language={info.get('language')}")
        return result

    def _process_legacy(self, data: dict):
        raw_input = data.get("input", "")
        language = data.get("language", "SK")
        is_en = str(language).upper().startswith("EN")
        log5(f"[RuntimeCore] Processing input: {data}")

        self._switch_active_kg(is_en)
        pending_learning = getattr(self, "_pending_knowledge_facts", None)
        self._pending_knowledge_facts = None
        self._alias_dict_cache = None
        habitat_choice = getattr(self, "_pending_habitat_choice", None)
        self._pending_habitat_choice = None
        if habitat_choice and not is_en:
            reply = self._strip_accents(raw_input.strip().casefold())
            if reply in {"ano", "nie"}:
                if reply == "ano":
                    answer, _ = self._query_entity_habitat(habitat_choice)
                    message = f"SIRIUS: {answer or 'Lokálny údaj o výskyte už nie je dostupný.'}"
                else:
                    message = "SIRIUS: Zrušené."
                self._color_log(message)
                return {"status": "OK", "entity": habitat_choice, "message": message, "response": message}
        pending_compare = getattr(self, "_pending_comparison", None)
        self._pending_comparison = None

        command = re.fullmatch(r"compare(?:\s+(.+))?" if is_en else r"porovnaj(?:\s+(.+))?",
                               raw_input.strip().rstrip("?!."), re.IGNORECASE)
        follow_up = re.fullmatch(r"with\s+(.+)" if is_en else r"(?:s|so)\s+(.+)",
                                 raw_input.strip().rstrip("?!."), re.IGNORECASE)
        matching_pending = pending_compare and pending_compare[1] == is_en
        if command or (matching_pending and follow_up):
            self._awaiting_envoy_confirmation = False
            self._pending_usage_fact = None
            if command:
                separator = r"\s+with(?:\s+|$)" if is_en else r"\s+(?:s|so)(?:\s+|$)"
                topics = re.split(separator, (command[1] or "").strip().casefold(), maxsplit=1)
                left = topics[0]
                right = topics[1] if len(topics) == 2 else ""
            else:
                left, right = pending_compare[0], follow_up[1].strip().casefold()
            if not left:
                message = "SIRIUS: Which two topics should I compare?" if is_en else "SIRIUS: Ktoré dva pojmy mám porovnať?"
            elif not right:
                from .chemistry_reference import element_property

                self._pending_comparison = left, is_en
                element = element_property(left, "znacka", english=is_en)
                label = (element["entity"] if element["status"] == "OK"
                         else self._get_display_name(self._resolve_alias(left), is_en=is_en))
                message = (f"SIRIUS: What should I compare {label} with?" if is_en
                           else f"SIRIUS: S čím chceš {label} porovnať?")
            else:
                message = self._compare_local_topics(left, right, is_en=is_en)
            return {"status": "OK", "message": message, "response": message}

        if raw_input.strip().lower().startswith("kg remove relation"):
            return self._handle_kg_remove_relation_command(raw_input, is_en)

        parsed_preview_early = self.parser.parse(raw_input)
        pending = pending_learning
        self._pending_usage_fact = None
        answer = self._strip_accents(raw_input.strip().casefold())
        yes, no = ("yes", "no") if is_en else ("ano", "nie")
        if pending and pending[1] == is_en and answer in {yes, no}:
            if answer == yes:
                with self.kg.write_lock:
                    current = self._bind_learning_facts(pending[2], is_en, use_link=pending[3])
                    if current is None or any(fact not in current for fact in pending[0]):
                        return self._learning_refusal(pending[2][0], is_en, pending[3])
                    status, message = self._save_learning_facts(pending[0], is_en)
            else:
                status, message = "OK", "Cancelled." if is_en else "Zrušené."
            return {"status": status, "entity": pending[0][0][0],
                    "message": f"SIRIUS: {message}", "response": f"SIRIUS: {message}"}

        if parsed_preview_early.get("intent") == "kg.learn_use_link":
            self._awaiting_envoy_confirmation = False
            args = parsed_preview_early["args"]
            if args["english"] == is_en:
                return self._propose_learning_facts([(args["source"], "", args["target"])], is_en, use_link=True)
            message = ("SIRIUS: Switch to SK to save a Slovak fact." if is_en else
                       "SIRIUS: Na uloženie anglického faktu prepni na EN.")
            return {"status": "NEEDS_CLARIFICATION", "message": message, "response": message}

        if parsed_preview_early.get("intent") == "kg.learn_usage":
            if parsed_preview_early["args"].get("english", False) != is_en:
                self._awaiting_envoy_confirmation = False
                message = ("SIRIUS: Switch to SK to save a Slovak fact." if is_en else
                           "SIRIUS: Na uloženie anglického faktu prepni na EN.")
                return {"status": "OK", "message": message, "response": message}
        facts = self._learning_facts(raw_input, parsed_preview_early, is_en)
        if facts:
            self._awaiting_envoy_confirmation = False
            return self._propose_learning_facts(facts, is_en)

        english_question = re.fullmatch(r"what\s+is\s+(.+?)\s+used\s+for\s*\??", raw_input.strip(), re.IGNORECASE)
        if is_en and english_question:
            source = self._resolve_alias(english_question[1])
            purposes = list(dict.fromkeys(
                row["target"].removeprefix("for ") for row in self.kg.relations
                if self._resolve_alias(row["source"]) == source and row["relation"] == "used for"
            ))
            message = (f"SIRIUS: {source.capitalize()} is used for {', '.join(purposes)}." if purposes
                       else f"SIRIUS: I have no stored information about what {source} is used for.")
            return {"status": "OK", "entity": source, "message": message, "response": message}

        if (not is_en and parsed_preview_early.get("intent") == "kg.relations"
                and parsed_preview_early["normalized"].startswith(("na co sa pouziva ", "na co sluzi "))):
            source = self._resolve_alias(parsed_preview_early["entity"])
            source_key = self._strip_accents(source)
            purposes = list(dict.fromkeys(
                row["target"] for row in self.kg.relations
                if self._strip_accents(row["source"]) == source_key
                and self._strip_accents(row["relation"]) in {"pouziva sa", "pouziva sa na", "vyuziva sa na"}
            ))
            if purposes:
                purpose_text = ", ".join(value if value.startswith("na ") else f"na {value}" for value in purposes)
                message = f"SIRIUS: {self._get_display_name(source)} sa používa {purpose_text}."
            else:
                message = f"SIRIUS: V grafe nemám uložený údaj o použití pojmu „{self._get_display_name(source)}“."
            return {"status": "OK", "entity": source, "message": message, "response": message}

        if (parsed_preview_early.get("intent") == "kg.explore"
                and parsed_preview_early.get("args", {}).get("technic")):
            # Resolve all candidates in TECHNIC before the single-target alias cache.
            return self.workflow.execute({
                **parsed_preview_early["args"], "intent": "kg.explore",
                "language": language, "raw_input": raw_input,
            })
        if parsed_preview_early.get("intent") == "kg.chemistry_property":
            from .chemistry_reference import element_property

            return element_property(parsed_preview_early["entity"],
                                    parsed_preview_early["args"]["attribute"], english=is_en)
        if parsed_preview_early.get("intent") == "kg.delete":
            target_entity_to_delete = parsed_preview_early.get("entity")
            if target_entity_to_delete:
                return self._handle_kg_delete_command(target_entity_to_delete, is_en)

        if any(char in raw_input for char in ["@", "#", "$", "%", "^", "*"]):
            if any(cmd in raw_input.lower() for cmd in ["kg query", "kg_query", "query"]):
                msg = "SIRIUS: Input rejected by Token Guard." if is_en else "SIRIUS: Vstup bol zamietnutý Token Guardom."
                self._color_log(msg)
                return {"status": "ERROR", "message": msg, "response": msg, "dispatcher_result": {"message": msg}}

        clean_input = self._clean_phrase_noise(raw_input, preserve_brackets=True).lower()
        clean_no_q = clean_input.rstrip("?.,!;:\'\"").strip()

        for filler in ("ok ", "dobre ", "jasne ", "ano ", "áno "):
            if clean_input.startswith(filler) and len(clean_input) > len(filler):
                if not self._awaiting_envoy_confirmation:
                    clean_input = clean_input[len(filler):].strip()
                    clean_no_q = clean_input.rstrip("?.,!;:\'\"").strip()
                    raw_input = raw_input[len(filler):].strip()
                    break

        exact_confirm = clean_input in ("áno", "ano", "yes", "y", "ok", "potvrdzujem", "confirm")
        if exact_confirm:
            if not self._awaiting_envoy_confirmation or not self.last_queried_entity:
                msg = "SIRIUS: No pending request." if is_en else "SIRIUS: Žiadna požiadavka nečaká na potvrdenie."
                self._color_log(msg)
                return {"status": "OK", "message": msg, "response": msg, "dispatcher_result": {"message": msg}}

            target_ent = self._strip_leading_articles(self.last_queried_entity)
            target_attr = self.last_queried_attribute
            raw_req = getattr(self, "last_queried_raw_input", None)
            ent_name = target_ent.lower().strip()

            request = {"entity": f"envoy://local/{ent_name}", "language": language, "user_approved": True}
            if target_attr == "vyskyt":
                request.update(attribute="vyskyt", language="SK")
            if target_attr == "formation":
                request["attribute"] = "formation"
            envoy_result = self.envoy_execution_layer.execute(request)
            normalized = envoy_result.get("normalized", {})
            if target_attr == "formation":
                self._awaiting_envoy_confirmation = False
                self.last_queried_entity = self.last_queried_raw_input = self.last_queried_attribute = None
                explanation = normalized.get("formation")
                if envoy_result.get("status") == "envoy-success" and explanation:
                    self.kg.set_attribute(ent_name, "formation", explanation)
                    self.autosave_kg()
                    source = "SOURCE: Wikipedia / Envoy" if is_en else "ZDROJ: Wikipédia / Envoy"
                    message = f"SIRIUS [{source}]: {explanation}"
                    status = "OK"
                else:
                    message = ("SIRIUS [Envoy]: I couldn't verify how it forms." if is_en else
                               "SIRIUS [Envoy]: Nepodarilo sa mi overiť, ako jav vzniká.")
                    status = "NOT_FOUND"
                self._color_log(message)
                return {"status": status, "entity": ent_name, "message": message, "response": message}
            if target_attr == "vyskyt":
                self._awaiting_envoy_confirmation = False
                self.last_queried_entity = self.last_queried_raw_input = self.last_queried_attribute = None
                habitat = normalized.get("vyskyt")
                habitat_choices = normalized.get("habitat_choices")
                if envoy_result.get("status") == "envoy-success" and isinstance(habitat, str) and habitat.strip():
                    title = normalized.get("title") or ent_name
                    key = title.casefold() if self._strip_accents(title.casefold()) == self._strip_accents(ent_name) else ent_name
                    if ent_name in self.kg_sk.entities:
                        key = ent_name
                    self.kg_sk.set_attribute(key, "vyskyt", habitat.strip())
                    self.autosave_kg(filename=self.sk_file, target_kg=self.kg_sk)
                    message = f"SIRIUS [ZDROJ: Wikipédia / Envoy]: Výskyt ({key}): {habitat.strip().rstrip('.')}."
                    status = "OK"
                elif habitat_choices:
                    labels = ", ".join(habitat_choices)
                    message = f"SIRIUS: „{ent_name}“ má viac významov. Zadaj otázku s celým názvom. Možnosti: {labels}."
                    status = "OK"
                else:
                    message = f"SIRIUS [Envoy]: Pre „{ent_name}“ sa nepodarilo overiť údaj o výskyte."
                    status = "NOT_FOUND"
                self._color_log(message)
                return {"status": status, "entity": ent_name, "message": message, "response": message}
            summary = strip_article_navigation(normalized.get("summary") or normalized.get("content") or "")
            if envoy_result.get("status") == "envoy-success" and (
                not summary or complete_article_excerpt(summary, len(summary)) != summary
            ):
                envoy_result = {"status": "envoy-incomplete", "error": (
                    "The definition is incomplete; nothing was saved." if is_en else
                    "Definícia je neúplná; nič som neuložil."
                )}
            if envoy_result.get("status") == "envoy-success":
                payload = envoy_result.get("normalized", {})
                title = payload.get("title") or target_ent.capitalize()
                canonical_node = ent_name if payload.get("scoped") else title.strip().lower()
                text_content = summary
                article = payload.get("provenance") or {}
                provenance = {k: article[k] for k in ("origin", "article_title", "source_url")
                              if isinstance(article.get(k), str) and article[k].strip()}

                self.kg.set_attribute(canonical_node, "stav", "obohatené_cez_envoy")
                self.kg.set_attribute(canonical_node, "nazov", canonical_node if payload.get("scoped") else title)
                self.kg.set_attribute(canonical_node, "zhrnutie", text_content)
                self.kg.set_attribute(canonical_node, "zhrnutie_provenance", provenance)

                query_clean = ent_name.strip().lower()
                if query_clean != canonical_node:
                    self.kg.add_entity(query_clean, {"type": "alias"})
                    self.kg.add_relation(query_clean, "alias", canonical_node)
                if raw_req:
                    raw_req_clean = self._strip_leading_articles(raw_req.strip().lower())
                    if (raw_req_clean not in (canonical_node, query_clean)
                        and self.parser.parse(raw_req).get("intent") != "kg.relations"):
                        self.kg.add_entity(raw_req_clean, {"type": "alias"})
                        self.kg.add_relation(raw_req_clean, "alias", canonical_node)

                if target_attr:
                    target_attr_clean = str(target_attr).lower().strip()
                    excluded_attrs = ("vyskyt", "ucel", "je_sucastou", "material", "stavia_sa_z", "vyraba_sa_z", "je", "is", "co_je", "what_is")
                    if target_attr_clean not in excluded_attrs:
                        if target_attr_clean in text_content.lower():
                            self.kg.add_relation(canonical_node, "is_a" if is_en else "je", target_attr_clean)
                            log5(f"[RuntimeCore] Verified fact added: {canonical_node} -[je]-> {target_attr_clean}")

                self.autosave_kg()
                self._awaiting_envoy_confirmation = False
                self.last_queried_entity = None
                self.last_queried_raw_input = None
                self.last_queried_attribute = None

                if text_content:
                    source_label = "SOURCE: Wikipedia / Envoy" if is_en else "ZDROJ: Wikipédia / Envoy"
                    res_line = f"SIRIUS [{source_label}]: {text_content}"
                else:
                    if is_en:
                        res_line = f"SIRIUS: Context for '{title}' retrieved and enriched into graph."
                    else:
                        res_line = f"SIRIUS [ZDROJ: Wikipédia / Envoy]: Kontext pre pojem '{title}' bol načítaný a obohatený do znalostného grafu."

                self._color_log(res_line)
                return {
                    "status": "OK",
                    "entity": canonical_node,
                    "message": res_line,
                    "response": res_line,
                    "response_source": "wikipedia_envoy" if text_content else None,
                    "article_provenance": provenance,
                    "dispatcher_result": {"entity": canonical_node, "message": res_line}
                }
            else:
                self._awaiting_envoy_confirmation = False
                self.last_queried_entity = None
                self.last_queried_raw_input = None
                self.last_queried_attribute = None
                fail_err = envoy_result.get("error")
                if not fail_err:
                    fail_err = (
                        f"Entity '{target_ent}' was not found in external knowledge base."
                        if is_en
                        else f"Pojem '{target_ent}' sa nepodarilo dohľadať v externej encyklopédii."
                    )
                msg = f"SIRIUS [Envoy]: {fail_err}"
                self._color_log(msg)
                status = "NEEDS_CLARIFICATION" if envoy_result.get("status") == "envoy-ambiguous" else "NOT_FOUND"
                return {"status": status, "entity": ent_name, "message": msg, "response": msg,
                        "envoy_choices": envoy_result.get("envoy_choices", ()),
                        "dispatcher_result": {"message": msg}}

        if self._awaiting_envoy_confirmation:
            if clean_input in ("nie", "no", "n") or clean_input.startswith("nie ") or clean_input.startswith("no "):
                self._awaiting_envoy_confirmation = False
                self.last_queried_entity = None
                self.last_queried_raw_input = None
                self.last_queried_attribute = None
                msg = "SIRIUS: Zrušené." if not is_en else "SIRIUS: Canceled."
                self._color_log(msg)
                return {"status": "OK", "message": msg, "response": msg, "dispatcher_result": {"message": msg}}

        # 2.5 DYNAMICKÉ PROCEDURÁLNE UČENIE
        proc_learn_patterns = [
            r"^postup\s+(?:pre|na)\s+(.+?)\s+je\s*:\s*(.+)$",
            r"^ako\s+(.+?)\s*:\s*(.+)$",
            r"^technologický\s+postup\s+(?:pre|na)\s+(.+?)\s+je\s*:\s*(.+)$",
            r"^procedure\s+for\s+(.+?)\s+is\s*:\s*(.+)$",
            r"^how\s+to\s+(.+?)\s*:\s*(.+)$"
        ]
        matched_learn = None
        for pat in proc_learn_patterns:
            m = re.match(pat, clean_input, re.IGNORECASE)
            if m:
                matched_learn = m
                break

        if matched_learn:
            raw_target_act = matched_learn.group(1).strip()
            raw_steps_str = matched_learn.group(2).strip()

            step_items = re.split(r"(?:\d+\.|\n|\r)+", raw_steps_str)
            clean_steps = [s.strip().rstrip(".,;") for s in step_items if s and s.strip()]
            if clean_steps:
                numbered_steps = [f"{i+1}. {st}." for i, st in enumerate(clean_steps)]
            else:
                numbered_steps = [f"1. {raw_steps_str}."]

            target_node = self._resolve_alias(self._canonicalize_slovak_case(raw_target_act.lower()))
            norm_node = self.parser._normalize(target_node) if hasattr(self.parser, "_normalize") else target_node

            self.kg.add_entity(norm_node, {
                "nazov": raw_target_act.capitalize(),
                "stav": "overené_postup_offline",
                "kroky": numbered_steps,
                "postup": " ".join(numbered_steps),
                "zhrnutie": " ".join(numbered_steps)
            })
            if norm_node != target_node:
                self.kg.add_entity(target_node, {"type": "alias"})
                self.kg.add_relation(target_node, "alias", norm_node)

            self.kg.add_relation(norm_node, "postup", " ".join(numbered_steps))
            self.autosave_kg()

            confirm_reply = (
                f"SIRIUS: Rozumiem. Technologický postup pre '{raw_target_act}' som úspešne uložil do pamäte znalostného grafu."
                if not is_en else
                f"SIRIUS: Understood. Procedural steps for '{raw_target_act}' have been successfully saved into knowledge graph."
            )
            self._color_log(confirm_reply)
            return {"status": "OK", "entity": norm_node, "message": confirm_reply, "response": confirm_reply, "dispatcher_result": {"action": "KG_PROCEDURAL_LEARN", "message": confirm_reply}}

        # 3. PROCEDURÁLNY ENGINE
        clean_input_for_how = clean_no_q.strip()
        en_how_match = re.match(r"^how\s+(?:to\s+|do\s+i\s+|can\s+i\s+)?([a-z]+)\s+(.+)$", clean_input_for_how)
        sk_how_match = re.match(r"^ako\s+([a-záäčďéíĺľňóôŕšťúýž]+)\s*(.*)$", clean_input_for_how)
        formation_pattern = (r"^how\s+(?:does|do)\s+(.+?)\s+form$" if is_en else
                             r"^ako\s+(?:vzniká|vznika|vznikajú|vznikaju)\s+(.+)$")
        formation_match = re.fullmatch(formation_pattern, clean_input_for_how)

        parsed_preview = self.parser.parse(raw_input)
        preview_intent = parsed_preview.get("intent")

        if preview_intent == "conversation.introduce":
            name = parsed_preview["args"]["name"]
            greeting = "Hi" if is_en else "Ahoj"
            question = "How can I help you?" if is_en else "Ako ti m\u00f4\u017eem pom\u00f4c\u0165?"
            address = f", {name}" if name else ""
            msg = f"SIRIUS: {greeting}{address}! {question}"
            self._color_log(msg)
            return {"status": "OK", "message": msg, "response": msg, "dispatcher_result": {"message": msg}}

        if not formation_match and (en_how_match or sk_how_match or preview_intent == "procedural.how_to"):
            if is_en and en_how_match:
                action = en_how_match.group(1).strip().lower()
                target_raw = en_how_match.group(2).strip().lower()
                target_obj = self._strip_leading_articles(target_raw)
            elif not is_en and sk_how_match:
                action = sk_how_match.group(1).strip().lower()
                target_raw = sk_how_match.group(2).strip().lower()
                target_obj = self._strip_leading_articles(target_raw)
            else:
                raw_action = parsed_preview.get("args", {}).get("action") or ""
                action = str(raw_action).lower().rstrip("?.,!")
                raw_ent2 = parsed_preview.get("entity") or ""
                target_obj = self._strip_leading_articles(str(raw_ent2)).lower().rstrip("?.,!")

            if is_en:
                if target_obj in ("housa", "hous", "a house", "the house"):
                    target_obj = "house"
                norm_action = action
                norm_target = target_obj
            else:
                norm_action = self.parser._normalize(action) if hasattr(self.parser, "_normalize") else action
                norm_target = self.parser._normalize(target_obj) if hasattr(self.parser, "_normalize") else target_obj
                norm_target = self._canonicalize_slovak_case(norm_target)

            if not norm_target:
                if norm_action in ("resuscitovat", "ozivovat"):
                    norm_action, norm_target = "resuscitovat", "cloveka"
                    target_obj = "človeka"

            target_candidates = {norm_target, target_obj}
            if hasattr(self.parser, "_normalize"):
                target_candidates.add(self.parser._normalize(target_obj))
            action_candidates = {norm_action, action}
            if hasattr(self.parser, "_normalize"):
                action_candidates.add(self.parser._normalize(action))

            steps = None

            possible_graph_keys = [
                f"{norm_action} {norm_target}".strip(),
                f"{action} {target_obj}".strip(),
                norm_target,
                target_obj
            ]
            expanded_keys = list(possible_graph_keys)
            for k in possible_graph_keys:
                restored = self._restore_slovak_accents(k)
                if restored and restored != k:
                    expanded_keys.append(restored.lower())
            possible_graph_keys = sorted(list(dict.fromkeys(expanded_keys)), key=lambda k: len(k), reverse=True)

            all_kg_entities = getattr(self.kg, "entities", {})
            for g_key in possible_graph_keys:
                if not g_key:
                    continue
                resolved_gk = self._resolve_alias(g_key)
                target_node = resolved_gk if resolved_gk in all_kg_entities else (g_key if g_key in all_kg_entities else None)
                if target_node:
                    ent_attrs = self.kg.get_attributes(target_node) or {}
                    if "kroky" in ent_attrs and ent_attrs["kroky"]:
                        raw_k = ent_attrs["kroky"]
                        steps = raw_k if isinstance(raw_k, list) else [str(raw_k)]
                        break
                    elif "postup" in ent_attrs and ent_attrs["postup"]:
                        p_txt = ent_attrs["postup"]
                        p_items = re.split(r"(?:\d+\.|\n|\r)+", p_txt)
                        steps = [f"{i+1}. {st.strip()}." for i, st in enumerate(p_items) if st and st.strip()]
                        break
                    elif "zhrnutie" in ent_attrs and ent_attrs["zhrnutie"]:
                        z_txt = ent_attrs["zhrnutie"]
                        if any(marker in z_txt.lower() for marker in ["zastavuje sa", "ošetruje sa", "znehybňuje", "vyplachuje", "postup"]):
                            steps = [f"1. {z_txt}"]
                            break

            if not steps:
                for (a_k, t_k), g_steps in self.PROCEDURAL_GUIDES.items():
                    norm_ak = self.parser._normalize(a_k) if hasattr(self.parser, "_normalize") else a_k
                    norm_tk = self.parser._normalize(t_k) if hasattr(self.parser, "_normalize") else t_k

                    action_exact = any(cand == norm_ak or cand == a_k for cand in action_candidates if cand)
                    target_exact = any(cand == norm_tk or cand == t_k for cand in target_candidates if cand)

                    if action_exact and target_exact:
                        steps = g_steps
                        break

            if not steps and len(target_obj.split()) <= 1:
                for (a_k, t_k), g_steps in self.PROCEDURAL_GUIDES.items():
                    norm_ak = self.parser._normalize(a_k) if hasattr(self.parser, "_normalize") else a_k
                    norm_tk = self.parser._normalize(t_k) if hasattr(self.parser, "_normalize") else t_k

                    action_matches = any(
                        cand == norm_ak or cand == a_k or (len(cand) >= 4 and cand[:4] == norm_ak[:4])
                        for cand in action_candidates if cand
                    )
                    target_matches = any(
                        cand == norm_tk or cand == t_k or (len(cand) >= 4 and cand[:4] == norm_tk[:4])
                        for cand in target_candidates if cand
                    )

                    if action_matches and target_matches:
                        steps = g_steps
                        break

            if steps:
                label_target = f" {target_obj}" if target_obj else ""
                header = (
                    f"SIRIUS: Technologický postup pre '{action}{label_target}':\n"
                    if not is_en
                    else f"SIRIUS: Procedural steps to '{action}{label_target}':\n"
                )
                res_msg = header + "\n".join(steps)
                self._color_log(res_msg)
                return {"status": "OK", "entity": norm_target or action, "message": res_msg, "response": res_msg, "dispatcher_result": {"action": "PROCEDURAL", "message": res_msg}}

            attrs = self.kg.get_attributes(norm_target) or self.kg.get_attributes(target_obj) or {}
            summary = attrs.get("zhrnutie", "")
            if is_en:
                res_msg = (
                    f"SIRIUS: Detailed procedural sequence for '{action} {target_obj}' is not recorded. "
                    f"Context: {summary if summary else 'No background facts.'}"
                )
            else:
                res_msg = (
                    f"SIRIUS: Presný technologický postup pre činnosť '{action} {target_obj}' nemám v pamäti spracovaný do krokov. "
                    f"Kontext: {summary if summary else 'Pojem nie je špecifikovaný v grafe.'}"
                )
            self._color_log(res_msg)
            return {"status": "OK", "entity": norm_target or action, "message": res_msg, "response": res_msg, "dispatcher_result": {"action": "PROCEDURAL", "message": res_msg}}

        # 3.2 Deterministické relácie
        en_direct_q = re.match(r"^what\s+(?:does|do)\s+(.+?)\s+(use|make|produce)\??$", clean_no_q)
        if en_direct_q:
            preview_intent = "kg.relations"
            subj_cand = self._strip_leading_articles(en_direct_q.group(1).strip())
            verb_cand = en_direct_q.group(2).strip()
            parsed_preview = {
                "intent": "kg.relations",
                "entity": subj_cand,
                "args": {
                    "relation": "pouziva" if verb_cand == "use" else "vyraba",
                    "target_property": "pouziva" if verb_cand == "use" else "vyraba"
                }
            }

        if preview_intent in {"kg.relations", "kg.query"}:
            target_prop = parsed_preview.get("args", {}).get("target_property") or parsed_preview.get("args", {}).get("attribute")
            asked_rel = parsed_preview.get("args", {}).get("relation", "")
            if target_prop in {"nastroj", "nastroje", "pouziva", "tools", "uses", "use"}:
                asked_rel = "pouziva"
            elif target_prop in {"vyraba", "vyrobok", "makes", "produces", "make"}:
                asked_rel = "vyraba"

            if asked_rel:
                subj_raw = parsed_preview.get("entity") or ""
                subj_clean = self._resolve_alias(subj_raw.rstrip("?.,!;:\'\"").strip())
                is_reverse = parsed_preview.get("args", {}).get("reverse", False)
                all_relations = getattr(self.kg, "relations", []) or (self.kg.get_all_relations() if hasattr(self.kg, "get_all_relations") else [])

                matched_targets = []
                for r in all_relations:
                    s = self._resolve_alias(str(r.get("source", "")).strip().lower())
                    rel = str(r.get("relation", "")).strip().lower()
                    t = self._resolve_alias(str(r.get("target", "")).strip().lower())

                    rel_match = (
                        rel == asked_rel
                        or (asked_rel in {"pouziva", "uses", "use"} and rel in {"pouziva", "uses", "use"})
                        or (asked_rel in {"vyraba", "makes", "make", "produces"} and rel in {"vyraba", "makes", "make", "produces"})
                    )

                    if is_reverse:
                        if t == subj_clean and rel_match:
                            matched_targets.append(self._get_plural_display_name(str(r.get("source", "")), is_en=is_en))
                    else:
                        if s == subj_clean and rel_match:
                            matched_targets.append(self._get_plural_display_name(str(r.get("target", "")), is_en=is_en))

                if matched_targets:
                    cleaned_t = [t for t in matched_targets if not (str(t).startswith("[") and str(t).endswith("]"))]
                    unique_targets = list(dict.fromkeys(cleaned_t if cleaned_t else matched_targets))
                    disp_subj = self._get_display_name(subj_clean, is_en=is_en)
                    if asked_rel in {"vyraba", "makes", "make"}:
                        res_msg = f"SIRIUS: {disp_subj} makes: {', '.join(unique_targets)}." if is_en else f"SIRIUS: {disp_subj} vyrába: {', '.join(unique_targets)}."
                    elif asked_rel in {"pouziva", "uses", "use"}:
                        res_msg = f"SIRIUS: {disp_subj} uses: {', '.join(unique_targets)}." if is_en else f"SIRIUS: {disp_subj} používa: {', '.join(unique_targets)}."
                    else:
                        res_msg = f"SIRIUS: {disp_subj} -[{asked_rel}]-> {', '.join(unique_targets)}."
                    self._color_log(res_msg)
                    return {"status": "OK", "entity": subj_clean, "message": res_msg, "response": res_msg, "dispatcher_result": {"action": "KG_RELATIONS", "message": res_msg}}

        # 3.3 Konverzačné informačné dopyty
        info_query_match = formation_match or re.match(
            r"^(?:chcem\s+vediet(?:\s+nieco)?\s+o|povedz\s+mi(?:\s+nieco)?\s+o|informacie\s+o|informácie\s+o|co\s+vies\s+o|čo\s+vieš\s+o|co\s+je(?:\s+to)?|čo\s+je(?:\s+to)?|co\s+su(?:\s+to)?|čo\s+sú(?:\s+to)?|kto\s+je(?:\s+to)?|tell\s+me\s+about|what\s+is|what\s+are|who\s+is)\s+(.+?)(?:\s+nieco|\s+niečo)?\??$",
            clean_no_q
        )
        if info_query_match:
            raw_target_topic = info_query_match.group(1).strip()
            topic_clean = self._canonicalize_slovak_case(raw_target_topic) if not is_en else self._strip_leading_articles(raw_target_topic)
            resolved_topic = self._resolve_alias(topic_clean)

            entity = self.kg.entities.get(resolved_topic, {})
            attrs = entity.get("attributes", {})
            if formation_match and attrs.get("formation"):
                message = f"SIRIUS: {attrs['formation']}"
                return {"status": "OK", "entity": resolved_topic, "message": message, "response": message}
            stored = attrs.get("zhrnutie")
            incomplete = (attrs.get("stav") == "obohatené_cez_envoy" and isinstance(stored, str)
                          and stored.count("(") > stored.count(")"))
            local_hit = None if incomplete else (
                self._lookup_local_entity_facts(resolved_topic, is_en=is_en)
                or self._lookup_local_entity_facts(raw_target_topic, is_en=is_en)
            )
            if local_hit and (not formation_match or re.search(
                r"pri ktorom|vzniká|vznikajú|spôsobuje|v dôsledku|forms? when|caused by|due to|occurs? when",
                local_hit, re.I,
            )):
                log5(f"[RuntimeCore] Direct local KG hit (3.3) for '{resolved_topic}' (Language: {language}). Skipping Envoy.")
                self._color_log(local_hit)
                return {"status": "OK", "entity": resolved_topic, "message": local_hit, "response": local_hit, "dispatcher_result": {"entity": resolved_topic, "message": local_hit}}

            disp_topic = self._get_display_name(resolved_topic, is_en=is_en)

            search_topic = resolved_topic
            if not is_en and len(raw_target_topic.split()) > 1 and resolved_topic == topic_clean:
                search_topic = raw_target_topic
            target_ent = self._strip_leading_articles(search_topic)
            if not is_en and search_topic == raw_target_topic:
                disp_topic = raw_target_topic[:1].upper() + raw_target_topic[1:]
            ent_name = target_ent.lower().strip()
            # ENVOY: unknown information query must wait for explicit YES/NO.
            # Never execute HTTP or write KG before approval.
            self.last_queried_entity = target_ent
            self.last_queried_raw_input = raw_target_topic
            self.last_queried_attribute = "formation" if formation_match else None
            self._awaiting_envoy_confirmation = True
            proposal_msg = (
                f"SIRIUS: I do not have verified local information about '{disp_topic}'. "
                "Do you want to check via Envoy? [YES/NO]"
                if is_en else
                f"SIRIUS: O pojme '{disp_topic}' nemám overené lokálne informácie. "
                "Chceš ho overiť cez Envoy? [ÁNO/NIE]"
            )
            self._color_log(proposal_msg)
            return {
                "status": "ENVOY_PROPOSAL",
                "entity": target_ent,
                "message": proposal_msg,
                "response": proposal_msg,
                "dispatcher_result": {
                    "action": "ENVOY_PROPOSAL",
                    "entity": target_ent,
                    "message": proposal_msg,
                },
            }

        # 4. Kde žije
        habitat_input = re.sub(r"^kde(?=(?:žije|zije|žijú|ziju)\s)", "kde ", clean_input) if not is_en else clean_input
        where_match = re.match(r"^(?:kde\s+(?:žije|zije|žijú|ziju|sa\s+vyskytuje|sa\s+vyskytujú|sa\s+vyskytuju)|where\s+does|where\s+do)\s+([^?]+?)(?:\s+live)?\??$", habitat_input)
        if where_match:
            q_hab_ent = where_match.group(1).strip().rstrip("?")
            ans, found = self._query_entity_habitat(q_hab_ent, is_en=is_en)
            if not is_en and not ans:
                target = self._resolve_alias(q_hab_ent)
                prefix = self._strip_accents(target) + " "
                choices = [
                    key for key in self.kg.entities
                    if self._strip_accents(key).startswith(prefix)
                    and self._query_entity_habitat(key)[0]
                ]
                if len(choices) == 1:
                    self._awaiting_envoy_confirmation = False
                    self._pending_habitat_choice = choices[0]
                    message = f"SIRIUS: Máš na mysli „{choices[0]}“? [ÁNO/NIE]"
                    return {"status": "pending_confirmation", "entity": choices[0],
                            "message": message, "response": message}
                if choices:
                    self._awaiting_envoy_confirmation = False
                    labels = ", ".join(sorted(choices))
                    message = f"SIRIUS: Ktorý pojem máš na mysli? Zadaj otázku s celým názvom. Možnosti: {labels}."
                    return {"status": "OK", "message": message, "response": message}
                self.last_queried_entity = target
                self.last_queried_raw_input = raw_input
                self.last_queried_attribute = "vyskyt"
                self._awaiting_envoy_confirmation = True
                message = f"SIRIUS: Nemám lokálny údaj o výskyte pojmu „{target}“. Chceš ho overiť cez Envoy? [ÁNO/NIE]"
                self._color_log(message)
                return {"status": "ENVOY_PROPOSAL", "entity": target, "message": message, "response": message}
            if found:
                res_msg = f"SIRIUS: {ans}"
                self._color_log(res_msg)
                return {"status": "OK", "entity": self._resolve_alias(q_hab_ent), "message": res_msg, "response": res_msg, "dispatcher_result": {"message": res_msg}}

        # 5. Overovanie faktu (ULTRA ROBUST FUZZY MATCH SO VSETKYMI ZATVORKAMI ODSTRANENYMI)
        has_question_indicator = "?" in raw_input or clean_input.startswith(("je ", "sú ", "su ", "is ", "are ", "ma ", "má ", "has ", "have "))
        verif_match = re.match(r"^(?:je|sú|su|is|are|má|ma|has|have)\s+(.+)\??$", clean_no_q)
        
        if verif_match and has_question_indicator:
            rest_of_query = verif_match.group(1).strip()
            query_stripped = self._strip_accents(rest_of_query)
            
            is_ma_query = clean_input.startswith(("ma ", "má ", "has ", "have "))
            all_relations = getattr(self.kg, "relations", []) or (self.kg.get_all_relations() if hasattr(self.kg, "get_all_relations") else [])
            
            found_subjekt, found_kategoria, found_rel = None, None, False
            
            for r in all_relations:
                s_raw = str(r.get("source", "")).strip()
                t_raw = str(r.get("target", "")).strip()
                rel_raw = self._strip_accents(str(r.get("relation", "")).strip().lower()).replace("[", "").replace("]", "")
                
                # Ignorujeme prazdne a negativne relacie
                if not s_raw or not t_raw or rel_raw in {"nie je", "nema", "is not", "does not have"}:
                    continue
                    
                s_clean = self._strip_accents(s_raw).lower()
                t_clean = self._strip_accents(t_raw).lower()
                
                # Vyuzivame alias mapu priamo vo vnutri kontroly
                s_alias = self._resolve_alias(s_clean)
                t_alias = self._resolve_alias(t_clean)
                
                # Hľadáme, či sa zdroj aj cieľ nachádzajú vo vete - úplne ignorujeme konkrétne slovo relácie!
                if len(s_clean) > 2 and len(t_clean) > 2:
                    if (s_clean in query_stripped or s_alias in query_stripped) and (t_clean in query_stripped or t_alias in query_stripped):
                        found_subjekt, found_kategoria, found_rel = s_raw, t_raw, True
                        break
            
            if found_rel:
                disp = self._get_display_name(found_subjekt, is_en=is_en)
                disp_kat = self._get_display_name(found_kategoria, is_en=is_en).lower()
                verb_out = ("has" if is_en else "má") if is_ma_query else ("is" if is_en else "je")
                msg = f"SIRIUS: Yes, {disp} {verb_out} {disp_kat}." if is_en else f"SIRIUS: Áno, {disp} {verb_out} {disp_kat}."
                self._color_log(msg)
                return {"status": "OK", "entity": found_subjekt, "message": msg, "response": msg, "dispatcher_result": {"message": msg}}

            subjekt = self._resolve_alias(rest_of_query.split()[0].lower()) if len(rest_of_query.split()) >= 2 else self._resolve_alias(rest_of_query.lower())
            kategoria = " ".join(rest_of_query.split()[1:]).lower() if len(rest_of_query.split()) >= 2 else ""
            disp = self._get_display_name(subjekt, is_en=is_en)

            self.last_queried_entity = subjekt
            self.last_queried_raw_input = None
            self.last_queried_attribute = kategoria
            self._awaiting_envoy_confirmation = True
            proposal_msg = (
                f"SIRIUS: Fakt, či '{disp}' má/je '{kategoria}' nemám overený. Chceš to overiť cez Envoy? [ÁNO/NIE]"
                if not is_en else
                f"SIRIUS: Fact whether '{disp}' has/is '{kategoria}' is not verified. Do you want to verify via Envoy? [YES/NO]"
            )
            self._color_log(proposal_msg)
            return {"status": "ENVOY_PROPOSAL", "entity": subjekt, "message": proposal_msg, "response": proposal_msg, "dispatcher_result": {"action": "ENVOY_PROPOSAL", "entity": subjekt, "message": proposal_msg}}

        # All sentence learning uses the confirmed path above. Never let a
        # downstream parser reinterpret input as an immediate relation write.
        if preview_intent in {"kg.relate", "kg.learn_proposal", "kg.learn_usage", "kg.learn_use_link"}:
            message = ("SIRIUS: I could not prepare a safe learning proposal." if is_en else
                       "SIRIUS: Nepodarilo sa mi pripraviť bezpečný návrh na uloženie.")
            return {"status": "NEEDS_CLARIFICATION", "message": message, "response": message}

        # 6.5 PRIAMY DETERMINISTICKÝ LOOKUP V AKTÍVNOM GRAFE PRED SPUSTENÍM WORKFLOW / ENVOY
        parsed = self.parser.parse(raw_input)
        raw_ent = self._strip_leading_articles(parsed.get("entity") or clean_no_q)
        resolved_ent = self._resolve_alias(raw_ent)

        if parsed.get("intent") in (None, "kg.query", "unknown"):
            direct_hit = self._lookup_local_entity_facts(resolved_ent, is_en=is_en) or self._lookup_local_entity_facts(raw_ent, is_en=is_en)
            if direct_hit:
                log5(f"[RuntimeCore] Direct local KG hit for '{resolved_ent}' (Language: {language}). Skipping Envoy.")
                self._color_log(direct_hit)
                return {"status": "OK", "entity": resolved_ent, "message": direct_hit, "response": direct_hit, "dispatcher_result": {"action": "KG_QUERY", "entity": resolved_ent, "message": direct_hit}}

        # 7. Workflow fallback
        wf_payload = {
            "intent": parsed.get("intent"),
            "entity": resolved_ent,
            "source": parsed.get("source") or parsed.get("args", {}).get("source") or resolved_ent,
            "relation": parsed.get("relation") or parsed.get("args", {}).get("relation"),
            "target": parsed.get("target") or parsed.get("args", {}).get("target"),
            "targets": parsed.get("targets") or parsed.get("args", {}).get("targets"),
            "language": language,
            "raw_input": raw_input,
        }
        if parsed.get("args") and isinstance(parsed["args"], dict):
            wf_payload.update(parsed["args"])

        result = self.workflow.execute(wf_payload)
        if isinstance(result, dict):
            res_msg = result.get("message", "") or result.get("response", "")
            lower_msg = res_msg.lower()

            is_envoy_proposal = (
                result.get("action") == "ENVOY_CONFIRM"
                or result.get("status") == "pending_confirmation"
                or any(m in lower_msg for m in ["envoy", "overiť cez envoy", "overit cez envoy", "[áno/nie]", "[ano/nie]", "[yes/no]"])
            )

            if is_envoy_proposal:
                self.last_queried_entity = result.get("entity") or resolved_ent
                self.last_queried_raw_input = raw_input
                self.last_queried_attribute = result.get("relation") or parsed.get("args", {}).get("relation")
                self._awaiting_envoy_confirmation = True

            if "entity" not in result and resolved_ent:
                result["entity"] = resolved_ent

            self._color_log(res_msg)
        return result

    def autosave_kg(self, filename: str = None, target_kg: KnowledgeGraph = None):
        try:
            from .kg_export_import_5 import KGExportImport5
            kg_to_save = target_kg if target_kg is not None else self.kg
            if filename:
                target_fn = filename if os.path.isabs(filename) else os.path.join(self.base_dir, filename)
            else:
                target_fn = self.en_file if kg_to_save is self.kg_en else self.sk_file

            ent_count = len(getattr(kg_to_save, "entities", {}) or {})
            rel_count = len(getattr(kg_to_save, "relations", []) or [])
            if os.path.exists(target_fn) and os.path.getsize(target_fn) > 20480 and (ent_count + rel_count) < 5:
                log5(f"[RuntimeCore] [SAFETY GUARD] Blocked overwriting {os.path.basename(target_fn)} ({os.path.getsize(target_fn)} B) with near-empty graph ({ent_count} entities)!")
                return

            KGExportImport5(kg_to_save).export_to_file(target_fn)
            log5(f"[RuntimeCore] AUTOSAVE completed → {os.path.basename(target_fn)}")
        except Exception as e:
            log5(f"[RuntimeCore] AUTOSAVE ERROR: {e}")

    def shutdown(self):
        self.autosave_kg(self.sk_file, target_kg=self.kg_sk)
        self.autosave_kg(self.en_file, target_kg=self.kg_en)
        SystemHooks5.on_shutdown(self)
        log5("[RuntimeCore] Shutdown complete.")
