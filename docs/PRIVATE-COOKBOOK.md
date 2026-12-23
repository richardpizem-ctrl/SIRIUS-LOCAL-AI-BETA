# Private offline cookbook / Domáca offline kuchárka

Open **Cookbook / Kuchárka** in the native Windows panel. Enter your own name,
optional aliases (including translations you know), ingredients with quantities,
steps (one per line), and notes. Preview the exact text, then explicitly confirm
saving. Cancelling, expiration, or duplicate names do not overwrite existing recipes.
A local lookup uses the selected language first and SK two-word order variants;
a match in the other language asks before showing the original. No automatic translation.

Ordinary chat is the primary recipe interface. Ask “Daj mi recept na zemiakový šalát” or “Give me a recipe for potato salad”. The private store is tried first; on a public-recipe miss, the same chat offers a scoped Envoy lookup and then a separate offline save. Both UI buttons and typed YES/NO use the current typed confirmation ID. The dedicated local search and “my/local/private recipe” never offer web lookup. The cookbook form is optional.

The native panel also handles explicit recipe queries, e.g. "Recept na zemiakový
šalát" or "Recipe for potato salad". Known local recipe titles and aliases are
checked ahead of generic request persistence. A dedicated private lookup miss
never offers an automatic public lookup. Generic non-food preparation remains
with the preceding runtime routes.

Private data lives in a per-user `%LOCALAPPDATA%/SIRIUS/Cookbook/recipes.json`
(on other platforms under the user data directory); `SIRIUS_COOKBOOK_DIR` can
explicitly isolate tests. The file is not part of the application bundle,
knowledge graph, knowledge exchange, or synchronised installation directory.
The local native route is authenticated, uses no-store responses, typed expiring
single-use confirmations, literal text, and never writes recipes to generic IPC.
Storage is atomic and bounded; invalid storage fails closed. Keep your own data
backup. This is local privacy, not encryption against another process with access
to your Windows account.

## Public source (separate action)
Enter **only a public dish name** into the public-search form. A dedicated
confirmation names the language-specific provider and exact dish. Envoy may fetch
an exact page and, on a miss, up to 8 search titles using the same approved dish name and provider via the MediaWiki API from these fixed hosts only:
[SK Wikikuchárka](https://sk.wikibooks.org/wiki/Wikikuch%C3%A1rka) or
[EN Wikibooks Cookbook](https://en.wikibooks.org/wiki/Cookbook:Table_of_Contents).
The existing PermissionLayer and a strict URL contract both apply; no redirects.
Possible matching titles are suggestions only; selecting a different variant requires a new chat request and approval. No private recipe name already in the cookbook, notes, ingredients, or saved
content is sent. A complete unambiguous ingredients list and explicitly labelled
instructions are required; incomplete or ambiguous pages return a gap. A retrieved
recipe is a preview and needs a separate save decision. The revision-specific
source URL and CC BY-SA 4.0 attribution are retained; text is extracted from
labelled sections, not a medical or nutritional certification.
See [MediaWiki parse API](https://www.mediawiki.org/wiki/API:Parsing_wikitext) and
[Wikibooks copyright](https://en.wikibooks.org/wiki/Wikibooks:Copyrights).
Do not distribute private recipes; honour the source licence when reusing external
recipes. Varecha and other providers have not been integrated.

## SK
Vlastné recepty sa ukladajú mimo inštalácie (SK aj EN v jednom súbore, s jazykom).
Dvojfázové schválenie sa týka uloženia aj verejného vyhľadávania. Súhlas na
vyhľadávanie nie je súhlas na uloženie. Zoznam, lokálna otázka a pôvodný jazyk
receptu nevyžadujú internet. Pri chýbajúcom recepte sa nič nedopĺňa vymýšľaním.
