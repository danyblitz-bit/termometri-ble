# Termometri BLE 2.5.0 · Compilare e verificare l’eseguibile Windows

La [release 2.5.0](https://github.com/danyblitz-bit/termometri-ble/releases/tag/v2.5.0) contiene l’applicazione pronta all’uso. Queste istruzioni servono per ricostruirla dai sorgenti con Windows x64, Python 3.13 x64 e uv.

## Compilazione

Dalla radice del progetto apri PowerShell ed esegui i comandi seguenti.

```powershell
uv sync --frozen --group build
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
.\.venv\Scripts\python.exe packaging\windows\build.py
```

La versione è letta da `pyproject.toml`. Prima di compilare, il controllo `tests/test_release_version.py` verifica che versione del programma, dipendenze bloccate, intestazioni, collegamenti di release e nomi dei file da scaricare concordino. Nel confronto delle verifiche, aggiungi i risultati della nuova versione e conserva le prove precedenti nello storico. Il programma di compilazione richiama PyInstaller in modalità grafica a file singolo, genera l’icona e le informazioni di versione, raccoglie i componenti nativi e include la guida. Trovi l’eseguibile e le licenze dei componenti in `dist`. I file intermedi rimangono in `build`.

## Verifiche dell’eseguibile

La compilazione avvia automaticamente `verify_windows.py`. Il controllo verifica l’intestazione PE a 64 bit, copia soltanto l’EXE in una cartella temporanea, usa un profilo separato e limita il PATH alle cartelle di Windows. Controlla l’avvio di Qt, la ricerca, l’aggiunta, la rimozione e il ripristino di un sensore con la coda dei download sospesa, i grafici, la presenza del logo e dei contatti di Odd Studios, la lettura di un QR di prova, gli import WinRT, il salvataggio e la riapertura di SQLite e l’esportazione CSV. Con `--ble` richiede anche un annuncio reale con l’orario di ricezione fornito da Windows. Il controllo prova anche la sostituzione fra due sensori simulati e la continuità del registro. Restituisce un riepilogo JSON con impronta e dimensione.

Per ripetere la verifica, usa il primo comando. Il secondo esegue in più una scansione Bluetooth passiva e richiede almeno un sensore compatibile raggiungibile.

```powershell
.\.venv\Scripts\python.exe packaging\windows\verify_windows.py dist\Termometri-BLE-2.5.0-Windows-x64.exe
.\.venv\Scripts\python.exe packaging\windows\verify_windows.py dist\Termometri-BLE-2.5.0-Windows-x64.exe --ble
```

Il test radio non scarica lo storico e non imposta l’ora o gli allarmi. Le modalità diagnostiche `--self-test` e `--self-test-ble` dell’EXE salvano il solo esito in `%LOCALAPPDATA%\Termometri BLE\verifica-avvio.json` nel profilo usato per il test. Il comando Python di verifica crea un profilo temporaneo che rimuove al termine.

## Dipendenze e licenze

Le versioni delle dipendenze sono fissate in `uv.lock`. I testi di licenza nella cartella `licenses` sono quelli di [Qt Base](https://github.com/qt/qtbase/tree/dev/LICENSES) e si riferiscono ai componenti distribuiti sotto tali licenze. Le altre informazioni vengono raccolte dalle distribuzioni Python durante la compilazione. L’archivio `ThirdPartyNotices.zip` allegato alla release consente di consultarle separatamente. Le librerie Qt e PySide6 sono distribuite come librerie dinamiche. I relativi sorgenti sono disponibili negli archivi di [Qt](https://download.qt.io/official_releases/qt/) e [Qt for Python](https://download.qt.io/official_releases/QtForPython/).

## Firmare una release

La compilazione produce un eseguibile non firmato adatto ai test. L'aggiornamento dei client ufficiali richiede la firma del titolare del progetto. Nel repository è presente soltanto la chiave pubblica. La chiave privata rimane nel profilo di firma Windows.

Da PowerShell 7 esegui il comando seguente con l'impronta del certificato di firma del progetto.

```powershell
.\packaging\windows\sign.ps1 -Thumbprint $impronta
```

Lo script applica la firma Authenticode, poi crea il manifesto firmato RSA-PSS/SHA-256 e il file di impronte. Se si dispone già di una firma Authenticode pubblicamente attendibile applicata all’EXE, l'opzione `-AlreadySigned` la conserva e usa la chiave del progetto solo per il manifesto. Verificare sempre l’eseguibile dopo la firma. Pubblicare nella stessa release stabile il file `Termometri-BLE-X.Y.Z-Windows-x64.exe`, `Termometri-BLE.update.json`, `SHA256SUMS.txt` e `ThirdPartyNotices.zip`. Il tag deve essere `vX.Y.Z`, con la stessa versione di `pyproject.toml` e `termometri/version.py`. I client esistenti non accettano manifesti firmati con un’altra chiave.
