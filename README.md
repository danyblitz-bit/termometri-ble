# Termometri BLE 2.5.0 per Windows

**Un’alternativa a TempPro Sensor per Android per chi vuole leggere i termometri direttamente dal PC.** L’app usa il Bluetooth Low Energy di Windows per mostrare temperatura, umidità e batteria, recuperare la memoria dei sensori e inviare avvisi. Per i modelli Bluetooth compatibili bastano il PC e i termometri, senza telefono, emulatore Android o account TempPro.

**[Scarica Termometri BLE 2.5.0 per Windows x64 (.exe)](https://github.com/danyblitz-bit/termometri-ble/releases/download/v2.5.0/Termometri-BLE-2.5.0-Windows-x64.exe)**

**Novità della 2.5.0** · Se si rompe un termometro, apri **+ Aggiungi** e premi **Sostituisci…** accanto a quello nuovo. Scegli la stanza e il minuto del cambio. Il nome, le soglie, gli avvisi e lo storico restano insieme. [Guarda i passaggi](docs/README.md#sostituzione-di-un-termometro).

Basta aprire il file scaricato. Python, l’interfaccia grafica e le librerie Bluetooth sono inclusi. Non servono installazione, account o privilegi amministrativi per usare il programma.

[Release 2.5.0 e SHA-256](https://github.com/danyblitz-bit/termometri-ble/releases/tag/v2.5.0) · [Avvio rapido](#avvio-rapido) · [Guida completa](GUIDA.md) · [Confronto con TempPro Sensor 4.6 e verifiche](VERIFICA_FUNZIONI.md)

![Termometri BLE su Windows con tre sensori, stato delle batterie e grafici di temperatura e umidità nelle ultime 24 ore](docs/termometri-ble.png)

*Schermata dell’app con dati dimostrativi. I valori e gli identificativi sono simulati.*

## Perché il grafico può mostrare più dettagli

Il termometro trasmette valori in diretta e conserva nella propria memoria una coppia di temperatura e umidità per minuto. **Termometri BLE combina entrambe le fonti in un’unica curva.** È utile perché un cambiamento può avvenire fra due registrazioni della memoria.

Nella prova con TempPro Sensor 4.6 per Android, il dato in diretta aggiornava il valore visualizzato e il grafico seguiva lo storico scaricato. Nell’app Windows anche le variazioni ricevute nel frattempo entrano nel registro. Ecco un esempio illustrativo con un sensore che aggiorna la memoria al secondo 07.

| Orario | Origine | Temperatura |
|---|---|---:|
| 08:15:07 | Memoria del sensore | 16,6 °C |
| 08:15:26 | Segnale Bluetooth ricevuto dal PC | 16,5 °C |
| 08:15:44 | Segnale Bluetooth ricevuto dal PC | 16,2 °C |
| 08:16:07 | Memoria del sensore | 16,4 °C |

Con i soli due campioni della memoria si vede un calo da 16,6 a 16,4 °C. La curva completa mostra anche **il minimo di 16,2 °C e la successiva risalita**. Quel minimo è stato ricevuto dal PC. Tracciare una linea tra i soli valori iniziale e finale non permetterebbe di ricostruirlo.

### Come vengono determinati gli orari

- **In diretta**, il PC usa l’ora dell’annuncio che contiene la misura. Una risposta di scansione più recente può aggiungere il nome del sensore senza spostare la lettura. Durante una connessione Bluetooth acquisisce anche le notifiche istantanee del dispositivo.
- **Per la memoria interna**, i modelli provati restituiscono una sequenza ordinata di campioni senza l’ora individuale. L’app interroga una breve porzione della memoria circa una volta al secondo e osserva quando compare una nuova registrazione. Richiede almeno tre avanzamenti coerenti e controlla la sequenza con due letture complete.
- **Ogni termometro ha i propri intervalli temporali.** L’app ripete il controllo periodicamente e dopo la regolazione dell’orologio. Se cambia il secondo di aggiornamento, conserva i riferimenti precedenti. Gli orari più vecchi della prima verifica restano indicati come stimati.
- **I download successivi vengono confrontati con le misure già presenti.** Riscaricare una sequenza non moltiplica i punti. Le osservazioni distinte nello stesso minuto rimangono disponibili. Un cambio dell’orologio può far saltare una registrazione e l’app verifica anche questa eventualità.
- **Le lacune rimangono riconoscibili.** L’interpolazione facoltativa è tratteggiata, solo sul grafico. Non produce nuove misure, non genera avvisi e non modifica estremi o CSV.

Il vantaggio riguarda il **dettaglio temporale delle osservazioni**. La precisione fisica di temperatura e umidità dipende dal sensore. Il secondo verificato indica quando il dato è diventato leggibile via Bluetooth. A PC spento o fuori portata si possono recuperare solo i campioni ancora conservati dal termometro.

**Riscontro sul campo.** Dopo una sincronizzazione dell’ora, abbiamo confrontato le tre memorie con il registro Windows. Tutte le **75.704 coppie di temperatura e umidità** corrispondevano nello stesso ordine. Il controllo verifica la conservazione dei dati e l’allineamento della sequenza. Non è una calibrazione contro uno strumento di riferimento.

## Cosa puoi fare dal PC

| Funzione | Come usarla |
|---|---|
| Monitoraggio | Tieni più sensori nella stessa finestra. Controlla temperatura, umidità, batteria, segnale, indice di calore e comfort. |
| Storico automatico | L’app scarica la memoria dei modelli compatibili quando li aggiungi e recupera i minuti mancanti all’avvio e al ritorno del segnale. |
| Ripristino | In **Termometri vicini**, un sensore rimosso ha il pulsante **Ripristina**. La raccolta riparte solo dopo la conferma. |
| Avvisi | Imposta limiti indipendenti e ricevi notifiche di batteria scarica e perdita di segnale. **Messaggi** conserva gli avvisi anche se Windows li silenzia. |
| Sostituzione | Con **Sostituisci…** puoi continuare il registro della stanza anche se il vecchio termometro è spento o rimosso. Per tornare indietro usa **Registro → Annulla ultimo cambio**. |
| Archivio pluriennale | Consulta il calendario, i minimi e i massimi. Puoi sostituire un termometro e conservare lo storico della stanza. |
| Importazione ed esportazione | Importa archivi TempPro compatibili ed esporta uno o più registri per periodo e frequenza, con CSV, ZIP o email. |
| Copie di sicurezza | I dati restano sul PC in SQLite. L’app crea copie locali automatiche e permette di salvarne una su un altro disco. |

## Compatibilità

| Dispositivi | Livello di verifica |
|---|---|
| **TempPro TP350S e TP351S** | Provati fisicamente con tre termometri. Lettura in diretta, storico, sincronizzazione dell’ora e confronto delle sequenze. Gli avvisi funzionano sul PC. Su questi modelli il cicalino è indisponibile. |
| Altri modelli BLE e stazioni multicanale | Decodifica provata con pacchetti simulati. La compatibilità fisica e lo storico dipendono da modello e firmware. |
| TP361, TP371 e TP371S | Supporto sperimentale per annunci BLE compatibili e importazione di archivi Wi-Fi. Nessuna prova su un dispositivo Wi-Fi fisico. |

Termometri BLE è un progetto indipendente. Per configurare la rete Wi-Fi, amministrare un account TempPro, condividere dispositivi sul cloud o aggiornare il firmware occorre ancora l’app del produttore. L’APK Android non è incluso.

## Avvio rapido

Su un PC Windows x64 con Bluetooth Low Energy, scarica [Termometri-BLE-2.5.0-Windows-x64.exe](https://github.com/danyblitz-bit/termometri-ble/releases/download/v2.5.0/Termometri-BLE-2.5.0-Windows-x64.exe) e avvialo con un doppio clic. Puoi tenerlo nella cartella che preferisci. I file ZIP denominati *Source code* nella pagina delle release sono destinati a chi lavora sui sorgenti.

1. Accendi i termometri e attiva il Bluetooth del PC. Al primo avvio si apre **Termometri vicini**. Se ne usi già altri, scegli **+ Aggiungi**.
2. Confronta modello, codice e valori con il display. Spunta uno o più termometri e premi **Aggiungi**. L’app scarica lo storico disponibile, un sensore alla volta. Il QR è facoltativo.
3. Fai clic sul nome per rinominarlo. In **Nome e avvisi** puoi impostare le soglie e provare la notifica di batteria scarica.
4. Lascia l’app aperta, anche ridotta a icona, per conservare le variazioni in diretta.

Il registro si trova in `%LOCALAPPDATA%\Termometri BLE\storico.sqlite3`. Per trasferirlo o salvarlo mentre l’app è aperta, usa **Registro → Salva una copia di tutti i registri**.

Puoi aprire il logo e i [contatti di Odd Studios](GUIDA.md#contatti-di-odd-studios) sotto l’elenco dei sensori.

## Aggiornamenti automatici con conferma

Dalla versione 2.3.0, l’app controlla all’avvio l’ultima release stabile di questo repository. Puoi controllare anche da **Strumenti → Cerca aggiornamenti…**. Se c’è una versione nuova, scegli **Aggiorna e riavvia** oppure **Più tardi**. L’EXE viene scaricato solo dopo il consenso. Il programma verifica la firma del progetto e il contenuto del download, prova il nuovo eseguibile con dati temporanei e aspetta che siano concluse le comunicazioni Bluetooth in corso. Mantiene il percorso del file, il registro e le preferenze.

Se usi una versione precedente alla 2.3.0, [scarica una prima volta la versione corrente](https://github.com/danyblitz-bit/termometri-ble/releases/download/v2.5.0/Termometri-BLE-2.5.0-Windows-x64.exe) e avviala dopo aver chiuso la precedente. Per gli aggiornamenti successivi usa una cartella scrivibile dal tuo account, ad esempio una cartella personale. Chi avvia dai sorgenti riceve il collegamento alla release e mantiene intatti i sorgenti.

**Firma e avvisi Windows.** L’EXE è firmato con un certificato autoemesso dal progetto. L’applicazione usa la chiave pubblica incorporata per verificare la firma di ogni aggiornamento. Il certificato non attesta l’identità del produttore presso un’autorità pubblica. Windows può mostrare un avviso al primo avvio. Consulta la [spiegazione di Microsoft su SmartScreen](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation) e le [impronte della versione pubblicata](https://github.com/danyblitz-bit/termometri-ble/releases/tag/v2.5.0).

## Avvio dai sorgenti

Servono Windows con Bluetooth LE attivo, Python 3.13 e [uv](https://docs.astral.sh/uv/). Il repository contiene il codice sorgente. Puoi [scaricare lo ZIP](https://github.com/danyblitz-bit/termometri-ble/archive/refs/heads/main.zip) ed estrarlo, oppure clonare il progetto con Git.

```powershell
git clone https://github.com/danyblitz-bit/termometri-ble.git
cd termometri-ble
```

Dalla cartella che contiene `pyproject.toml`, esegui in PowerShell quanto segue.

```powershell
uv sync --frozen
.\.venv\Scripts\pythonw.exe .\Termometri.pyw
```

## Verifiche per chi sviluppa

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

I test usano dati sintetici e non richiedono i termometri di casa. La [guida](GUIDA.md) descrive i formati, i controlli dell’orologio e il ripristino delle copie. Il [confronto per funzione](VERIFICA_FUNZIONI.md) distingue le prove sui dispositivi reali dalle simulazioni e dai comportamenti osservati nell’app Android.

Per creare e collaudare un nuovo eseguibile segui la [procedura di compilazione Windows](packaging/windows/README.md).
