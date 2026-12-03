# JustSmart Updater v1.2.0

Lizenzierte Integrationen werden jetzt allgemein unterstützt, als erstes neues Produkt **SKB-MAX Energy Storage**.

- Neue Update-Entität „SKB-MAX“ (`update.justsmart_updater_skb_max`), installiert nach `custom_components/skb_max`.
- Integrationen sind als Produktliste hinterlegt: Domain, Pflichtdateien, Backup-Ordner und Entität pro Produkt.
- Wird ein Produkt später zur Lizenz hinzugefügt, erscheint seine Update-Entität beim nächsten Update-Check, ohne die Integration neu zu laden.
- Building Manager unverändert: gleiche Entität, gleiche Speicherschlüssel, gleicher Backup-Ordner.
- Alle Paketprüfungen (SHA256, Größe, Pfade, Manifest-Domain/-Version, Pflichtdateien, Python-Syntax, atomarer Austausch mit Backup) gelten für jedes Produkt.
