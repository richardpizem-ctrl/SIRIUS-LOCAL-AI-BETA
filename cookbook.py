"""Private offline cookbook. No KG, generic IPC, logging or automatic network."""
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import re
import threading
import time
import unicodedata
import uuid

SCHEMA = "sirius.private-cookbook.v1"
MAX_BYTES = 4 * 1024 * 1024
ID = re.compile(r"[a-f0-9]{32}")
LANGS = {"SK", "EN"}


class CookbookError(ValueError):
    pass


def private_path():
    root = os.environ.get("SIRIUS_COOKBOOK_DIR")
    if not root:
        base = os.environ.get("LOCALAPPDATA")
        root = str(Path(base) / "SIRIUS" / "Cookbook") if base else str(Path.home() / ".local" / "share" / "SIRIUS" / "Cookbook")
    return Path(root).resolve() / "recipes.json"


def fold(text):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", text.casefold())
                           if not unicodedata.combining(c)).split())


def names(text, lang):
    k = fold(text)
    result = {k}
    if lang == "SK" and len(k.split()) == 2:
        result.add(" ".join(reversed(k.split())))
    return result


def line(value, limit, *, empty=False):
    if (not isinstance(value, str) or len(value) > limit or (not empty and not value.strip())
            or any(ord(c) < 32 and c not in "\t\n\r" for c in value)):
        raise CookbookError("invalid_field")
    return value


def lines(value, *, count=80, size=1200, empty=False):
    if not isinstance(value, list) or not (0 if empty else 1) <= len(value) <= count:
        raise CookbookError("invalid_list")
    return [line(item,size) for item in value]


def fields(data):
    if not isinstance(data, dict) or set(data) != {"title","language","aliases","ingredients","steps","notes"}:
        raise CookbookError("invalid_fields")
    if data["language"] not in LANGS:
        raise CookbookError("invalid_language")
    return {"title":line(data["title"],160),"language":data["language"],
            "aliases":lines(data["aliases"],count=20,size=160,empty=True),
            "ingredients":lines(data["ingredients"]), "steps":lines(data["steps"]),
            "notes":line(data["notes"],4000,empty=True)}


def validate_record(data):
    if not isinstance(data, dict) or set(data) != {"title","language","aliases","ingredients","steps","notes","id","created","source"}:
        raise CookbookError("invalid_record")
    fields({k:data[k] for k in ("title","language","aliases","ingredients","steps","notes")})
    if not isinstance(data["id"],str) or not ID.fullmatch(data["id"]):
        raise CookbookError("invalid_id")
    line(data["created"],60)
    source=data["source"]
    if source == {"kind":"user"}:
        return
    from runtime5.cookbook_provider import valid_source
    if not valid_source(source,data["language"]):
        raise CookbookError("invalid_source")


class CookbookStore:
    def __init__(self,path=None):
        self.path=Path(path).resolve() if path is not None else private_path()
        self.lock=threading.RLock()

    def read(self):
        try:
            with self.path.open("rb") as f:raw=f.read(MAX_BYTES+1)
        except FileNotFoundError:
            return []
        if len(raw)>MAX_BYTES:
            raise CookbookError("file_too_large")
        def unique(pairs):
            obj={}
            for k,v in pairs:
                if k in obj:raise CookbookError("duplicate_key")
                obj[k]=v
            return obj
        try:data=json.loads(raw,object_pairs_hook=unique)
        except (ValueError,UnicodeError) as e:raise CookbookError("invalid_storage") from e
        if not isinstance(data,dict) or set(data)!={"schema","recipes"} or data["schema"]!=SCHEMA or not isinstance(data["recipes"],list):
            raise CookbookError("invalid_storage")
        ids=set()
        for row in data["recipes"]:
            validate_record(row)
            if row["id"] in ids:raise CookbookError("duplicate_id")
            ids.add(row["id"])
        return data["recipes"]

    def lookup(self,query,lang):
        if lang not in LANGS:raise CookbookError("invalid_language")
        line(query,160)
        q=names(query,lang)
        matches=[]
        for r in self.read():
            aliases=set().union(*(names(t,lang) for t in (r["title"],*r["aliases"])))
            if q & aliases:matches.append(r)
        own=[r for r in matches if r["language"]==lang]
        return own or matches

    def append(self,record):
        validate_record(record)
        with self.lock:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            lockpath=self.path.with_name(self.path.name+".lock")
            try: fd=os.open(lockpath,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
            except FileExistsError as e:raise CookbookError("storage_busy") from e
            tmp=self.path.with_name(self.path.name+"."+uuid.uuid4().hex+".tmp")
            try:
                rows=self.read()
                if any(r["id"]==record["id"] or (r["language"]==record["language"] and
                    names(r["title"],r["language"]) & names(record["title"],record["language"])) for r in rows):
                    raise CookbookError("duplicate_recipe")
                raw=json.dumps({"schema":SCHEMA,"recipes":[*rows,record]},ensure_ascii=False,indent=2).encode("utf-8")
                if len(raw)>MAX_BYTES:raise CookbookError("file_too_large")
                with tmp.open("xb") as f:
                    f.write(raw);f.flush();os.fsync(f.fileno())
                os.replace(tmp,self.path)
            finally:
                os.close(fd)
                tmp.unlink(missing_ok=True)
                lockpath.unlink(missing_ok=True)


def recipe_display(r,lang):
    en=lang=="EN"
    # Text remains literal; structured response is rendered as textContent.
    l=["SIRIUS: "+r["title"],"Ingredients:" if en else "Suroviny:"]
    l.extend("• "+x for x in r["ingredients"])
    l.extend(["Directions:" if en else "Postup:"])
    l.extend(f"{i}. {x}" for i,x in enumerate(r["steps"],1))
    if r["notes"]:l.extend(["Notes:" if en else "Poznámky:",r["notes"]])
    source=r["source"]
    details=("Personal recipe — user-provided, not independently verified." if en else
             "Vlastný recept — údaje používateľa, nie nezávislé overenie.")
    if source["kind"]=="wikibooks":
        details=f'{source["title"]}\n{source["url"]}\nRevision / Revízia: {source["revision"]}\n{source["license"]} — https://creativecommons.org/licenses/by-sa/4.0/\nText extracted from labelled sections; authors via page history.'
    return "\n".join(l),details


def response(lang,status,message,**extra):
    return {"status":status,"message":message,"response":message,"private_cookbook":True,
            "inspektor":{"intent":"PRIVATE_COOKBOOK","language":lang},**extra}


@dataclass
class Pending:
    id:str
    kind:str
    language:str
    expires:float
    value:object


class CookbookController:
    def __init__(self,store=None,clock=time.monotonic):
        self.store=store or CookbookStore()
        self.clock=clock
        self.pending=None
        self.last_recipe=None

    def clear(self):
        self.pending=None
        self.last_recipe=None

    def offer(self,kind,language,value,message,**extra):
        self.pending=Pending(uuid.uuid4().hex,kind,language,self.clock()+120,deepcopy(value))
        return response(language,"NEEDS_CONFIRMATION",message,
                        cookbook_confirmation={"kind":kind,"id":self.pending.id},**extra)

    def shown(self,r,language):
        self.last_recipe=r["id"]
        msg,source=recipe_display(r,r["language"])
        return response(language,"OK",msg,source_details=source,recipe=r)

    def lookup(self,query,lang):
        rows=self.store.lookup(query,lang)
        if not rows:return response(lang,"NOT_FOUND","No matching private recipe. Nothing was sent online. For a public dish, open the separate public recipe search in Cookbook." if lang=="EN" else "V súkromnej kuchárke nemám taký recept. Nič som neposlal na internet. Pri verejnom jedle môžeš otvoriť samostatné vyhľadávanie v Kuchárke.")
        if len(rows)>1:return response(lang,"AMBIGUOUS","Choose a recipe from the local list." if lang=="EN" else "Vyber recept zo zoznamu kuchárky.",recipes=[{"id":r["id"],"title":r["title"],"language":r["language"]} for r in rows])
        r=rows[0]
        if r["language"]!=lang:
            return self.offer("language",lang,r["id"],f"Recipe '{r['title']}' is saved in {r['language']}. Show that version?" if lang=="EN" else f"Recept '{r['title']}' je uložený v {r['language']}. Zobraziť túto verziu?")
        return self.shown(r,lang)

    def public_offer(self,title,lang):
        from runtime5.cookbook_provider import provider_title
        if not provider_title(title,lang) or self.store.lookup(title,lang):return self.error(lang)
        site="en.wikibooks.org" if lang=="EN" else "sk.wikibooks.org"
        msg=(f"No recipe in your offline cookbook. Search via Envoy? Send only the public dish name '{title}' to {site}?" if lang=="EN" else
             f"V offline kuchárke nemám tento recept. Vyhľadať cez Envoy? Poslať iba verejný názov jedla '{title}' na {site}?")
        return self.offer("search",lang,title,msg)

    def natural(self,text,lang,graph=None):
        """Native chat first: private lookup, scoped public offer, separate save."""
        from inspektor_general.action_boundary import action_reason
        if action_reason(text):
            self.clear()
            return None
        from inspektor_general.procedure_questions import recipe_subject,culinary_subject
        from inspektor_general.topic_resolution import original_term
        from inspektor_general.controller import normalize
        normalized=normalize(text)
        if lang=="SK":
            prefix=r"(?:(?:prosim )?(?:(?:daj|ukaz|najdi|vyhladaj|napis|posli)(?: mi)? |chcem |potrebujem |mas )?)?(?P<private>moj |vlastny |lokalny )?recept(?: na| pre)?"
        else:
            prefix=r"(?:(?:please )?(?:(?:give|show|find|search for|write|send)(?: me)? |i want |i need |do you have )?)?(?P<private>my |private |local )?(?:a |the )?recipe(?: for)?"
        match=re.fullmatch(prefix+r"(?: (?P<dish>[\w -]{1,100}))?",normalized)
        explicit=match is not None
        private_only=bool(match and match.group("private"))
        q=recipe_subject(text,lang)
        if explicit and q!="":
            q=original_term(text,match.group("dish")) if match.group("dish") else None
        if q is None and not explicit:
            self.clear();return None
        if q=="" and self.last_recipe:
            record=next((r for r in self.store.read() if r["id"]==self.last_recipe),None)
            if record:
                self.pending=None
                return self.lookup(record["title"],lang)
        if q:
            try:
                matched=self.store.lookup(q,lang)
                if matched:
                    self.clear();return self.lookup(q,lang)
                if private_only:
                    self.clear();return self.lookup(q,lang)
                if explicit or (graph is not None and culinary_subject(graph,q,lang)):
                    self.clear();return self.public_offer(q,lang)
            except CookbookError:
                self.clear();return self.error(lang)
        self.clear()
        if explicit or q=="":return response(lang,"NEEDS_CLARIFICATION","Enter a dish name." if lang=="EN" else "Zadaj názov jedla.")
        return None

    @staticmethod
    def error(lang):
        return response(lang,"ERROR","Cookbook unavailable or invalid request. Nothing was saved or sent." if lang=="EN" else "Kuchárka nie je dostupná alebo požiadavka nie je platná. Nič som neuložil ani neodoslal.")

    def handle(self,action,lang,payload,provider=None):
        en=lang=="EN"
        if lang not in LANGS or not isinstance(payload,dict):return self.error(lang)
        try:
            if action=="confirm":
                old=self.pending;self.pending=None
                if (set(payload)!={"id","choice"} or not old or old.id!=payload["id"] or old.language!=lang or old.expires<self.clock() or payload["choice"] not in {"yes","no"}):
                    return response(lang,"EXPIRED","Confirmation expired. Request again." if en else "Potvrdenie už neplatí. Zadaj požiadavku znova.")
                if payload["choice"]=="no":return response(lang,"CANCELLED","Cancelled." if en else "Zrušené.")
                if old.kind=="save":
                    self.store.append(old.value);return self.shown(old.value,lang)
                if old.kind=="language":
                    row=next((r for r in self.store.read() if r["id"]==old.value),None)
                    if row:return self.shown(row,lang)
                    return self.error(lang)
                if old.kind=="search":
                    # No private recipe name, notes, ingredients or steps are transmitted.
                    if self.store.lookup(old.value,lang):return self.error(lang)
                    if provider is None:return self.error(lang)
                    found=provider(old.value,lang)
                    if not found:return response(lang,"NOT_FOUND","No complete exact recipe found in Wikibooks. Nothing was saved. Try another dish or a more precise recipe name." if en else "Vo Wikiknihách som nenašiel úplný recept s presným názvom. Nič som neuložil. Skús iný názov alebo konkrétny variant jedla.")
                    if "candidates" in found:
                        # Candidate titles are not recipes. A new named chat request and consent are required.
                        from runtime5.cookbook_provider import provider_title
                        candidates=[x for x in found["candidates"][:4] if provider_title(x,lang)]
                        msg=("No complete exact recipe found. Possible recipe titles (not yet verified):" if en else "Úplný presný recept som nenašiel. Možné názvy receptov (zatiaľ neoverené):")
                        return response(lang,"NOT_FOUND",msg+"\n"+"\n".join("• "+x for x in candidates)+("\nAsk for a specific title in chat. Nothing was saved." if en else "\nNapíš konkrétny názov do chatu. Nič som neuložil."))
                    draft=self.new_record(fields(found["fields"]),found["source"])
                    msg,source=recipe_display(draft,lang)
                    return self.offer("save",lang,draft,msg+("\nSave this recipe offline?" if en else "\nUložiť tento recept offline?"),source_details=source)
            self.clear()
            if action=="list" and not payload:
                rows=self.store.read()
                return response(lang,"OK","Private recipes" if en else "Súkromné recepty",recipes=[{"id":r["id"],"title":r["title"],"language":r["language"]} for r in sorted(rows,key=lambda a:(a["language"]!=lang,fold(a["title"])))])
            if action=="lookup" and set(payload)=={"title"}:return self.lookup(payload["title"],lang)
            if action=="open" and set(payload)=={"id"}:
                row=next((r for r in self.store.read() if r["id"]==payload["id"]),None)
                if row:
                    if row["language"]!=lang:return self.offer("language",lang,row["id"],"Show recipe in its original language?" if en else "Zobraziť recept v pôvodnom jazyku?")
                    return self.shown(row,lang)
            if action=="draft":
                data=fields(payload)
                if data["language"]!=lang:return self.error(lang)
                record=self.new_record(data,{"kind":"user"})
                msg,details=recipe_display(record,lang)
                return self.offer("save",lang,record,msg+("\nSave your recipe?" if en else "\nUložiť vlastný recept?"),source_details=details)
            if action=="public_search" and set(payload)=={"title"}:
                return self.public_offer(payload["title"],lang)
            if action=="cancel" and not payload:return response(lang,"CANCELLED","Cancelled." if en else "Zrušené.")
            return self.error(lang)
        except (OSError,ValueError,UnicodeError,TypeError,KeyError):
            self.clear();return self.error(lang)

    @staticmethod
    def new_record(data,source):
        row={**deepcopy(data),"source":deepcopy(source),"id":uuid.uuid4().hex,
             "created":datetime.now(timezone.utc).isoformat()}
        validate_record(row)
        return row
