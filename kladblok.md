# Kladblok

Tijdelijke stukjes code en tekst om te kopiëren naar de werkomgeving.
Klik op een codeblok en gebruik het kopieer-icoon rechtsboven in het blok.

> **Let op: deze repository is openbaar, en alles blijft zichtbaar in de geschiedenis.**
> Hier komen nooit interne namen, servers, accounts, item-ID's, wachtwoorden of data.
> Waarden zoals `[PORTAL]` vul je zelf in de werkomgeving in.

---

## Copilot – vaste aanvulling op de aangepaste instructies

```text
Gebruik altijd arcpy.server.UploadServiceDefinition (Service, nooit Server). Gebruik de kaartnaam die ik opgeef, niet zelf verzinnen. Sharing draft via m.getWebLayerSharingDraft, niet CreateSharingDraft. Geef bij elke nieuwe notebookcel ook een korte markdown-uitleg in een apart blok erboven: titel + max 3 regels (wat doet de cel, leest of schrijft, wanneer UITVOEREN=True).
```

## Instellingenbestand (vul de waarden tussen [ ] zelf in)

```json
{
  "omgeving": "[OMGEVING]",
  "portal_host": "[PORTAL-HOSTNAAM]",
  "account": "[PUBLICATIE-ACCOUNT]",
  "naam": "[TITEL VAN HET ITEM]",
  "kaart": "Map",
  "server": "https://[PORTAL-HOSTNAAM]/[SERVERPAD]",
  "servermap": "[SERVERMAP]",
  "portalmap": "[PORTALMAP]",
  "samenvatting": "[KORTE OMSCHRIJVING]",
  "tags": "[TAGS]",
  "item_id": "[LEEG BIJ NIEUW, ANDERS HET ITEM-ID]",
  "tabellen": {"[NAAM VAN TABEL IN DE KAART]": ""}
}
```
