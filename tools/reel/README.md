# Reels bauen (Blender, ohne Oberfläche)

Serie: **HOW CLOSE IS TOO CLOSE?** mit laufender Nummer (#1 = Implantatabstand, 05.01.2027).

## Umgebung (jede neue Sitzung)
```
pip download bpy --no-deps -d /tmp/b && python3 -m venv --system-site-packages /home/claude/bl && /home/claude/bl/bin/pip install /tmp/b/bpy*.whl
apt-get update; apt-get install -y fluidsynth fluid-soundfont-gm
pip install --break-system-packages mido pedalboard scipy
```

## Dateien
- `szene_implantate.py`, `text_implantate.py`: Folge 1, 13 s (Aufruf: `scene 0 390 1 f`, dann `text_implantate.py full`; liest `f/*.png`, `f/meta_0.json`, `musik.wav`)
- `szene_gaumen.py`, `text_gaumen.py`: Gaumenarterie, 15 s, nutzt eine GPU, wenn vorhanden
- `musik.py`: House-Musik, Aufruf steht in der Datei. TON, BPM (118 bis 126) und FOLGE je Reel wechseln

Für ein neues Thema eine neue Szene nach diesem Muster schreiben, nicht dieselbe wiederverwenden.

## Regeln
- 1080x1920, 30 fps, 12 bis 15 s. Hintergrund #FFD600, Text schwarz, Inter. Organe dürfen natürliche Farben haben.
- Ablauf: Hook mit Zahl (ca. 3 s, Kamerafahrt) → Vergleich mit großer Zahl und Maßlinie → Schluss mit Kurzquelle und "Follow for one surgical fact a day."
- Oben neben dem Balken: `HOW CLOSE IS TOO CLOSE?  #N`. Unten bei y 1560 Handle und "Schematic. Not a substitute for medical advice."
- Text nur zwischen y 250 und 1640 (darüber und darunter liegen Instagram-Knöpfe). 3D-Bild 1080x1080 ab y 520 bis 560.
- Maße in der Szene maßstäblich in mm. Keine Farben, Maße oder Strukturen zeigen, die anatomisch falsch sind.

## Rendern ohne Grafikkarte
- Erst 5 bis 8 Testbilder ansehen, dann voll rendern.
- 720 bis 800 px, 6 Samples, OIDN. Unveränderte Bilder kopieren statt neu rendern (siehe `szene_implantate.py`), Ziel unter 250 verschiedene Bilder. Dauer etwa 40 Minuten.
- Im Hintergrund rendern und mit Warteschleifen unter 10 Minuten dabei bleiben, sonst wird der Prozess beendet.

## Datei für Instagram
H.264 ohne B-Frames, AAC, `-use_editlist 0 -movflags +faststart`, als `queue/JJJJ-MM-TT-thema-reel/reel.mp4` mit `post.json` (`publish_at`, `thumb_offset` in ms, `caption`).
