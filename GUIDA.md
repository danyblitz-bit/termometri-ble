# Guida a Termometri BLE 2.5.0 per Windows

[Release 2.5.0](https://github.com/danyblitz-bit/termometri-ble/releases/tag/v2.5.0) · [Presentazione e avvio rapido](README.md) · [Confronto e verifiche](VERIFICA_FUNZIONI.md)

Lettore Windows per **TempPro TP350S e TP351S**. Richiede Bluetooth LE attivo sul PC per i termometri Bluetooth. Usa le trasmissioni periodiche dei sensori senza abbinamento o account.

## Usare l’eseguibile Windows

Scarica [Termometri BLE per Windows x64](https://github.com/danyblitz-bit/termometri-ble/releases/download/v2.5.0/Termometri-BLE-2.5.0-Windows-x64.exe) e apri il file con un doppio clic. Il primo avvio può richiedere qualche secondo perché il programma prepara i componenti in una cartella temporanea. Usa il Bluetooth del PC e lo stesso registro locale della versione avviata dai sorgenti.

Se il programma è già aperto, un secondo avvio richiama la finestra esistente. Per conservare una copia del registro usa **Registro → Salva una copia di tutti i registri**.

## Aggiungere i termometri via Bluetooth

1. Attiva il Bluetooth del PC e accendi i termometri. Al primo utilizzo si apre **Termometri vicini**. Con sensori già presenti, scegli **+ Aggiungi** in alto oppure **Strumenti → Aggiungi termometri…**. Il numero sul pulsante comprende i nuovi sensori rilevati e quelli che puoi ripristinare.
2. Attendi il primo segnale. La ricerca è continua. Confronta modello, codice breve, temperatura e umidità con il display. Se hai due termometri uguali, avvicinane uno al PC e controlla la potenza del segnale. Passa il puntatore sulla scheda per vedere l’indirizzo Bluetooth.
3. Spunta una o più schede e premi **Aggiungi**. Il numero tra parentesi indica quanti termometri hai scelto. **Con storico** indica che l’app può richiedere la memoria. **Solo diretta** indica che l’app registra le misure ricevute dal PC.
4. Per i modelli con storico il primo download parte automaticamente, un dispositivo alla volta. Se il segnale non è più recente, la scheda resta in attesa del prossimo annuncio. La scelta rimane memorizzata anche se chiudi il programma prima della fine del download.

Per i nuovi dispositivi l’anteprima resta in memoria durante la ricerca. Fino alla conferma l’app non scrive nel registro, non genera avvisi e non avvia connessioni con quei sensori. Gli altri termometri continuano a registrare. Un risultato scompare dopo 90 secondi senza segnale. Puoi usare **Riavvia scansione** per ripartire con un elenco vuoto. Il QR è facoltativo.

I termometri già in elenco restano disponibili dopo l’aggiornamento.

## Ripristinare un termometro rimosso

**Strumenti → Gestisci termometri… → Rimuovi dalla lista** sospende la raccolta e gli avvisi. Il registro, il nome e le preferenze rimangono sul PC.

1. Accendi il termometro e scegli **+ Aggiungi**. Se hai rimosso l’ultimo dispositivo, **Termometri vicini** è già aperto.
2. Attendi il prossimo segnale Bluetooth. Cerca il nome salvato e la dicitura **Rimosso · Storico conservato**. Un dispositivo nuovo ha invece una casella da spuntare.
3. Premi **Ripristina** sulla scheda. Ritrovi le misure, i limiti e le opzioni degli avvisi. La sola comparsa nella ricerca lascia la raccolta sospesa.

Il riconoscimento usa l’indirizzo Bluetooth completo, l’eventuale canale e il modello. Se il termometro ha una memoria compatibile, l’app recupera i campioni ancora disponibili dall’ultima sincronizzazione. Se il segnale si è interrotto, attende il prossimo annuncio. Le variazioni trasmesse solo in diretta durante l’assenza non sono recuperabili.

Puoi anche usare **Strumenti → Gestisci termometri… → Ripristina** senza attendere il segnale. Se hai comprato un altro dispositivo, usa **Sostituisci…** sulla scheda di quello nuovo. Il vecchio termometro sostituito rimane escluso dalla ricerca per preservare la continuità dello storico della stanza.

## Controllare e installare un aggiornamento

La prima versione con aggiornamenti integrati è la 2.3.0. All’avvio l’app controlla in background le release pubbliche di GitHub. La richiesta non include nomi dei sensori, misure o indirizzi Bluetooth. Se manca la connessione, la registrazione continua e puoi riprovare con **Strumenti → Cerca aggiornamenti…**. Le anteprime e le versioni già installate non vengono proposte.

- **Più tardi** lascia la versione attuale e ripropone il controllo al prossimo avvio.
- **Aggiorna e riavvia** scarica il pacchetto in una cartella temporanea accanto all’EXE. Puoi annullare prima del riavvio. La verifica riguarda la firma del progetto, la versione, la dimensione, l’impronta SHA-256 e una prova di avvio in un profilo temporaneo.
- L’app attende la fine delle operazioni Bluetooth, si chiude e riparte dallo stesso percorso. Se la nuova versione si chiude prima di confermare l’avvio, viene tentato il ripristino automatico della precedente. Il programma non richiede elevazione. Se la cartella è protetta, sposta l’app in una cartella personale.
- Il nome del file rimane invariato anche se contiene il numero della prima versione scaricata. La versione effettiva compare in **Strumenti → Guida e informazioni…**.
- La firma del progetto è autoemessa e non elimina gli avvisi di Windows. Non occorre aggiungere certificati agli archivi di fiducia del sistema.

## Contatti di Odd Studios

Fai clic su **Odd Studios** in fondo alla colonna dei sensori oppure in **Strumenti → Guida e informazioni…**. Puoi vedere la versione dell’app, ridimensionare la finestra o fare clic sul logo per ingrandirla e riportarla alla dimensione precedente. Premi **Esc** per chiuderla.

Seleziona **8odd.studios8@gmail.com** per aprire un nuovo messaggio nel programma di posta predefinito. Se preferisci usare la posta sul web, scegli **Copia indirizzo**. L’app non invia messaggi né allega il registro automaticamente.

## Avvisi e sensori

Il pulsante **Nome e avvisi** raccoglie nome, soglie, stato della batteria, suono e orologio del sensore selezionato. Il comando **Messaggi** nella barra principale mostra il registro delle notifiche, anche quando Windows ne impedisce la visualizzazione. Fai doppio clic su una notifica per aprire il sensore.

- **Avvisi dell’app** controlla le soglie di temperatura e umidità. Ciascun valore avvisa una volta fuori intervallo. Il rientro, inclusa l'uguaglianza con il limite, riattiva solo quella misura. Le soglie vuote sono facoltative e disattivate. Il cambio di unità mantiene i limiti impostati.
- **Avvisa se la batteria è scarica** è indipendente e attivo di default. I livelli Bluetooth 0, 1 e 2 indicano rispettivamente carica bassa, media e alta. Una carica sconosciuta non viene considerata né bassa né prova di sostituzione. L'avviso compare una volta per episodio e resta nella cronologia. Il pulsante di prova non registra misure né falsi eventi. Il suono aggiuntivo dell'app e le impostazioni di notifica di Windows si regolano separatamente.
- **Avvisa dopo 3 minuti senza segnale** è facoltativo e si attiva dopo la prima ricezione in diretta.
- Il cicalino è disabilitato sui TP350S e TP351S, come nell'originale. Nessuna lettura delle soglie è necessaria su questi apparecchi. Quando un modello consente questa funzione, il pannello usa gli stessi quattro campi e richiede lettura, conferma e verifica.
- **Strumenti → Importa da TempPro Sensor** legge CSV prodotto dall'app, archivi Wi-Fi ZIP con canali 73 e 75 e copie SQLite di TempPro con DeviceBean e HumitureBean. Per il CSV e lo ZIP indica il dispositivo di origine e verifica sempre l'intervallo. Quando il file non contiene un identificativo non è possibile dedurlo dai valori. Importare una copia Android completa e coerente. Le righe di riempimento sono escluse. Le importazioni non scatenano avvisi retroattivi.
- I modelli Wi-Fi TP361, TP371 e TP371S possono essere letti attraverso annunci compatibili quando trasmettono in Bluetooth. Il servizio remoto del produttore richiede un account associato a un dispositivo. La sincronizzazione remota diretta non è attiva. Le eventuali sorgenti locali generiche configurate nelle versioni precedenti hanno una voce separata.

## Sincronizzazione e strumenti

Se tra due annunci Bluetooth manca un minuto intero, per esempio tra le 10:14:48 e le 10:16:03, il primo annuncio al rientro avvia il recupero del minuto saltato e degli altri campioni disponibili dall’ultima sincronizzazione. Funziona anche se i valori sono identici, l’avviso di assenza è spento o il PC era in sospensione. Se il Bluetooth è occupato, ogni termometro attende il suo turno una sola volta. Il grafico del sensore selezionato si aggiorna mantenendo il periodo scelto.

**Al risveglio del PC** Windows può consegnare insieme annunci ricevuti in momenti diversi. Termometri BLE usa l’orario dell’evento Bluetooth che contiene la misura. Un annuncio consegnato con oltre dieci secondi di ritardo, oppure con un orario precedente a quello della lettura già visualizzata, completa il registro senza modificare il valore in diretta, generare avvisi o avviare connessioni. Il primo annuncio recente attiva il normale recupero. Questa distinzione riguarda la tempestività della consegna e non dipende dal valore di temperatura o umidità.

La correzione vale per le nuove ricezioni. Per annunci registrati dalle versioni precedenti senza l’ora originale di Windows non è possibile ricostruire automaticamente il secondo esatto.

Il recupero richiede una prima sincronizzazione riuscita o l’aggiunta esplicita del dispositivo. Può ricostruire solo i campioni ancora nella memoria del termometro. Le variazioni trasmesse soltanto in diretta mentre il PC era fuori portata restano sconosciute.

La prima lettura richiede fino a 28.800 campioni. Ai successivi avvii o con **Scarica storico**, l’app chiede i minuti passati dall’ultima registrazione scaricata per quel termometro. Usa il secondo verificato quando disponibile. Le letture in diretta non fanno avanzare questo riferimento. Se il registro è già aggiornato, il download viene evitato. Le verifiche periodiche del secondo continuano a confrontare due letture complete. Durante una connessione GATT, le notifiche istantanee del termometro entrano nello stesso registro con l’ora di ricezione. La scritta **GATT** indica la provenienza di una misura senza potenza del segnale.

Accanto all’ultima lettura compare l’indice di calore. La regola adottata usa la temperatura misurata sotto 80 °F, la [regressione di Rothfusz](https://www.weather.gov/ctp/heat) tra 80 e 112 °F e indica un valore non disponibile oltre tale intervallo. La fascia di comfort scelta va dal 40 al 60 % di umidità relativa, estremi inclusi.

### Strumenti

- In **Nome e avvisi**, seleziona l'invio dell'ora e salva. L'app attende che Windows confermi una sincronizzazione recente con uno scarto entro 250 ms, quindi invia una volta l'ora locale in formato 24 ore. Puoi annullare una richiesta in attesa o consultarne l'esito nello stesso pannello. Dopo l'invio il programma ricontrolla il secondo di avanzamento della memoria, conservando gli intervalli precedenti.
- **Esporta…** permette di scegliere uno o più registri e giorni interi inclusi. Al minuto mantiene le osservazioni e gli orari. Gli intervalli maggiori raggruppano i minuti dal principio del periodo, separatamente per dispositivo fisico, con medie dei valori di riferimento e minimi e massimi osservati. Per inviare serve un server SMTP con TLS o STARTTLS e autenticazione. Verifica il destinatario prima di confermare. La password non viene salvata. La modalità **Formato TempPro** salva la prima misura di ogni intervallo in quattro colonne secondo l'unità scelta. Produce un file per termometro, raccolti in uno ZIP sul disco oppure allegati individualmente per email. Per importare i file di uno ZIP creato dal client Windows, estrai i singoli CSV. L'importazione ZIP diretta è dedicata al diverso formato interno del produttore.
- **Interpola i vuoti fino a un’ora** mostra nel grafico di dettaglio un tratteggio tra due osservazioni con almeno un minuto intero mancante e distanza massima di 60 minuti. Al passaggio del mouse i valori stimati sono indicati come interpolati. La funzione parte disattivata ed è solo grafica. Registro, CSV, estremi e avvisi usano le misure ricevute.
- **Tema** offre Chiaro, Scuro e Automatico. Automatico segue Windows.
- **Aggiungi da QR** è facoltativo e legge l’indirizzo Bluetooth del termometro da un’immagine, dalla fotocamera o dal testo incollato. Attende un annuncio corrispondente prima di collegarsi e conserva la richiesta anche al riavvio. Non apre URL.

### Compatibilità

Oltre ai due modelli provati fisicamente, il lettore riconosce annunci C2 compatibili di TP349, TP357, TP357S, TP358, TP358S, TP359, TP359S, TP393, TP397 e TP59. Il download sulle ulteriori varianti S richiede lo stesso servizio GATT e formato storico. Queste estensioni sono state provate con pacchetti sintetici.

La compatibilità aggiuntiva delle stazioni con più canali e dei formati di rete è provata con casi sintetici ricostruiti dall'APK. Consulta [le evidenze per funzione](VERIFICA_FUNZIONI.md).

## Uso

- Avvia **Termometri BLE** dalla cartella del progetto o dal collegamento che hai creato. A ogni avvio l’app aggiorna automaticamente lo storico dei termometri già sincronizzati, uno alla volta. La barra in basso mostra l’avanzamento e poi il totale dei dispositivi aggiornati e delle nuove misure. Puoi cambiare termometro, consultare i grafici o ridurre la finestra mentre scarica. Ripristinare la finestra non ripete la sincronizzazione.
- Confronta temperatura e umidità con il display del termometro. Se due dispositivi indicano valori simili, avvicina un termometro al PC e controlla su quale scheda il segnale diventa più forte. Un valore in dBm più vicino a zero indica un segnale più forte. Il segnale da solo non identifica con certezza la stanza.
- Seleziona un sensore. Fai clic sul nome in alto oppure sul nome nella scheda selezionata. Scrivi il nuovo nome e premi **Invio** per salvarlo oppure **Esc** per annullare. Se lasci il campo con il mouse il nome viene salvato. Per ripristinare il nome originale, svuota il campo e premi Invio. Il nome rimane sul PC.
- Con **Nome e avvisi** puoi anche regolare le soglie. Una soglia vuota è disattivata. Le soglie usano l'unità scelta nella finestra. L’app segnala il superamento delle soglie nella finestra, con un suono e con una richiesta di notifica a Windows. Le impostazioni di Windows possono silenziare suono e notifica.
- Se un termometro è fuori portata o il collegamento Bluetooth si interrompe durante la sincronizzazione iniziale, l’app prosegue con gli altri. Lascia aperta la finestra, anche ridotta a icona. Al primo nuovo segnale valido di quel termometro, l’app recupera automaticamente lo storico appena finisce l’eventuale trasferimento in corso. I sensori già aggiornati non vengono interrogati di nuovo.
- La barra inferiore indica i codici dei termometri in attesa. Se il segnale torna ma la connessione continua a fallire, i nuovi tentativi vengono distanziati e avvengono solo quando arrivano altri segnali validi. Errori di formato e di salvataggio vengono segnalati separatamente. Puoi usare **Scarica storico** per aggiornare subito il dispositivo selezionato o per effettuare la prima sincronizzazione di un sensore già presente da una versione precedente. La sola rilevazione di un segnale nelle vicinanze non avvia connessioni con dispositivi sconosciuti.
- Scegli **Tutto**, uno degli intervalli recenti oppure **Scegli data…** per aprire il calendario. I numeri grandi si riferiscono all’ultima lettura. Grafici, minimi e massimi riguardano il periodo scelto. Passa il puntatore sulla curva per leggere ora e valore.
- Il grafico usa un solo registro cronologico, incluse le variazioni durante lo stesso minuto. Oltre 60 giorni mostra l’intervallo fra minimo e massimo di ogni giornata. Puoi scegliere 1, 3 o 5 anni e **Tutto** per l’intero periodo disponibile. Un giorno senza dati resta vuoto.
- **Esporta…** propone inizialmente tutto il registro selezionato, con una riga per minuto. Il valore di riferimento è l’ultima lettura con ora di ricezione nota, quando disponibile. Le colonne aggiuntive conservano gli estremi, il numero di osservazioni e il dettaglio dei valori nel minuto. Il segno `~` indica un orario stimato. Si usano ora locale con scostamento UTC, °C, separatore punto e virgola e decimali con virgola.
- Puoi ridurre la finestra a icona. Chiudendo l’app, spegnendo il PC o mandandolo in sospensione interrompi la raccolta in diretta. Al successivo avvio il download può colmare il vuoto finché le misure sono disponibili sul dispositivo.

## Gestione, lingua e assistenza

- **Strumenti → Gestisci termometri** permette di rimuovere un sensore dalla raccolta senza perdere le misure e di ripristinarlo anche dopo la chiusura dell’app.
- **Registro → Azzera vista** nasconde i minuti precedenti anche nelle esportazioni. **Ripristina tutto lo storico** li rende nuovamente disponibili. Non cancella la memoria del termometro.
- **Strumenti → Lingua** permette di selezionare italiano, inglese, francese, tedesco, spagnolo o la lingua di sistema. Alcuni testi di servizio, i messaggi diagnostici e la guida locale sono ancora in italiano.
- **Strumenti → Guida e informazioni** contiene i riferimenti ufficiali per assistenza e registrazione, la guida del progetto e le impostazioni notifiche di Windows. Quando il collegamento desktop è presente, offre anche l'apertura esplicita di TempPro Sensor in MSI App Player. Questo avvio non conferisce accesso Bluetooth all'emulatore.

## Quando sostituisci un termometro

Se il vecchio termometro si guasta puoi continuare il registro della stanza con un altro dispositivo. Il vecchio può essere spento, fuori portata o già rimosso dalla lista.

1. Accendi il nuovo sensore e apri **+ Aggiungi**. Se l’elenco è vuoto, **Termometri vicini** è già aperto.
2. Sulla scheda del nuovo dispositivo premi **Sostituisci…**. Puoi usarlo direttamente, senza spuntare la casella e senza aggiungerlo prima.
3. In **Termometro da sostituire**, scegli la stanza del vecchio sensore. Controlla il nome, il modello e il codice. Una stanza rimossa dalla lista è indicata come **Archiviato**.
4. In **A partire dal**, imposta il primo minuto di utilizzo del nuovo termometro nella stanza. Premi **Continua il registro**. Fino alla conferma puoi annullare senza salvare il nuovo dispositivo.

**Esempio.** Se il cambio avviene alle 16:30, il grafico e il CSV usano il vecchio termometro fino alle 16:29 comprese e quello nuovo dalle 16:30. Anche se la memoria del nuovo contiene misure precedenti, queste restano fuori dalla curva della stanza. Le osservazioni originali rimangono nel database. I minuti in cui nessun sensore ha registrato nella stanza possono restare vuoti.

**Impostazioni della stanza.** Il cambio mantiene nome, limiti di temperatura e umidità, attivazione degli avvisi, batteria scarica, assenza del segnale, suono e inizio della vista. Se avevi nascosto una parte dello storico, **Registro → Ripristina tutto lo storico** la rende di nuovo visibile. Puoi sostituire il termometro più volte senza separare i periodi precedenti.

**Dati del dispositivo.** Il modello, l’indirizzo Bluetooth, la carica, la potenza del segnale e i riferimenti temporali restano specifici di ciascun apparecchio. Il nuovo sensore usa il proprio orario di campionamento. Il cambio non invia al dispositivo comandi per l’orologio o il cicalino. La memoria viene richiesta automaticamente se supportata.

**Se hai già aggiunto il nuovo termometro**, seleziona il vecchio, apri **Registro → Cambio di termometro**, scegli un sostituto libero da altri collegamenti, imposta la data e premi **Sostituisci… → Continua il registro**. Il risultato è lo stesso. Due dispositivi con lo stesso nome restano separati finché non confermi un cambio.

**Per annullare**, seleziona il nuovo termometro e scegli **Registro → Annulla ultimo cambio**. I due registri tornano separati. Le modifiche fatte alle impostazioni della stanza restano con la stanza, mentre il sostituto ritrova le sue preferenze precedenti. Se il vecchio era archiviato, torna archiviato. I cambi già effettuati con versioni precedenti alla 2.5.0 conservano le impostazioni esistenti all’aggiornamento.

## Archivio e copie

L’archivio SQLite è in `%LOCALAPPDATA%\Termometri BLE\storico.sqlite3`. Non scade quando il termometro sovrascrive i propri dati. Gli indirizzi completi identificano i dispositivi, i quattro caratteri sullo schermo sono codici brevi. Non esiste un limite in anni per le misure salvate. Serve spazio sul disco.

- In `Backup` accanto al database rimane la copia completa del vecchio formato precedente all’unificazione. La migrazione verifica il numero di minuti e di osservazioni prima di confermare la transazione.
- L’app verifica la copia giornaliera dopo la sincronizzazione e poi ogni ora mentre è aperta. Conserva a rotazione le ultime tre copie giornaliere verificate. La rotazione riguarda solo i file di sicurezza. Ogni copia contiene il registro completo, le preferenze dei dispositivi e i collegamenti.
- In **Registro → Salva una copia di tutti i registri** puoi creare un file SQLite su un disco diverso. Le copie sullo stesso PC non proteggono da un guasto del disco. A programma aperto usa questa funzione perché il file principale da solo può non includere le transazioni recenti del WAL.
- Per ripristinare, chiudi l’app e conserva l’intera cartella originale separatamente. Usa una cartella pulita con il file della copia rinominato `storico.sqlite3`. Evita di accostare un vecchio file WAL alla nuova copia.

## Come si ricostruiscono gli orari

Gli annunci contengono valori correnti e il PC registra l’ora di ricezione. Il download invia coppie di temperatura e umidità una per minuto, dalla più recente alla più vecchia, senza ora individuale. Una richiesta arriva fino a 28.800 campioni, come nell’app Android 4.6. Questo numero non dimostra la capacità della memoria. Non è confermata una paginazione oltre la finestra richiesta. Se una misura è già stata sovrascritta prima di essere ricevuta, l’app non può ricrearla.

Il registro conserva le osservazioni distinte nello stesso minuto e non somma due volte una serie riscaricata. La sincronizzazione controlla lunghezza e integrità e confronta l’impronta di un tratto già noto. Dopo la prima verifica usa il secondo verificato di quel dispositivo per individuare l'ultimo minuto disponibile e posizionare i campioni storici nel grafico e nel CSV. Le letture in diretta mantengono il proprio orario di ricezione.

### Registro → Orari per intervallo

**Controllo diretto dello storico.** Per ciascun termometro sincronizzato, ogni 12 ore dall'ultima verifica valida l'app controlla quando un nuovo record diventa visibile via Bluetooth. La finestra può essere ridotta a icona. A programma chiuso il controllo attende la successiva apertura. Il calendario delle verifiche rimane nel database e segue l'indirizzo del dispositivo, anche dopo una rinomina.

L'app controlla le scadenze ogni 30 secondi e interroga un solo termometro attivo alla volta, quando i download ordinari sono terminati. Legge lo storico completo, poi gli ultimi 40 campioni una volta al secondo fino a tre avanzamenti coerenti, per un massimo di 246 richieste brevi. Confronta la sequenza con una lettura completa finale, che aggiorna anche il registro. La connessione può sospendere temporaneamente gli annunci in diretta di quel dispositivo. Se manca il segnale o il confronto è inconcludente, conserva la verifica valida precedente e riprova dopo almeno un'ora, quando il termometro è raggiungibile.

Il secondo mostrato è quello della prima interrogazione aggiornata, riassunto su più passaggi. La fascia indica i limiti osservati fra l'invio dell'ultima richiesta con i vecchi valori e la ricezione della prima risposta nuova. Il confronto segnala una variazione quando le fasce successive non si sovrappongono, anche al passaggio da 59 a 00. Se si sovrappongono, le due prove sono compatibili. Il momento di disponibilità è il riferimento scelto per il grafico e può differire dall'istante fisico della misura.

Di norma una verifica valida si applica dal minuto del primo avanzamento osservato nella prova. Dopo un invio dell’ora, quando il secondo 00 è confermato e la sequenza è univoca, il nuovo intervallo decorre dal primo minuto completo successivo al comando. L’app confronta la sequenza con lo storico noto per riconoscere un eventuale minuto saltato. I campioni precedenti conservano la posizione originale. Ad esempio, con un cambio da 10 a 12 al minuto 15:30, il grafico mostra il campione delle 15:29:10 e poi quello delle 15:30:12. La regola vale anche per i download tardivi. La tabella indica gli intervalli verificati in ordine cronologico inverso. Le conferme consecutive dello stesso secondo sono raggruppate. Una verifica fallita non modifica gli orari. Il primo avvio della versione 1.6 applica i controlli validi già presenti dopo aver salvato una copia in `Backup/prima-secondi-verificati.sqlite3`.

**Stima limitata ai periodi precedenti la prima verifica di ciascun dispositivo.**

Gli intervalli vanno da mezzanotte a mezzogiorno e da mezzogiorno a mezzanotte, in ora locale. Non si spostano con l’orario del download. Ogni intervallo è limitato ai minuti con copertura comune e si spezza se fra due minuti confrontabili passano più di tre minuti. Le interruzioni lunghe e i giorni precedenti alle prime osservazioni del PC non ricevono il secondo di un’altra fascia. La tabella mostra i tratti confrontabili, anche per gli eventuali dispositivi precedenti della stanza.

Si cerca la corrispondenza esatta di temperatura e umidità con l’ultimo annuncio noto, esaminando scarti da −180 a +180 secondi. Per un intervallo si usa il secondo 59 come riferimento numerico di ciascun minuto. Il secondo stimato deve cadere nello stesso minuto. La stima usa i primi due terzi dei campioni confrontabili ed è verificata sull’ultimo terzo, controllando separatamente i cambi di valore. La colonna Metodo riporta gli accordi e il totale della verifica per le stime valide. Anche una percentuale elevata può essere insufficiente se i valori variano poco o gli orari sono ambigui.

Una fascia senza prove sufficienti resta al minuto. Il grafico omette i secondi nel suggerimento e il CSV indica `~min` invece di un secondo inventato. `~00s` è riservato a una stima valida del secondo zero. Il primo avvio della versione 1.4 salva una copia in `Backup/prima-intervalli.sqlite3` e ricalcola le stime del vecchio archivio. In seguito si rivalutano solo le fasce interessate da nuovi campioni. Gli istanti di ricezione del PC rimangono invariati.

La curva segue gli orari. Per due valori diversi con lo stesso secondo, usa l’ordine che riduce i salti rispetto ai due punti adiacenti se entrambi sono vicini. Non crea valori intermedi né elimina una reale inversione. Un punto identico allo stesso istante è visualizzato una sola volta. Le lacune superiori a 180 secondi interrompono la curva di dettaglio. Le misure importate non generano avvisi retroattivi. La batteria è indicativa.

## Sviluppo su Windows

Usare Python 3.13 con uv, dalla radice del progetto.

```powershell
uv sync --frozen
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\pythonw.exe .\Termometri.pyw
```

Per creare un collegamento usare come destinazione il pythonw.exe dell’ambiente con il percorso assoluto di Termometri.pyw tra virgolette come argomento. Impostare la cartella di avvio sulla radice del progetto.

- `protocol.py` ricompone i campi produttore esposti da Windows. Accetta solo i modelli e i formati previsti, esclude dati non validi o in conflitto.
- `radio.py` possiede il ricevitore Bleak e il suo ciclo asyncio. Segnala le letture al thread grafico di Qt. Il controllo dello stato del ricevitore WinRT usa un dettaglio interno di Bleak 3.1.0, da ricontrollare prima degli aggiornamenti.
- `archive.py` gestisce SQLite, le preferenze per sensore e l’esportazione. La finestra possiede la connessione principale. `backups.py` usa una connessione separata per copiare e verificare il database.
- `history.py` definisce la richiesta, la ricomposizione e la validazione della risposta. `sync.py` isola la sessione GATT dal thread grafico, con verifica dell’indirizzo e del modello. `sensor_store.py` importa atomicamente e conserva provenienza, scarti e incertezze.
- `sync_batch.py` gestisce la sequenza dei termometri, il riepilogo e il recupero dei dispositivi mancanti. Gli annunci BLE già elaborati dal ricevitore riattivano soltanto indirizzi e modelli in attesa, una volta per dispositivo. La finestra avvia il trasferimento successivo dopo il risultato di quello in corso.
- `cadence.py` verifica gli avanzamenti e conserva gli intervalli osservati nella tabella `update_checks`. Le date degli ultimi tentativi sono in `check_attempts`. Il trasporto è condiviso con il download ordinario in `sync.py`.
- `intervals.py` delimita i periodi confrontabili e salva le stime e le prove nella tabella `timing_windows`. Le variazioni e i minuti rimangono in `measurements`.
- `verified.py` ricostruisce i periodi di validità dagli avanzamenti confermati in `update_checks`. Il controllo, la decorrenza e il relativo download vengono salvati in un’unica transazione.
- `window.py`, `preferences.py`, `widgets.py` e `charts.py` gestiscono la presentazione, le soglie e il disegno dei grafici. `app.py` gestisce l’istanza singola e i percorsi locali.

- `storage.py` contiene lo schema unico, `upgrade.py` la conversione iniziale, `timing.py` l’allineamento, `daily.py` la vista degli estremi e `register.py` le successioni tra sensori. `register_dialog.py` consente la gestione dalla finestra.

La verifica del formato si basa su pacchetti reali e sul comportamento del ricevitore di TempPro Sensor 4.6. Riscontro indipendente per la famiglia TP35x nel [parser pubblico thermopro-ble](https://github.com/Bluetooth-Devices/thermopro-ble/blob/main/src/thermopro_ble/parser.py). I test del repository usano esempi sintetici. Le prove reali, i dati di casa e l’APK restano fuori dal repository.
