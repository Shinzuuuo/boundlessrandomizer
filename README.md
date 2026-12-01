# Boundless Black 2 Randomizer

Randomizer für **Pokémon Boundless Black 2 v1.0.4 und v1.0.6** (Black-2-Hack mit Pokémon aus Gen 1–9).
Der normale Universal Pokémon Randomizer kommt mit der erweiterten Pokémon-Tabelle des Hacks
nicht klar – dieses Tool ist genau auf den Hack zugeschnitten.

## Download & Start

1. Unter **Releases** die Datei für dein System herunterladen
   (`BB2-Randomizer-Windows.exe` oder `…-Linux`). Nichts installieren nötig.
2. Starten → Fenster öffnet sich.
   *Windows kann beim ersten Start „Der Computer wurde geschützt“ anzeigen
   (unsigniertes Programm) → „Weitere Informationen“ → „Trotzdem ausführen“.*
3. **ROM** auswählen: deine fertig gepatchte Boundless-Black-2-ROM, **v1.0.4**
   (MD5 `fec7284494e3671fc0a04f5a52f40367`) oder **v1.0.6** (MD5 `a8d6e92d742298a744979d8e07e72dca`).
   Gleicher Settings-Code ergibt auf beiden Versionen dieselben Pokémon.
4. Optionen setzen, **Randomisieren** klicken, Speicherort wählen.
   Heraus kommen die neue `.nds` und eine `_Log.txt` (Spoiler: wer wird wozu).

Die Original-ROM wird nie verändert.

## Optionen

| Option | Bedeutung |
|---|---|
| **Randomize-Grad** | **Leicht**: ähnlich starke Pokémon (Basiswerte ±10 %). **Mittel**: ±30 %. **Schwer**: jedes Pokémon möglich – auch ein voll entwickeltes auf Route 1. **Die Level bleiben immer gleich.** |
| **Legendäre** | **Aus** (Standard), **Selten** (nur wenige, höchstens eins pro Gebiet und nur auf den seltenen 1–4 %-Plätzen; Code `L2`) oder **An**. Betrifft Legendäre, Mysteriöse, Ultrabestien und legendäre Paradox-Pokémon. |
| **Starter** | Leicht/Mittel: zufällige Grundformen mit 3-stufiger Entwicklung. Schwer: beliebige Pokémon. Die Sprites im Auswahlbildschirm passen sich an. |
| **Wilde Pokémon** | Jede Art wird pro Gebiet 1:1 ersetzt (Gras, Wasser, Angeln). |
| **Trainer** | Alle Trainer bekommen neue Pokémon; Attacken kommen aus dem Level-up-Movepool (die stärksten bis zum jeweiligen Level). Items bleiben. |
| **Regionalformen** | Nimmt 57 Regionalformen (Alola, Galar, Hisui, Paldea) mit in den Pool, für wilde Pokémon und Trainer (nicht für Starter). Kampf-Formen wie Megas sind nie dabei. Im Code als `F1`. |
| **Nur voll entwickelte ab Level X** | Ab dem gewählten Level (Standard 60) bekommen wilde Pokémon und Trainer nur noch Pokémon, die sich nicht weiter entwickeln. Im Code z. B. `E60`. |
| **Sonderbonbons im Pokémarkt** | Sonderbonbons kosten 10 ₽ (günstiger geht wegen des Spielformats nicht) und sind in jedem normalen Pokémarkt ab 0 Orden im Sortiment. Im Settings-Code als `R1`. |
| **Seed / Settings-Code** | z. B. `M-L0-S1W1T1-20261129`. Gleicher Code = exakt gleiche ROM. Code kopieren, an Mitspieler schicken, dort einfügen und „Übernehmen“ klicken. |

Nicht verändert: Level, Level-Caps, Items (außer der Sonderbonbon-Option), TMs, Fähigkeiten, Typen, Geschenk- und Legendären-Begegnungen.

## Kommandozeile (optional)

```bash
pip install -r requirements.txt
python -m bb2rando "Boundless Black 2.nds" --grad mittel --seed 12345
python -m bb2rando "Boundless Black 2.nds" out.nds --code S-L1-S1W1T1-777
```

## Wie es funktioniert

Der Hack nutzt die normalen Black-2-Datenformate, nur mit erweiterter Pokémon-Tabelle
(interne IDs 1–649 und 710–1085). Das Tool ändert die Daten **direkt an Ort und Stelle**
(gleiche Dateigrößen), die ROM wird also nicht neu zusammengebaut:

- `a/1/2/7` wilde Begegnungen, `a/0/9/1`/`a/0/9/2` Trainer
- Skripte 854/794/808/878 (Starter-Vergabe und Rivalen-Abfragen)
- Overlay 316 (Sprite-Tabelle im Starter-Auswahlbildschirm)
- `a/0/2/4` Item-Daten (Preis) und `a/2/8/2` Ladenlisten (wird neu gebaut und darf nur in die
  ungenutzte Lücke bis zur nächsten Datei wachsen)

## Entwicklung

```bash
python -m pytest -q
```

Ein Push auf einen Tag `v*` baut über GitHub Actions die Programme für Windows/Linux
und hängt sie an das Release.
