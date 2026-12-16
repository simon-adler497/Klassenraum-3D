# Klassenraum-Planer 3D (Blender PBR Edition)

Interaktiver 3D-Klassenraumplaner im exakten Maßstab **7,5 m × 10,0 m × 3,2 m (75 m²)** mit fotorealistischen, in Blender modellierten 3D-Möbeln und PBR-Materialien — optimiert für **Desktop & iPad (Touch / Apple Pencil)**.

## Funktionen
- **Originalgetreuer Klassenraum**: Terrazzo-Boden, Backstein-Rückwand, 9 Holzfenster mit Stein-Fensterbank & Rippenheizkörpern, rechte Einbauwand (Waschbecken-Nische, Regale mit 4 verschieb- & wendbaren Boards, 4 Einbauschränke, weiße Akustik-Lochplatte) und Decken-Beamer.
- **21 detaillierte Blender-3D-Objekte**: Schülertische & Freischwinger, Lehrerpult & -stuhl, Stationen-/Rund-/Stehtische, Laptops, iPads, Zimmerpflanzen, Sitzsäcke, Hocker, Teppich, Rollwagen, Raumteiler, Mülleimer sowie frei in den Regalen und im Raum platzierbare Ordner-Sets, Bücherstapel und Aufbewahrungskisten.
- **Sitzplan & 6 Sitzordnungs-Vorlagen**: Standard (3×5), Gruppentische, Doppel-U, Prüfung, Stuhlkreis & Stationenlernen inkl. Schülernamen.
- **Plakate (Wand & Boden)**: 7 Formen (Rechteck, Abgerundet, Kreis, Dreieck, Stern, Pfeil, Sechseck), drehbar, eigene Bilder hochladbar, auch direkt auf den Boden klebbar.
- **Planungs-Extras**: Undo/Redo, Raster-Snapping (5 cm / 10 cm) mit Ausrichtungslinien, Maßband-Tool, beschreibbare Whiteboards (auch per Finger / Apple Pencil), PNG-Screenshot & JSON Export/Import.

## Bedienung auf dem iPad
- **1 Finger (Bearbeiten-Modus):** Objekte & Plakate antippen und verschieben.
- **1 Finger (Kamera-Modus):** Raum frei drehen.
- **2 Finger (jederzeit aktiv):** Auseinander-/Zusammenziehen zum Zoomen, mit 2 Fingern ziehen zum Verschieben der Kamera.
- **Mehrfach-Button:** Ohne Tastatur mehrere Tische/Stühle gleichzeitig auswählen.
- **Tipp:** In Safari auf dem iPad über *Teilen → Zum Home-Bildschirm* wie eine echte App starten.

## Auf GitHub Pages veröffentlichen (kostenlos)
1. Neues Repository auf GitHub erstellen (z. B. `klassenraum-planer-3d`).
2. Dieses Projekt hochladen:
   ```bash
   git remote add origin https://github.com/DEIN-BENUTZERNAME/klassenraum-planer-3d.git
   git push -u origin main
   ```
3. In GitHub unter **Settings → Pages → Build and deployment → Source** auf **GitHub Actions** umstellen.
4. Nach ca. 1 Minute ist dein Planer automatisch weltweit und auf jedem iPad unter `https://DEIN-BENUTZERNAME.github.io/klassenraum-planer-3d/` erreichbar!

## Lokal starten
```bash
npm install
npm run dev
```
