"""Scoped Wikibooks cookbook source adapter, only after explicit public lookup consent.

Reads one exact recipe page, with no redirects, scripts, images, or arbitrary URLs.
Incomplete/multi-recipe pages are not treated as full recipes. Preserve attribution.
"""
import json
import re
import unicodedata
from urllib.parse import quote, urlencode, urlsplit, parse_qs

PROVIDERS={"SK":("sk.wikibooks.org","Wikikuchárka/"),
           "EN":("en.wikibooks.org","Cookbook:")}
LICENSE="CC BY-SA 4.0"
MAX_RESPONSE=700_000


def provider_title(dish,lang):
    if (lang not in PROVIDERS or not isinstance(dish,str) or not 1<=len(dish)<=100
            or not re.fullmatch(r"[\w][\w -]*",dish,re.UNICODE)
            or not any(c.isalpha() for c in dish)):
        return None
    dish=" ".join(dish.split())
    return PROVIDERS[lang][1]+(dish.title() if lang=="EN" else dish[:1].upper()+dish[1:])


def provider_url(dish,lang):
    title=provider_title(dish,lang)
    if not title:return None
    return "https://"+PROVIDERS[lang][0]+"/w/api.php?"+urlencode({"action":"parse","page":title,"prop":"text|revid","format":"json","formatversion":"2"})


def search_url(dish,lang):
    if not provider_title(dish,lang):return None
    dish=" ".join(dish.split())
    return "https://"+PROVIDERS[lang][0]+"/w/api.php?"+urlencode({"action":"query","list":"search","srsearch":dish,"srnamespace":"0" if lang=="SK" else "102","srlimit":"8","format":"json","formatversion":"2"})


def allowed_provider_url(url):
    try:
        p=urlsplit(url)
        lang=next((k for k,(host,_) in PROVIDERS.items() if p.netloc==host),None)
        if p.scheme!="https" or not lang or p.path!="/w/api.php" or p.fragment:return False
        q=parse_qs(p.query,strict_parsing=True)
        if any(len(v)!=1 for v in q.values()):return False
        if q.get("action")==["query"]:
            return set(q)=={"action","list","srsearch","srnamespace","srlimit","format","formatversion"} and search_url(q["srsearch"][0],lang)==url
        if set(q)!={"action","page","prop","format","formatversion"}:return False
        prefix=PROVIDERS[lang][1]; title=q["page"][0]
        if not title.startswith(prefix):return False
        return provider_url(title[len(prefix):],lang)==url
    except (ValueError,TypeError,AttributeError):return False


def source_for(title,revision,lang):
    host,prefix=PROVIDERS[lang]
    if not isinstance(title,str) or not title.startswith(prefix) or type(revision) is not int or revision<=0:return None
    return {"kind":"wikibooks","title":title,"url":f"https://{host}/w/index.php?oldid={revision}",
            "revision":revision,"license":LICENSE}


def valid_source(source,lang):
    if lang not in PROVIDERS or not isinstance(source,dict):return False
    expected=source_for(source.get("title"),source.get("revision"),lang)
    return expected is not None and source==expected


def extract_recipe(html,language):
    from bs4 import BeautifulSoup
    if not isinstance(html,str) or not 1<=len(html)<=300_000:return None
    # Detect malformed/truncated lists instead of allowing soup to auto-close them.
    for tag in ("ul","ol"):
        if len(re.findall(rf"<{tag}\b[^>]*>",html,re.I))!=len(re.findall(rf"</{tag}\s*>",html,re.I)):return None
    soup=BeautifulSoup(html,"html.parser")
    for tag in soup.select("sup, .mw-editsection, script, style, table, figure, .navbox"):tag.decompose()
    if re.search(r"\b(?:fair use|non-free content|copyrighted material|nevoľný obsah)\b",soup.get_text(" ",strip=True),re.I):return None
    names=("ingredients",{"procedure","directions","instructions","method","preparation"}) if language=="EN" else ({"suroviny","ingrediencie","prísady"},{"postup","príprava","postup prípravy"})
    ingredient_names={names[0]} if isinstance(names[0],str) else names[0]
    headings=soup.find_all(re.compile(r"h[2-6]"))
    def label(h):return " ".join(h.get_text(" ",strip=True).casefold().split()).rstrip(":")
    ingredients=[h for h in headings if label(h) in ingredient_names]
    steps=[h for h in headings if label(h) in names[1]]
    if len(ingredients)!=1 or len(steps)!=1 or headings.index(ingredients[0])>=headings.index(steps[0]):return None
    def section(head):
        anchor=head.parent if "mw-heading" in head.parent.get("class",[]) else head
        nodes=[]
        for n in anchor.find_next_siblings():
            if n.name in ("h2","h3","h4","h5","h6") or "mw-heading" in n.get("class",[]):break
            if n.name in ("p","ul","ol"):nodes.append(n)
            elif n.get_text(" ",strip=True):return None
        return nodes
    ing=section(ingredients[0]);pro=section(steps[0])
    if not ing or not pro or len(ing)!=1 or ing[0].name!="ul":return None
    def flat_list(tag):
        direct=tag.find_all("li",recursive=False)
        if len(direct)!=len(tag.find_all("li")):return []
        return [i.get_text(" ",strip=True) for i in direct]
    ingredients=flat_list(ing[0])
    directions=[]
    for node in pro:
        if node.name=="ol":directions.extend(flat_list(node))
        elif node.name=="p":
            value=node.get_text(" ",strip=True)
            if not re.search(r"[.!?]$",value):return None
            directions.append(value)
        else:return None
    if not 1<=len(ingredients)<=50 or not 1<=len(directions)<=50:return None
    if any(not x or len(x)>1200 or re.search(r"\.{2,}|…|\[(?:citation needed|doplniť)\]",x,re.I)
           for x in ingredients+directions):return None
    return {"ingredients":ingredients,"steps":directions}


def fetch_recipe(dish,lang,permission,*,approved=False,get=None):
    if approved is not True:return None
    url=provider_url(dish,lang)
    if not url or not allowed_provider_url(url):return None
    if get is None:
        import requests
        get=requests.get
    try:
        verdict=permission.check_url(url,user_approved=True)
        if (verdict.get("allowed") if isinstance(verdict,dict) else getattr(verdict,"allowed",False)) is not True:return None
        with get(url,headers={"User-Agent":"SiriusLocalAI/6.x (offline cookbook, consented lookup)"},timeout=(4,8),allow_redirects=False,stream=True) as response:
            if response.status_code!=200:return None
            raw=bytearray()
            for chunk in response.iter_content(chunk_size=8192):
                raw.extend(chunk)
                if len(raw)>MAX_RESPONSE:return None
            page=json.loads(raw).get("parse",{})
        title=page.get("title")
        if not isinstance(title,str) or title.casefold()!=provider_title(dish,lang).casefold():return None
        source=source_for(title,page.get("revid"),lang)
        if not source:return None
        recipe=extract_recipe(page.get("text"),lang)
        if not recipe:return None
        prefix=PROVIDERS[lang][1]
        return {"fields":{"title":title[len(prefix):],"language":lang,"aliases":[],
                          "ingredients":recipe["ingredients"],"steps":recipe["steps"],"notes":""},"source":source}
    except Exception:
        return None


def candidate_titles(dish,lang,permission,*,approved=False,get=None):
    """Search the same approved language/provider for titles only, never fetch a variant silently."""
    if approved is not True:return []
    url=search_url(dish,lang)
    if not url or not allowed_provider_url(url):return []
    if get is None:
        import requests
        get=requests.get
    def terms(value):
        return set(re.findall(r"\w+","".join(c for c in unicodedata.normalize("NFKD",value.casefold()) if not unicodedata.combining(c))))
    try:
        verdict=permission.check_url(url,user_approved=True)
        if (verdict.get("allowed") if isinstance(verdict,dict) else getattr(verdict,"allowed",False)) is not True:return []
        with get(url,headers={"User-Agent":"SiriusLocalAI/6.x (offline cookbook, consented lookup)"},timeout=(4,8),allow_redirects=False,stream=True) as resp:
            if resp.status_code!=200:return []
            raw=bytearray()
            for chunk in resp.iter_content(chunk_size=8192):
                raw.extend(chunk)
                if len(raw)>MAX_RESPONSE:return []
            rows=json.loads(raw).get("query",{}).get("search",[])
        result=[]; prefix=PROVIDERS[lang][1]; requested=terms(dish)
        for row in rows[:8]:
            title=row.get("title","")
            if not isinstance(title,str) or not title.startswith(prefix):continue
            name=title[len(prefix):]
            if not provider_title(name,lang) or not requested.issubset(terms(name)) or name.casefold()==dish.casefold():continue
            if name not in result:result.append(name)
        return result[:4]
    except Exception:return []


def lookup_recipe(dish,lang,permission,*,approved=False,get=None):
    found=fetch_recipe(dish,lang,permission,approved=approved,get=get)
    if found:return found
    candidates=candidate_titles(dish,lang,permission,approved=approved,get=get)
    return {"candidates":candidates} if candidates else None
