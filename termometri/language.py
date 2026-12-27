"""Lingue della vista. Identificatori, nomi utente e unità del database restano invariati."""

from PySide6.QtCore import QLocale, QObject, QEvent
from PySide6.QtWidgets import QApplication, QCheckBox, QDialog, QLabel, QLineEdit, QPushButton
from PySide6.QtGui import QAction

LANGUAGES = {
    "auto": "Automatico",
    "it": "Italiano",
    "en": "English",
    "fr": "Français",
    "de": "Deutsch",
    "es": "Español",
}

# Italiano, inglese, francese, tedesco, spagnolo.
LABELS = """Termometri|Thermometers|Thermomètres|Thermometer|Termómetros
Sensori|Sensors|Capteurs|Sensoren|Sensores
In ascolto|Listening|À l’écoute|Empfang aktiv|Escuchando
Avvio Bluetooth…|Starting Bluetooth…|Démarrage Bluetooth…|Bluetooth startet…|Iniciando Bluetooth…
Riavvia scansione|Restart scan|Relancer la recherche|Suche neu starten|Reiniciar búsqueda
Strumenti|Tools|Outils|Werkzeuge|Herramientas
Messaggi|Messages|Messages|Nachrichten|Mensajes
Avvisi|Alerts|Alertes|Warnungen|Avisos
Gestisci termometri…|Manage sensors…|Gérer les capteurs…|Sensoren verwalten…|Gestionar sensores…
Aggiungi da QR…|Add by QR code…|Ajouter par QR code…|Mit QR-Code hinzufügen…|Añadir por QR…
Importa da TempPro Sensor…|Import from TempPro Sensor…|Importer depuis TempPro Sensor…|Aus TempPro Sensor importieren…|Importar de TempPro Sensor…
Esporta registri o invia per email…|Export or email records…|Exporter ou envoyer par e-mail…|Exportieren oder per E-Mail senden…|Exportar o enviar por correo…
Interpola i vuoti fino a un’ora|Interpolate gaps up to one hour|Interpoler les lacunes jusqu’à une heure|Lücken bis eine Stunde interpolieren|Interpolar lagunas de hasta una hora
Tema|Theme|Thème|Design|Tema
Chiaro|Light|Clair|Hell|Claro
Scuro|Dark|Sombre|Dunkel|Oscuro
Automatico|Automatic|Automatique|Automatisch|Automático
Lingua|Language|Langue|Sprache|Idioma
Guida e informazioni…|Help and about…|Aide et informations…|Hilfe und Info…|Ayuda e información…
Nome e avvisi|Name and alerts|Nom et alertes|Name und Alarme|Nombre y avisos
Scarica storico|Sync history|Synchroniser|Verlauf laden|Sincronizar
Storico|History|Historique|Verlauf|Historial
Registro|Log|Registre|Archiv|Registro
Tutto|All|Tout|Alles|Todo
15 minuti|15 minutes|15 minutes|15 Minuten|15 minutos
1 ora|1 hour|1 heure|1 Stunde|1 hora
24 ore|24 hours|24 heures|24 Stunden|24 horas
7 giorni|7 days|7 jours|7 Tage|7 días
30 giorni|30 days|30 jours|30 Tage|30 días
1 anno|1 year|1 an|1 Jahr|1 año
3 anni|3 years|3 ans|3 Jahre|3 años
5 anni|5 years|5 ans|5 Jahre|5 años
Scegli data…|Choose date…|Choisir la date…|Datum wählen…|Elegir fecha…
Temperatura · ultima lettura|Temperature · latest|Température · dernière mesure|Temperatur · zuletzt|Temperatura · última
Umidità · ultima lettura|Humidity · latest|Humidité · dernière mesure|Feuchte · zuletzt|Humedad · última
Indice di calore|Heat index|Indice de chaleur|Hitzeindex|Índice de calor
Ambiente|Comfort|Ambiance|Raumklima|Ambiente
Secco|Dry|Sec|Trocken|Seco
Umido|Wet|Humide|Feucht|Húmedo
Comfort|Comfortable|Confort|Angenehm|Confort
Ultima lettura|Last reading|Dernière mesure|Letzte Messung|Última medida
Batteria|Battery|Batterie|Batterie|Batería
Batteria scarica|Low battery|Batterie faible|Batterie schwach|Batería baja
bassa|low|faible|niedrig|baja
alta|high|élevée|hoch|alta
media|medium|moyenne|mittel|media
minimo|min|min|Min.|mín.
massimo|max|max|Max.|máx.
Umidità|Humidity|Humidité|Luftfeuchte|Humedad
Temperatura|Temperature|Température|Temperatur|Temperatura
Sensori attivi|Active sensors|Capteurs actifs|Aktive Sensoren|Sensores activos
Appena ricevuto|Just received|À l’instant|Gerade empfangen|Recién recibido
Ricevuto {} s fa|Received {} s ago|Reçu il y a {} s|Vor {} s empfangen|Hace {} s
In attesa|Waiting|En attente|Warten|En espera
Segnale assente|No signal|Aucun signal|Kein Signal|Sin señal
in linea|online|en ligne|online|en línea
ultimo dato|last reading|dernière mesure|letzter Wert|última lectura
Avviso|Alert|Alerte|Alarm|Aviso
Nessun segnale recente. Valori dell’ultima lettura.|No recent signal. Showing the last reading.|Signal absent. Dernière mesure affichée.|Kein Signal. Letzte Messung angezeigt.|Sin señal reciente. Se muestra la última lectura.
Nessuna misura nel periodo|No readings in this period|Aucune mesure sur cette période|Keine Daten im Zeitraum|Sin datos en este periodo
Nessun avviso registrato|No alerts recorded|Aucune alerte|Keine Warnungen|No hay avisos
Precedenti|Older|Précédents|Ältere|Anteriores
Segna tutti come letti|Mark all as read|Tout marquer comme lu|Alle als gelesen markieren|Marcar todos como leídos
Avvisi da leggere|Unread alerts|Alertes non lues|Ungelesene Warnungen|Avisos sin leer
Contatti|Contact|Contact|Kontakt|Contacto
Ingrandisci o riduci|Enlarge or restore|Agrandir ou réduire|Vergrößern oder verkleinern|Ampliar o reducir
Copia indirizzo|Copy address|Copier l’adresse|Adresse kopieren|Copiar dirección
Copiato|Copied|Copié|Kopiert|Copiado
Chiudi|Close|Fermer|Schließen|Cerrar
Salva|Save|Enregistrer|Speichern|Guardar
Annulla|Cancel|Annuler|Abbrechen|Cancelar
&Nome|&Name|&Nom|&Name|&Nombre
Nome|Name|Nom|Name|Nombre
Minimo|Minimum|Minimum|Minimum|Mínimo
Massimo|Maximum|Maximum|Maximum|Máximo
Nessuna soglia|No limit|Aucune limite|Keine Grenze|Sin límite
Avvisi dell’app per temperatura e umidità|App alerts for temperature and humidity|Alertes de température et d’humidité sur le PC|Temperatur- und Feuchtealarme am PC|Avisos de temperatura y humedad en la aplicación
Cicalino del termometro|Thermometer buzzer|Alarme sonore du thermomètre|Signalton am Thermometer|Zumbador del termómetro
Cicalino non disponibile per questo modello. Gli avvisi funzionano sul PC.|This model has no buzzer. Alerts are available on the PC.|Ce modèle ne dispose pas de sonnerie. Les alertes fonctionnent sur le PC.|Dieses Modell hat keinen Summer. Warnungen erscheinen am PC.|Este modelo no tiene zumbador. Los avisos funcionan en el PC.
Avvisa se la batteria è scarica|Notify me when the battery is low|Alerte de batterie faible|Bei schwacher Batterie benachrichtigen|Avisar si la batería está baja
Avvisa dopo 3 minuti senza segnale|Notify me after 3 minutes without a signal|Alerte après 3 minutes sans signal|Nach 3 Minuten ohne Signal warnen|Avisar tras 3 minutos sin señal
Suono di avviso|Alert sound|Son de l’alerte|Warnton|Sonido de aviso
Prova avviso batteria|Test battery alert|Tester l’alerte batterie|Batteriealarm testen|Probar aviso de batería
Invia l’ora di Windows al salvataggio|Send Windows time when saving|Envoyer l’heure de Windows à l’enregistrement|Beim Speichern Windows-Zeit senden|Enviar la hora de Windows al guardar
Annulla invio dell’ora in attesa|Cancel pending time sync|Annuler la synchronisation en attente|Zeitsynchronisierung abbrechen|Cancelar sincronización pendiente
Gestisci termometri|Manage sensors|Gérer les capteurs|Sensoren verwalten|Gestionar sensores
Termometri e stazioni|Thermometers and stations|Thermomètres et stations|Thermometer und Stationen|Termómetros y estaciones
Rimuovi dalla lista|Remove from list|Retirer de la liste|Aus Liste entfernen|Quitar de la lista
Ripristina|Restore|Restaurer|Wiederherstellen|Restaurar
Mostra grafico|Show chart|Voir le graphique|Diagramm anzeigen|Ver gráfico
Aggiungi da QR|Add by QR code|Ajouter par QR code|QR-Code hinzufügen|Añadir por QR
Usa fotocamera|Use camera|Utiliser la caméra|Kamera verwenden|Usar cámara
Apri immagine…|Open image…|Ouvrir une image…|Bild öffnen…|Abrir imagen…
Aggiungi|Add|Ajouter|Hinzufügen|Añadir
Codice del termometro|Sensor code|Code du capteur|Sensorcode|Código del sensor
Esporta registri|Export records|Exporter les registres|Daten exportieren|Exportar registros
Registri da includere|Select records|Registres à inclure|Archive auswählen|Registros a incluir
Tutti i termometri|All thermometers|Tous les thermomètres|Alle Thermometer|Todos los termómetros
Dal|From|Du|Von|Desde
Al|To|Au|Bis|Hasta
Invia il CSV via email|Email CSV|Envoyer le CSV par e-mail|CSV per E-Mail senden|Enviar el CSV por correo
Mittente|Sender|Expéditeur|Absender|Remitente
Destinatario|Recipient|Destinataire|Empfänger|Destinatario
Sicurezza e porta|Security and port|Sécurité et port|Sicherheit und Port|Seguridad y puerto
Utente|User|Utilisateur|Benutzer|Usuario
Salva CSV…|Save CSV…|Enregistrer CSV…|CSV speichern…|Guardar CSV…
Invia email…|Send email…|Envoyer l’e-mail…|E-Mail senden…|Enviar correo…
Importa da TempPro Sensor|Import from TempPro Sensor|Importer depuis TempPro Sensor|Aus TempPro Sensor importieren|Importar de TempPro Sensor
Scegli file…|Choose file…|Choisir un fichier…|Datei wählen…|Elegir archivo…
Destinazione|Destination|Destination|Ziel|Destino
Modello|Model|Modèle|Modell|Modelo
Indirizzo Bluetooth|Bluetooth address|Adresse Bluetooth|Bluetooth-Adresse|Dirección Bluetooth
Verifica e importa…|Review and import…|Vérifier et importer…|Prüfen und importieren…|Comprobar e importar…
Orari per intervallo|Timing by period|Horaires par période|Zeit je Zeitraum|Horas por periodo
Copie di sicurezza|Backups|Sauvegardes|Sicherungen|Copias de seguridad
Salva una copia di tutti i registri…|Back up all records…|Sauvegarder tous les registres…|Alle Archive sichern…|Guardar todos los registros…
Cambio di termometro|Replace sensor|Changer de capteur|Sensor wechseln|Cambiar sensor
Sostituisci…|Replace…|Remplacer…|Ersetzen…|Sustituir…
La registrazione continua anche con l’app ridotta a icona. Chiudendola si interrompe.|Recording continues when minimized and stops when the app closes.|L’enregistrement continue en mode réduit et s’arrête à la fermeture.|Die Aufzeichnung läuft minimiert weiter und endet beim Schließen.|El registro continúa al minimizar la aplicación y se detiene al cerrarla.
Seleziona un sensore e fai clic sul nome per modificarlo. Premi Invio per salvare o Esc per annullare.|Click the selected sensor’s name to edit it. Press Enter to save or Esc to cancel.|Cliquez sur le nom pour le modifier. Entrée pour enregistrer, Échap pour annuler.|Zum Umbenennen auf den Namen klicken. Eingabe speichert, Esc bricht ab.|Haz clic en el nombre para editarlo. Intro guarda y Esc cancela.
minuti|minutes|minutes|Minuten|minutos
Minimi e massimi giornalieri|Daily range|Plage quotidienne|Tagesbereich|Extremos diarios"""

LABELS += """
Temperatura bassa|Low temperature|Température basse|Niedrige Temperatur|Temperatura baja
Temperatura alta|High temperature|Température élevée|Hohe Temperatur|Temperatura alta
Umidità bassa|Low humidity|Humidité faible|Niedrige Luftfeuchte|Humedad baja
Umidità alta|High humidity|Humidité élevée|Hohe Luftfeuchte|Humedad alta
Prova|Test|Test|Test|Prueba
Nuovo termometro|New sensor|Nouveau capteur|Neuer Sensor|Nuevo sensor
Attivo|Active|Actif|Aktiv|Activo
Archiviato|Archived|Archivé|Archiviert|Archivado
Canale della stazione|Station channel|Canal de la station|Stationskanal|Canal de estación
Giorno / mese / anno|Day / month / year|Jour / mois / année|Tag / Monat / Jahr|Día / mes / año
Mese / giorno / anno|Month / day / year|Mois / jour / année|Monat / Tag / Jahr|Mes / día / año
Date nel CSV|CSV dates|Dates du CSV|CSV-Datumsformat|Fechas en el CSV
Storico TempPro|TempPro history|Historique TempPro|TempPro-Verlauf|Historial TempPro
Registro storico|History log|Registre des mesures|Messprotokoll|Registro histórico
Azzera vista…|Reset view…|Réinitialiser la vue…|Ansicht zurücksetzen…|Restablecer vista…
Ripristina tutto lo storico|Restore all history|Rétablir tout l’historique|Verlauf wiederherstellen|Restaurar historial
Orari dello storico|History timestamps|Horaires des mesures|Zeitstempel|Horas del historial
Giorno da visualizzare|Select date|Choisir la date|Datum auswählen|Seleccionar fecha
Guida locale|Local guide|Guide local|Lokale Hilfe|Guía local
Notifiche Windows|Windows notifications|Notifications Windows|Windows-Benachrichtigungen|Notificaciones de Windows
Assistenza TempPro|TempPro support|Assistance TempPro|TempPro-Support|Soporte TempPro
Registra prodotto|Register product|Enregistrer le produit|Produkt registrieren|Registrar producto
Contatta assistenza|Contact support|Contacter l’assistance|Support kontaktieren|Contactar con soporte
Apri TempPro in MSI App Player|Open TempPro in MSI App Player|Ouvrir TempPro dans MSI App Player|TempPro in MSI App Player öffnen|Abrir TempPro en MSI App Player
Ogni minuto, con dettaglio|Every minute, detailed|Chaque minute, avec détail|Jede Minute, detailliert|Cada minuto, con detalles
Medie ed estremi ogni {} min|Averages and range every {} min|Moyenne et extrêmes toutes les {} min|Mittel- und Extremwerte alle {} min|Medias y extremos cada {} min
Intere giornate locali, date incluse. Solo misurazioni reali.|Full local days, dates included. Actual readings only.|Jours locaux entiers, dates incluses. Mesures réelles.|Ganze Tage einschließlich beider Daten. Nur Messwerte.|Días locales completos, fechas incluidas. Solo medidas reales.
Scegli una foto o inquadra il QR con la fotocamera.|Choose an image or scan the QR code with your camera.|Choisissez une image ou scannez le QR code.|Foto auswählen oder QR-Code scannen.|Elige una imagen o escanea el QR con la cámara.
In attesa di Windows e del segnale|Waiting for Windows and a signal|En attente de Windows et du signal|Warte auf Windows und Signal|Esperando a Windows y la señal
Ora in attesa|Pending time sync|Synchronisation en attente|Zeitsynchronisierung ausstehend|Hora pendiente
Segnale assente|No signal|Aucun signal|Kein Signal|Sin señal
Le impostazioni e gli avvisi esistenti saranno conservati.|Existing settings and alerts will be kept.|Les réglages et alertes sont conservés.|Einstellungen und Warnungen bleiben erhalten.|Se conservarán los ajustes y avisos.
Attendi la fine del trasferimento e riprova.|Wait for the transfer to finish and try again.|Réessayez après le transfert.|Nach der Übertragung erneut versuchen.|Inténtalo tras la transferencia.
La rimozione sospende la raccolta e gli avvisi. Puoi ripristinare il termometro qui o da Termometri vicini, con nome, impostazioni e storico.|Removal pauses recording and alerts. Restore your thermometer here or in Nearby thermometers with its name, settings and history.|Le retrait suspend la collecte et les alertes. Restaurez le thermomètre ici ou dans Thermomètres à proximité avec son nom, ses réglages et son historique.|Entfernen pausiert Aufzeichnung und Alarme. Hier oder unter Thermometer in der Nähe bleiben beim Wiederherstellen Name, Einstellungen und Verlauf erhalten.|Al retirar el sensor se pausan el registro y las alertas. Restáuralo aquí o en Termómetros cercanos con su nombre, ajustes e historial.
Usa Nome e avvisi per le soglie, la batteria e l’orologio. I messaggi restano consultabili anche se Windows silenzia una notifica.|Use Name and alerts for thresholds, battery and clock. Messages remain available even if Windows mutes notifications.|Nom et alertes permet de gérer les seuils, la batterie et l’heure. Les messages restent visibles même si Windows les masque.|Unter Name und Alarme findest du Grenzwerte, Batterie und Uhr. Meldungen bleiben auch bei stummgeschalteten Benachrichtigungen erhalten.|Usa Nombre y avisos para los límites, la batería y el reloj. Los mensajes se conservan aunque Windows silencie los avisos.
TP361, TP371 e TP371S · La ricezione diretta richiede un annuncio Bluetooth compatibile. Puoi importare le misure da CSV o ZIP Wi-Fi. L’account, la configurazione della rete e la condivisione cloud sono gestiti da TempPro Sensor.|TP361, TP371 and TP371S · Nearby readings require compatible Bluetooth broadcasts. Import CSV or Wi-Fi ZIP files. TempPro Sensor manages the account, network and cloud sharing.|TP361, TP371 et TP371S · Réception par diffusion Bluetooth compatible ou import CSV et ZIP Wi-Fi. TempPro Sensor gère le compte, le réseau et le partage cloud.|TP361, TP371 und TP371S · Empfang über kompatible Bluetooth-Pakete oder Import aus CSV und WLAN-ZIP. TempPro Sensor verwaltet Konto, Netzwerk und Cloud-Freigabe.|TP361, TP371 y TP371S · Recepción por Bluetooth compatible o importación de CSV y ZIP Wi-Fi. TempPro Sensor gestiona la cuenta, la red y el uso compartido.
"""
LABELS += """
Esporta…|Export…|Exporter…|Exportieren…|Exportar…
Formato TempPro · un CSV per termometro|TempPro format · one CSV per sensor|Format TempPro · un CSV par capteur|TempPro-Format · eine CSV je Sensor|Formato TempPro · un CSV por sensor
Salva ZIP…|Save ZIP…|Enregistrer le ZIP…|ZIP speichern…|Guardar ZIP…
Prima misura di ogni intervallo. Più CSV vengono salvati in uno ZIP.|First reading of each interval. Multiple CSV files are saved in one ZIP.|Première mesure par intervalle. Plusieurs CSV dans un ZIP.|Erster Messwert je Intervall. Mehrere CSVs in einer ZIP-Datei.|Primera medida de cada intervalo. Varios CSV se guardan en un ZIP.
"""
LABELS+="\nCerca aggiornamenti…|Check for updates…|Rechercher des mises à jour…|Nach Updates suchen…|Buscar actualizaciones…"
LABELS += """
Bluetooth non disponibile · nuovo tentativo tra 10 s|Bluetooth unavailable · retrying in 10 s|Bluetooth indisponible · nouvel essai dans 10 s|Bluetooth nicht verfügbar · neuer Versuch in 10 s|Bluetooth no disponible · nuevo intento en 10 s
Aggiungi termometri…|Add thermometers…|Ajouter des thermomètres…|Thermometer hinzufügen…|Añadir termómetros…
Termometri vicini|Nearby thermometers|Thermomètres à proximité|Thermometer in der Nähe|Termómetros cercanos
I tuoi termometri|Your thermometers|Vos thermomètres|Deine Thermometer|Tus termómetros
Per riconoscere un termometro, confronta i valori con il display e avvicinalo al PC. Il segnale più forte ha un valore in dBm più vicino a zero.|To identify a thermometer, compare the readings with its display and move it closer to the PC. A stronger signal has a dBm value closer to zero.|Pour reconnaître un thermomètre, comparez les mesures avec son écran et rapprochez-le du PC. Plus le signal est fort, plus la valeur en dBm est proche de zéro.|Vergleiche die Werte mit der Anzeige und bringe das Thermometer näher an den PC. Je stärker das Signal ist, desto näher liegt der dBm-Wert bei null.|Compara los valores con la pantalla y acerca el termómetro al PC. Cuanto más fuerte sea la señal, más cerca de cero estará el valor en dBm.
Seleziona i termometri da aggiungere. La ricerca continua.|Select the thermometers to add. Scanning continues.|Sélectionnez les thermomètres à ajouter. La recherche continue.|Wähle die gewünschten Thermometer aus. Die Suche läuft weiter.|Selecciona los termómetros que quieras añadir. La búsqueda continúa.
Accendi i termometri e avvicinali al PC. Il primo segnale può richiedere un minuto.|Turn on your thermometers and move them closer to the PC. The first signal may take a minute.|Allumez les thermomètres et rapprochez-les du PC. Le premier signal peut prendre une minute.|Schalte die Thermometer ein und bringe sie näher an den PC. Das erste Signal kann eine Minute dauern.|Enciende los termómetros y acércalos al PC. La primera señal puede tardar un minuto.
Cerco termometri…|Searching for thermometers…|Recherche de thermomètres…|Suche nach Thermometern…|Buscando termómetros…
Rimosso · Storico conservato|Removed · History saved|Retiré · Historique conservé|Entfernt · Verlauf gespeichert|Retirado · Historial guardado
Ripristina un termometro rimosso o seleziona quelli nuovi.|Restore a removed thermometer or select new ones.|Restaurez un thermomètre retiré ou sélectionnez les nouveaux.|Stelle ein entferntes Thermometer wieder her oder wähle neue aus.|Restaura un termómetro retirado o selecciona los nuevos.
Il ripristino mantiene nome, impostazioni e storico.|Restoring keeps the name, settings and history.|La restauration conserve le nom, les réglages et l’historique.|Name, Einstellungen und Verlauf bleiben erhalten.|Se conservan el nombre, la configuración y el historial.
Qui trovi i termometri nuovi e quelli rimossi dalla lista.|New and previously removed thermometers appear here.|Les thermomètres nouveaux et retirés apparaissent ici.|Hier erscheinen neue und zuvor entfernte Thermometer.|Aquí aparecen los termómetros nuevos y los retirados.
Lo storico disponibile verrà scaricato automaticamente.|Available history will download automatically.|L’historique disponible sera téléchargé automatiquement.|Der verfügbare Verlauf wird automatisch geladen.|El historial disponible se descargará automáticamente.
Elenco cambiato o salvataggio non riuscito. Controlla la selezione.|The list changed or saving failed. Check your selection.|La liste a changé ou l’enregistrement a échoué. Vérifiez la sélection.|Liste geändert oder Speichern fehlgeschlagen. Prüfe deine Auswahl.|La lista ha cambiado o no se pudo guardar. Revisa la selección.
Con storico|With history|Avec historique|Mit Verlauf|Con historial
Solo diretta|Live only|En direct uniquement|Nur Live-Daten|Solo en directo
"""
LABELS += """
Scegli una stanza…|Choose a room…|Choisir une pièce…|Raum auswählen…|Elegir habitación…
Termometro da sostituire|Thermometer to replace|Thermomètre à remplacer|Bisheriges Thermometer|Termómetro que se sustituye
A partire dal|Starting at|À partir du|Ab|A partir del
Continua il registro|Continue log|Poursuivre le registre|Verlauf fortsetzen|Continuar registro
Annulla ultimo cambio|Undo last replacement|Annuler le dernier changement|Letzten Wechsel rückgängig machen|Deshacer el último cambio
La stanza mantiene il nome, le soglie, gli avvisi e lo storico. Dal minuto scelto il grafico userà il nuovo termometro.|The room keeps its name, limits, alerts and history. The chart uses the new thermometer from the selected minute.|La pièce conserve son nom, ses seuils, ses alertes et son historique. Le graphique utilise le nouveau thermomètre à partir de la minute choisie.|Name, Grenzwerte, Alarme und Verlauf des Raums bleiben erhalten. Ab der gewählten Minute zeigt das Diagramm die Werte des neuen Thermometers.|La habitación conserva su nombre, límites, avisos e historial. El gráfico usa el nuevo termómetro a partir del minuto elegido.
Il termometro non è più disponibile. Ripeti la ricerca.|The thermometer is no longer available. Scan again.|Le thermomètre n’est plus disponible. Relancez la recherche.|Das Thermometer ist nicht mehr verfügbar. Erneut suchen.|El termómetro ya no está disponible. Repite la búsqueda.
La stanza non è più disponibile.|The room is no longer available.|La pièce n’est plus disponible.|Der Raum ist nicht mehr verfügbar.|La habitación ya no está disponible.
Cambio non eseguito|Replacement failed|Changement non effectué|Wechsel fehlgeschlagen|No se realizó el cambio
Scegli un minuto di passaggio già trascorso.|Choose a time no later than the current minute.|Choisissez une minute qui n’est pas dans le futur.|Wähle die aktuelle oder eine frühere Minute.|Elige el minuto actual o uno anterior.
La data deve seguire la sostituzione precedente.|Choose a time after the last replacement.|La date doit suivre le dernier changement.|Wähle eine Zeit nach dem letzten Wechsel.|Elige una fecha posterior al último cambio.
Il registro precedente non contiene misure prima della data scelta.|The previous thermometer has no readings before that time.|Aucune mesure de l’ancien thermomètre avant cette date.|Das bisherige Thermometer hat vor diesem Zeitpunkt keine Messwerte.|El termómetro anterior no tiene mediciones antes de esa fecha.
Seleziona i termometri da aggiungere o premi Sostituisci per continuare il registro di una stanza.|Select thermometers to add or choose Replace to continue a room’s log.|Sélectionnez les thermomètres à ajouter ou choisissez Remplacer pour poursuivre l’historique d’une pièce.|Wähle neue Thermometer aus oder verwende Ersetzen, um den Raumverlauf fortzusetzen.|Selecciona los termómetros que quieras añadir o pulsa Sustituir para continuar el registro de una habitación.
"""
LABELS += """
Per cambiare termometro usa Sostituisci. Per riattivare lo stesso, usa Ripristina.|Choose Replace to switch thermometers. Choose Restore to reactivate the same one.|Choisissez Remplacer pour changer de thermomètre ou Restaurer pour réactiver le même.|Zum Wechseln Ersetzen wählen. Zum Reaktivieren desselben Thermometers Wiederherstellen wählen.|Pulsa Sustituir para cambiar de termómetro o Restaurar para reactivar el mismo.
"""
TABLE = {}
for row in LABELS.splitlines():
    if not row.strip():
        continue
    values = row.split("|")
    TABLE[values[0]] = dict(zip(("it", "en", "fr", "de", "es"), values, strict=True))
for unit in ("°C", "°F", "%"):
    title = "Umidità" if unit == "%" else "Temperatura"
    TABLE[f"{title} ({unit})"] = {k: f"{v} ({unit})" for k, v in TABLE[title].items()}


def choose(mode):
    code = mode if mode != "auto" else QLocale.system().name().split("_")[0]
    QApplication.instance().setProperty("viewLanguage", code if code in LANGUAGES else "en")


def t(text):
    app = QApplication.instance()
    code = app.property("viewLanguage") if app else None
    return TABLE.get(text, {}).get(code, text)


def translate(root):
    for w in root.findChildren(QObject):
        if isinstance(w, (QPushButton, QLabel, QCheckBox, QAction)):
            if w.objectName() == "sensorTitle" or w.property("userText"):
                continue
            base = w.property("uiText") or w.text().strip()
            if base in TABLE:
                w.setProperty("uiText", base)
                w.setText(t(base) + ("  " if base == "Strumenti" else ""))
        if isinstance(w, QLineEdit):
            hint = w.property("uiHint") or w.placeholderText()
            if hint in TABLE:
                w.setProperty("uiHint", hint)
                w.setPlaceholderText(t(hint))
    if isinstance(root, QDialog):
        root.setWindowTitle(t(root.windowTitle()))


def alert_text(text):
    parts = text.split(" · ")
    if len(parts) != 3:
        return t(text)
    bound, sep, value = parts[2].partition(" ")
    return " · ".join((t(parts[0]), parts[1], t(bound) + sep + value))


def locale():
    return QLocale(QApplication.instance().property("viewLanguage") or "it")


class DialogLanguage(QObject):
    def eventFilter(self, widget, event):
        if (
            event.type() == QEvent.Show
            and isinstance(widget, QDialog)
            and widget.parentWidget() is self.parent()
        ):
            translate(widget)
        return False
