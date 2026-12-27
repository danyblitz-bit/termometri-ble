# Termometri BLE 2.5.0 · Confronto operativo con TempPro Sensor 4.6 build 96

[Release 2.5.0 e allegati](https://github.com/danyblitz-bit/termometri-ble/releases/tag/v2.5.0) · [Avvio rapido](README.md#avvio-rapido) · [Guida](GUIDA.md)

## Verifiche della versione 2.5.0

| Controllo | Esito |
|---|---|
| Sostituzione dalla ricerca | Un TP351S fisico è stato rilevato come nuovo sensore in un profilo isolato con un vecchio dispositivo simulato. Il primo scaricamento ha ricevuto 28.800 campioni. |
| Confine temporale | Nella prova radio, grafico e CSV hanno unito 120 minuti precedenti al cambio e 61 del nuovo dispositivo, escludendo dal registro della stanza i campioni del nuovo termometro anteriori al passaggio. |
| Conservazione | In un’altra prova, su una copia di un registro reale e con un sostituto simulato, dopo la riapertura erano ancora presenti tutte le 72.622 osservazioni precedenti del sensore, il nome, le soglie e le opzioni degli avvisi. |
| Preferenze e annullamento | Verificati cambio con un sostituto già configurato, due sostituzioni consecutive, modifica delle preferenze della stanza, ripristino delle impostazioni originali del sostituto e separazione dei registri. |
| Identità e interruzioni | Verificati vecchio sensore archiviato, segnale scaduto, modello cambiato, orario non valido, trasferimento interrotto e annullamento prima della conferma. Un errore simulato durante il collegamento lascia intatto il registro e non aggiunge il nuovo dispositivo. |

## Verifiche della versione 2.4.1

| Controllo | Esito |
|---|---|
| Rimozione e ricerca | Su una copia del registro, un TP351S rimosso è ricomparso con il nome salvato dopo un annuncio Bluetooth reale. Fino alla conferma il suo registro è rimasto invariato. |
| Ripristino e memoria | Dopo il clic su **Ripristina**, il download incrementale ha recuperato 159 campioni. Verificata la conservazione di tutte le 71.202 osservazioni precedenti, delle impostazioni e dei riferimenti temporali. |
| Identità del sensore | Il test separa due indirizzi con lo stesso codice breve ed esclude il modello sbagliato e i dispositivi sostituiti nel registro della stanza. |
| Interruzioni | Verificati annullamento, scadenza del segnale, richiesta in coda, trasferimento interrotto, riavvio e ripristino di un sensore solo in diretta. |
| Integrità | Un errore simulato durante il ripristino lascia il sensore archiviato con le preferenze intatte. La selezione di altri dispositivi rimane indipendente. |

## Verifiche della versione 2.4.0

| Controllo | Esito |
|---|---|
| Ricerca automatica | Un profilo di prova vuoto ha rilevato via Bluetooth due TP351S e un TP350S. Prima della selezione il registro non conteneva termometri né misure. |
| Selezione multipla | Dopo la conferma dei tre dispositivi, l’app ha avviato un trasferimento per volta e letto 28.800 campioni da ciascuno, senza campioni mancanti o conflitti. Nessun QR o accesso alla fotocamera. |
| Dispositivi esclusi | I test controllano che i sensori non selezionati non generino registrazioni, avvisi o connessioni. Le schede già registrate continuano a ricevere durante la scelta. |
| Interruzioni | Verificati annullamento, scadenza dei risultati, conferma dopo una pausa, recupero al segnale successivo, aggiunta durante un download e riapertura con primo trasferimento incompleto. |
| Integrità | Un errore simulato sulla seconda scrittura annulla tutta la selezione. I modelli solo in diretta non avviano download. Il QR può individuare anche un sensore già visibile nella ricerca. |

## Verifiche della versione 2.3.2

| Controllo | Esito |
|---|---|
| Annunci in coda | Riprodotto il problema bloccando il ciclo di elaborazione di uno scanner di prova. La versione precedente assegnava l’ora di elaborazione anche ai pacchetti già ricevuti. |
| Prova radio su tre termometri | Con un blocco di 41 secondi sullo scanner di prova, i ritardi hanno raggiunto 39 secondi. Su tutte le consegne osservate l’ora salvata nel campione coincideva al secondo con quella dell’evento Windows. Nessuna consegna in ritardo di oltre dieci secondi è stata accettata come prova di rientro. |
| Orologio dell’annuncio | I test distinguono i dati del produttore dalla risposta di scansione, anche con orari diversi. Il programma legge orario e intensità del segnale dallo stesso evento che contiene la misura. |
| Rientro e avvisi | Un annuncio vecchio di venti minuti non avvia il recupero, non riattiva gli avvisi e non sostituisce una lettura più recente. Il primo annuncio valido e recente avvia il recupero. |
| Registro e grafico | Il test conserva il campione tardivo al suo orario originario, verifica l’arrivo fuori ordine e controlla che una seconda consegna identica non duplichi il punto. |

La prova di ritardo usa uno scanner separato. Non simula tutti i comportamenti dei driver durante lo standby. Il programma può utilizzare l’ora originale solo se il sistema la fornisce.

## Verifiche della versione 2.3.1

| Controllo | Esito |
|---|---|
| Rientro durante l’uso | Dopo una sincronizzazione riuscita, il primo annuncio dopo un minuto intero senza letture avvia il recupero. Il test copre valori invariati e nessun passaggio del timer durante l’assenza. Il campione recuperato compare nel grafico senza cambiare periodo. |
| Tre termometri fisici | Su una copia del registro, la prova ha simulato l’interruzione ripartendo dalle ultime letture conservate. Gli annunci di rientro e le connessioni GATT erano reali. Un TP350S e due TP351S hanno restituito 4.207 campioni in circa 14 secondi dal primo annuncio. Il tempo dipende da segnale, coda e quantità di dati. |
| Integrità del registro | Le 209.296 osservazioni precedenti erano ancora presenti. Per ciascun termometro sono stati coperti 707 minuti prima assenti. Nessun conflitto o campione mancante negli intervalli recuperati. |
| Concorrenza e tentativi | Due rientri durante un altro trasferimento vengono gestiti in sequenza. Verificati un trasferimento interrotto, una nuova ricezione e l’esclusione dei dispositivi mai sincronizzati. |
| Contatti | Verificati logo originale, pulsante con la versione, ingrandimento, chiusura con Esc e uso dei due temi. Il test intercetta l’apertura del programma di posta e la copia dell’indirizzo. Nessun messaggio inviato. |

## Aggiornamenti introdotti nella versione 2.3.0

La versione 2.3.0 ha introdotto la gestione degli aggiornamenti su Windows. L’app controlla le release stabili all’avvio e anche da **Strumenti → Cerca aggiornamenti…**. Attende la conferma prima di scaricare il nuovo eseguibile.

| Controllo | Esito |
|---|---|
| Aggiornamento completo | Una versione di prova con il controllo automatico ha rilevato la 2.3.0 su GitHub. Dopo la conferma simulata ha scaricato la release pubblica, sostituito l’EXE e riavviato l’app mantenendo percorso, database e preferenze. La pulizia dei file temporanei è stata verificata. |
| Integrità | Il client verifica firma del manifesto, nome, versione, dimensione e SHA-256 dell’eseguibile. I test rifiutano dati alterati e trasferimenti incompleti. Il certificato Authenticode del progetto è autoemesso e Windows può mostrare un avviso. |
| Ripristino | Il test di uscita anticipata della nuova versione verifica che la precedente torni al suo posto. Il download annullato lascia l’installazione invariata. |
| Avvio e Bluetooth | La copia scaricata ha superato la prova isolata di interfaccia, archivio SQLite, CSV, QR, guida locale e ricezione Bluetooth reale. |
| Registro dopo l’aggiornamento | Su tre termometri, 1.000 nuovi campioni recuperati senza conflitti. Tutte le 104.394 osservazioni della copia di riferimento erano ancora presenti, insieme alle preferenze e agli intervalli degli orari. |

La 2.3.0 è stata pubblicata dopo 151 test automatici. Le sezioni storiche in fondo alla pagina documentano le verifiche delle versioni precedenti.

**Primo aggiornamento.** Chi utilizza una versione precedente alla 2.3.0 deve scaricare una volta il nuovo EXE. Gli aggiornamenti successivi richiedono soltanto la conferma nell’app.

## Metodo di verifica

1. Ricostruire i percorsi effettivi dall'APK, dalle schermate Android e dai pacchetti acquisiti. Separare le voci presenti nelle risorse dai controlli realmente utilizzabili per ciascun modello.
2. Unificare nome, soglie, batteria e orologio. Verificare notifiche con interruttori indipendenti e transizioni reali del livello, comprese batteria sconosciuta, ripristino e riavvio.
3. Controllare temperatura, umidità, comfort, indice di calore, grafici, acquisizione, errori e trasferimenti. Proteggere le osservazioni già salvate.
4. Verificare gestione e rimozione dei sensori, esportazioni, messaggi, QR, preferenze, accessibilità e lingue.
5. Ricostruire i percorsi TempPro per Wi-Fi, stazioni con più canali e servizi account. Tenere separati i servizi che richiedono hardware o credenziali reali.
6. Collaudare i percorsi con l'app Windows e con test ripetibili. Controllare avvio, database, versioni, configurazione esistente e istanza attiva. Scrivere l'esito per ciascun gruppo.

## Evidenze di riferimento

Il 21 dicembre 2026 le catture dei tre sensori hanno mostrato i profili C2 con byte 5 pari a 0x2B e 0x33. Il parser originale k5.m.onScanResult ricava tipo prodotto 3 e tipo dispositivo 5 o 6. AlertSettingSActivity.onCreate disabilita il comando del cicalino per i tipi 1, 2, 5 e 6. Riscontro indipendente nella schermata Android di TP351S, con ivAppSwitch abilitato e ivDeviceSwitch disabilitato. Il valore della batteria negli annunci è contenuto nei cinque bit inferiori del byte 4. Le misure GATT di sette byte non sono annunci e non dimostrano un cambio di batteria.

Il controllo di parità riguarda le funzioni del client. Quando un servizio dipende dal produttore si richiede prova del dispositivo, dell'account e del servizio prima di attribuirgli un esito reale. Il registro unificato, il recupero dei dati assenti e l'aggiornamento dei grafici restano specifici della versione Windows.

## Risultati al 22 dicembre 2026

### Avvisi

| Funzione | Comportamento riscontrato nell’originale | Windows e prova |
|---|---|---|
| Nome e limiti | Nel pannello delle soglie ci sono quattro valori e due interruttori di destinazione | Un solo pannello **Nome e avvisi**, con valori in °C o °F e salvataggio delle preferenze. Test di modifica e riapertura |
| Interruttore dell’app | `E3.n.h` verifica il flag dell'app. Confronti stretti, uguaglianza compresa nell'intervallo normale. Un consenso per temperatura e uno per umidità si riattivano dopo il rispettivo rientro | Riprodotto sulle letture dirette. La variazione dell’umidità non ripete l’allarme di temperatura. Valore e limite inclusi nella notifica |
| Cicalino | `AlertSettingSActivity.onCreate` esclude esplicitamente i tipi 1, 2, 5, 6 | Tipi 5 e 6 rilevati fisicamente. Cicalino disabilitato. Nessuna richiesta 04 o scrittura 03 neppure dopo l’invio dell’ora. Percorso degli altri modelli S con cicalino solo simulato |
| Indicatore della batteria | Tre livelli BLE, codici 0, 1, 2. Nella variante cloud la conversione originale è diversa e tratta 0 come assente | Icona e descrizione su ogni scheda, stato sconosciuto separato. Livello alto sui tre sensori reali durante il controllo |
| Avviso di batteria scarica | L'APK gestisce `brd_power_alert`, il messaggio di carica bassa e il tipo evento 9. È presente anche la ricezione da Firebase. Le catture con batterie cariche non dimostrano l’intero percorso Android per una pila scarica | Il client Windows genera localmente l’avviso dal primo livello basso valido. È attivo di default anche a soglie disattivate. Notifica Windows richiesta durante una prova isolata, una voce per due pacchetti bassi. Nessun dato di prova nel registro reale. Nessuna osservazione diretta del banner Windows |
| Ripetizioni | L’APK riattiva i limiti di temperatura e umidità separatamente. La politica completa della batteria su Android non è stata osservata | Per la batteria, una nuova notifica richiede un livello medio o alto intermedio. I valori sconosciuti e i pacchetti GATT senza carica non la riattivano. Stato persistente, verificato al riavvio |
| Cronologia e lettura | Esistono viste messaggi e gestione lettura | **Messaggi** con conteggio, data, sensore, dettaglio, pagine precedenti, salto al sensore e comando di lettura. Eventi locali, senza sincronizzazione dell'inbox cloud |
| Assenza segnale | L'originale distingue disconnessione e stato offline | Opzione per assenza del segnale per più di tre minuti dopo una ricezione. Un avviso per episodio. Test anche con attivazione a segnale già perso |

### Misure, grafici e comunicazione

| Funzione | Riscontro Windows |
|---|---|
| Annunci Bluetooth | Ricezione reale TP350S e TP351S, indirizzo e modello verificati. Umidità e temperatura incluse |
| Connessioni GATT | C2 osservato nelle connessioni reali. Il test di trasferimento alterna notifica e risposta allo storico. Il segnale diretto privo di RSSI non viene presentato come dBm |
| Download incrementale | Il cursore segue lo storico del termometro. La ricezione del PC non fa saltare minuti. Verifiche su tre sensori al riavvio |
| Aggiornamento grafici | Conservato il comportamento del client Windows. Il grafico segue le nuove misure e si ridisegna comunque ogni 15 secondi |
| Registro e orari | Avvio automatico, recupero dopo assenza, orari verificati per intervallo, variazioni nel minuto, dati precedenti e copie locali conservati |
| Interpolazione | Solo per la vista di dettaglio, opzionale e riconoscibile. Non aggiunge misure a registro, estremi o avvisi. Limite Windows di un’ora |
| Indice di calore e comfort | Formula e campi verificati con esempi. Fascia di comfort Windows 40–60 %, senza attribuire al produttore soglie non verificate |
| Grafici e calendario | Estremi, dettaglio al puntatore, ora, giorno, settimana, mese, anno e storico esteso. Il mese mobile Windows copre 30 giorni |
| Sincronizzazione dell’ora | Richiesta distinta dal download. Stato locale di Windows, invio una sola volta e controllo successivo del secondo di aggiornamento. La prova del pacchetto non certifica l’orario visibile sul display |
| Stazioni e altri modelli | Parser per gli ulteriori modelli elencati nel README. `k5.m.onScanResult` identifica una stazione con profilo 1 e blocchi di sette byte. Separazione della base e dei canali remoti su pacchetti sintetici, esclusione dei campioni mancanti |
| Eliminazione e sostituzione | Rimozione reversibile dall'elenco, ripristino, sostituzione e azzeramento reversibile della vista. Scelta motivata dalla conservazione pluriennale richiesta. Nessuna cancellazione fisica o cloud |

### Esportazione e interfaccia

| Funzione | Riscontro Windows |
|---|---|
| Selezione, intervallo e frequenza | Un comando **Esporta…**, una o più stanze, date incluse. Frequenze da 1 minuto a 24 ore comprese quelle della schermata Android. Registro dettagliato o medie con estremi |
| Formato TempPro | La funzione `Q2.g7.a` scrive data, ora, temperatura e umidità. Il lettore riconosce le righe mancanti, i marcatori UTF-8 ripetuti e l'unità. Verificata andata e ritorno in Fahrenheit e più CSV in uno ZIP. Per intervalli più lunghi Windows seleziona la prima misura disponibile |
| Email | Allegati locali con SMTP autenticato e TLS. Invio solo dopo conferma. Prova con trasporto simulato, nessuna email reale |
| Codice QR | Immagine, videocamera e indirizzo. Decodifica di un QR generato e prova su segnale corrispondente. Non provata una vera etichetta con webcam |
| Tema | Chiaro, scuro e automatico. Controllo di contrasto su ogni riga del selettore del periodo e verifica della finestra compatta |
| Lingua | Le cinque lingue dell'originale e la lingua di sistema sono selezionabili. Test di cambio e riapertura, nomi invariati. Alcuni testi secondari, diagnostica e guida restano in italiano |
| Informazioni, assistenza, registrazione | Guida locale, impostazioni Windows e collegamenti del produttore. Nessun invio, registrazione o avvio di MSI senza azione dell’utente |

### Wi-Fi e servizi del produttore

| Percorso | Risultato e limite |
|---|---|
| Identificazione | `g5.f` e `h4.e.h` identificano TP361, TP371, TP371S e TP3711. `E3.n.a` nella vista Wi-Fi accetta anche annunci Bluetooth dello stesso indirizzo. Prove Windows con annunci sintetici |
| Interrogazione remota | `WiFiDeviceChartActivity.c0` e `k5.t.i` usano l'identificativo cloud e una sessione TempPro. Il servizio separa i canali 73 e 75. Il client Windows non si autentica al servizio privato |
| Archivi | `o5.k.e` recupera gli archivi, `o5.i.a` apre lo ZIP e `o5.k.c` interpreta i campi. Implementata l'importazione locale dei canali con istanti uguali, senza attribuire al valore una data dell'altro canale. Provata con ZIP ricostruito. Importabili anche i CSV e le tabelle Android DeviceBean e HumitureBean |
| Account e funzioni remote | Creazione, login e recupero account, associazione alla rete, gestione e condivisione cloud, frequenza di caricamento, eliminazione dati remoti, messaggi del produttore e aggiornamento firmware restano nell'originale. Il collegamento a MSI è solo un accesso esplicito all’app originale. L'emulatore non offre il Bluetooth richiesto per la configurazione iniziale |
| Firmware | L’APK contiene controlli di versione ed esclude in alcuni percorsi l’OTA BLE del TP371S. Non è stato installato firmware. Nessun dispositivo Wi-Fi associato disponibile per la verifica |

Le fonti di prova locali sono l'APK Android 4.6 build 96, le schermate XML della prova su Android 35, le analisi REA, i pacchetti Bluetooth raccolti il 21 dicembre e i test riproducibili in `tests/`. I file dei sensori e dell'APK rimangono separati dal repository. Il sito ufficiale offre [assistenza](https://temppro.com/pages/faq), [registrazione](https://temppro.com/pages/product-registration) e [informazioni su TP371](https://temppro.com/products/tp371-wifi-hygrometer-thermometer).

## Verifiche storiche della serie 2.2

Il collaudo della versione 2.2 comprendeva 134 test superati. Al riavvio ha importato altri 17 campioni per ognuno dei tre dispositivi, senza lacune o conflitti nel trasferimento. Il confronto con la copia precedente ha ritrovato tutte le 97.448 osservazioni. Controllo di integrità SQLite riuscito.

### Orologio e allineamento nella versione 2.2.1

Il 22 dicembre 2026 Windows ha riportato 206 ms di scarto. Le tre richieste di invio dell'ora hanno ricevuto risposta. Le interrogazioni al secondo hanno osservato tre avanzamenti consecutivi al secondo 00 per ciascun termometro. La risposta Bluetooth non consente di leggere le cifre sul display fisico.

Una regolazione può modificare anche il numero di minuti conservati al passaggio. Due dei tre dispositivi hanno restituito una registrazione in meno, mentre il terzo ha conservato una sequenza continua. Nella 2.2 ciò aveva fatto riapparire 6.929 campioni in posizioni adiacenti su un dispositivo e aveva fatto rifiutare una seconda importazione. L'informazione del secondo di aggiornamento da sola non risolve questo caso.

La 2.2.1 memorizza per dispositivo il confine confermato, confronta le ipotesi di continuità e di un salto con la sequenza già nota e conserva gli intervalli precedenti. L’ora effettiva usata per la transizione è il primo minuto completo dopo il comando, quando i successivi riscontri confermano il secondo 00 e la sequenza è univoca. Si tratta di una ricostruzione del confine. In assenza di prova sufficiente, l’importazione resta in attesa. Il registro conserva le osservazioni reali del PC anche quando manca la registrazione interna dello stesso minuto.

La ricostruzione è stata prima verificata su copia, poi applicata al registro con controllo transazionale e copia anteriore. Le 22.664 letture dirette preesistenti sono rimaste identiche. Il riscontro separato di un vecchio blocco da 17 ha consentito di riconoscere una differenza di un minuto. La successiva lettura integrale ha verificato nel registro attivo le 75.704 coppie di temperatura e umidità, in ordine e senza conflitti. Superati 139 test, controllo SQLite e verifica dei riferimenti.
