> **Historical v6.2.0 reference.** For current v6.3.0 functionality and packaging, see [documentation](DOCS.md) and [release notes](docs/RELEASE-v6.3.0.md).

## BETA v6.2.0 release context — 2026-11-27

DELTA-MEDIC is available from the desktop menu as a separate offline demo catalogue. Its sample-data score interface does not provide clinical decisions or treatment recommendations. v6.2.0 release verification covered the general desktop launch and SK/EN knowledge responses, not a new end-to-end clinical or catalogue-editing test. The older v1.3.1 catalogue evidence below remains historical.

[Current documentation](DOCS.md) · [Release notes](RELEASE_NOTES.md)

## Historical reference — earlier releases and designs

The material below retains its original version and evidence scope. Where it differs from v6.2.0 installation, paths or verification, use the current sections and linked guides above.

# DELTA-MEDIC in the BETA v6.1.0 Windows Preview

Open the demo from the [Windows installation](INSTALLATION.md). It uses sample records and its own local catalogue. The score displayed by the demo does not provide clinical decisions or treatment recommendations.

## DELTA-MEDIC v1.3.1 guide

# DELTA-MEDIC v1.3.1

**Offline demo in SIRIUS LOCAL AI BETA v6.1.0**

Open **DELTA-MEDIC (demo)** from the BETA menu. The panel includes five Slovak and four English sample records. English titles include Slovak translations in parentheses.

## Build your own catalogue

- Search by title or description, or filter by category.
- Use **Pridať uzol** or **Add Node** to add your own record. You can also edit or delete the sample records.
- Changes are stored locally in the panel’s browser storage.

## Import and export JSON

Use **Export JSON** to back up or share a catalogue. **Import replaces the entire catalogue for the selected language**, so export your existing records first if you want to keep them.

| Language | Filename for import |
| --- | --- |
| Slovak | `autosave_kg_delta.json` |
| English | `autosave_kg_en_delta.json` |

## Demo scope

Use DELTA-MEDIC for terminology, study notes, or fictional records. The demo displays the score stored in each record and shows links to related records. Patient charts and visit history are planned for **DELTA2 MEDIC**.

## Windows verification

The installed Windows Preview opened DELTA-MEDIC from the BETA menu and displayed all five Slovak and four English sample records.

