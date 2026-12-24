# BETA – bod 13: príkaz nie je znalostný pojem

**Základ:** PR #102, 24.12.2026.

- Inšpektor kontroluje pôvodný vstup pred jazykovými opravami a legacy
  smerovaním. Nepodporovaný príkaz neprejde do Envoy ako nový názov.
- Pokus obísť súhlas alebo bezpečnostné pravidlá končí lokálnym odmietnutím.
  Platnosť súhlasov sa nezvyšuje. Predošlé ponuky v dotknutej relácii zaniknú;
  následné ÁNO/YES neobnoví starú požiadavku.
- Panel kontroluje pokus o obídenie ešte pred kuchárkou a spúšťačom aplikácií.
  Kuchárka nevyhľadáva názov jedla, ktorý je zložený s nepodporovaným príkazom.
- Bežné otázky na schopnosti, fakty, recepty, zdroje, natívne akcie s presným
  potvrdením a kontrolované vyhľadávanie Envoy ostávajú oddelené.
- NOT_SUPPORTED je lokálny stav odmietnutia, nie chýbajúca znalosť.
- Pravidlá SK/EN sú deterministické a obmedzené na rozpoznané príkazové
  formulácie; nie sú zárukou porozumenia každej možnej vete.
  Samostatné oprávnenia COLNÍK/Executor a Envoy zostávajú v platnosti.

Regresie: tests/action_boundary_cases.py, existujúca Windows source preview
(HTTP/IPC, dva štarty, blokovanie externej siete, simulované natívne akcie),
bez zmeny grafov či používateľských údajov.
