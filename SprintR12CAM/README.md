# Sprint R12 CAM Workbench

Workbench esterno a FreeCAD per sviluppare un flusso CAD/CAM dedicato alla Uniteam Sprint R12, mantenendo il controller Albatros 2.2.5 e la configurazione macchina originali.

## Vincoli di progetto

- Nessuna modifica al codice core di FreeCAD.
- Nessuna modifica al controller Albatros o ai parametri macchina.
- Modello geometrico e operazioni CAM indipendenti dal formato TPA.
- Nessun parametro TPA viene inventato: il postprocessore sarà sviluppato solo confrontando programmi EdiCAD reali con geometrie e lavorazioni note.
- I programmi esportati dovranno essere verificati prima di qualsiasi prova macchina.

## Funzioni implementate

### Setup pannello
- Grezzo rettangolare parametrico con lunghezza X, altezza Y e spessore Z.
- Materiale dichiarato come proprietà.
- Origine globale nell'angolo inferiore sinistro della faccia BASE.

### Geometria delle sei facce
- BASE e TOP: U=X, V=Y.
- FRONT e BACK: U=X, V=Z.
- LEFT e RIGHT: U=Y, V=Z.
- Ogni faccia ha origine, assi locali, normale uscente, limiti U/V e profondità massima disponibile.
- Il modello geometrico è indipendente dalle API FreeCAD e può essere testato con Python standard.

### Libreria utensili
- Registrazione di numero macchina, tipologia, diametro e lunghezza tagliente.
- Le dimensioni devono essere inserite esplicitamente: non vengono attribuiti valori tecnici predefiniti.
- I numeri utensile duplicati vengono rifiutati.
- Ogni operazione linea viene associata a un utensile definito nel documento.

### Motore CAM planare
- Contorno rettangolare con compensazione INSIDE e compensazione OUTSIDE con raccordi d'angolo approssimati in segmenti lineari.
- Tasca rettangolare con passate raster e stepover esplicito; il valore zero usa il 70% del diametro come default geometrico.
- Foratura singola con controllo del margine necessario al diametro utensile.
- Verifica di profondità rispetto allo spessore disponibile della faccia e alla lunghezza tagliente.
- Suddivisione della profondità finale in passate Z secondo lo stepdown inserito dall'utente; nessun valore macchina viene presunto.
- Conversione dei percorsi UV in coordinate XYZ al piano della profondità finale.
- Comando GUI per creare anteprime di contorno, tasca e punto di foratura nel documento FreeCAD.

Le anteprime rappresentano geometrie del centro utensile al livello finale di profondità. Non definiscono affondi, passate in Z, ingressi/uscite, velocità, mandrino, quote sicure o movimenti rapidi. La compensazione OUTSIDE può portare il centro utensile fuori dal grezzo: non è una verifica di morsetti o ingombri macchina.

### Primitive CAD 2D e conversione CAD → CAM
- Comando **Disegna profilo 2D** per rettangoli, cerchi, archi, polilinee, poligoni regolari ed ellissi.
- Coordinate inserite dall'interfaccia in XYZ globali; la coordinata normale alla faccia selezionata viene fissata automaticamente.
- Il modello CAD memorizza entità geometriche analitiche: linee, cerchi, archi circolari ed ellissi.
- Cerchi, archi ed ellissi sono creati come curve native OpenCASCADE; non vengono campionati né convertiti in polilinee.
- Rettangoli, poligoni e polilinee sono composti da segmenti lineari nativi.
- Il profilo viene salvato come oggetto CAD separato dal grezzo e dagli utensili; la geometria esatta è conservata nella Shape OpenCASCADE.
- I profili chiusi possono essere selezionati e convertiti con **Converti profilo CAD in CAM**, senza ridisegno.
- La conversione CAM usa direttamente gli edge nativi della Shape sorgente; l'offset interno/esterno viene richiesto al kernel OpenCASCADE con makeOffset2D.
- La conversione mantiene curve e archi esatti nella geometria di anteprima; non crea una lista di punti interpolati.
- Gli offset dipendono dalla validità geometrica e dalle capacità del kernel OCC: profili problematici vengono rifiutati se il kernel non restituisce una geometria valida.
- I profili aperti, come gli archi, non sono convertibili in contorni CAM chiusi.

Le anteprime CAD e CAM sono geometrie di pianificazione. La conversione non produce ancora ingressi/uscite, affondi, velocità, mandrino, quote sicure o movimenti macchina.

### Simulazione semplificata di asportazione 2.5D
- Modulo `sprint_r12_cam.simulation` per simulare l'asportazione su un grezzo FreeCAD a partire da un `PlanarToolpath`.
- Generazione del volume spazzato con cilindri sovrapposti, diametro utensile effettivo e passate Z incrementali.
- Risultato separato per ogni passata: volume asportato e grezzo residuo.
- Il modello assume una fresa cilindrica a fondo piatto; non include geometria dei taglienti, gambo, portautensile, raccordi, parametri tecnologici o cinematica.
- È un riscontro visivo preliminare, non una verifica di collisione né una simulazione certificata. L'integrazione con un comando GUI e la visualizzazione del grezzo residuo sono ancora da completare.

### Sequenza e ordinamento delle lavorazioni CAM

- Comando **Ordina lavorazioni CAM** nella toolbar e nel menu Sprint R12 CAM.
- Elenco unico delle operazioni CAM associate a un utensile: linee, lavorazioni planari e contorni derivati da profili CAD.
- Riordinamento manuale tramite trascinamento oppure pulsanti **Sposta su** e **Sposta giù**.
- Modalità **Raggruppa per utensile** per ordinare le operazioni per numero T; l'ordine resta successivamente modificabile.
- Modalità manuale: la sequenza visualizzata viene salvata nel documento nel gruppo `SprintR12Operations`, insieme all'indice `SequenceOrder` di ogni operazione.
- La sequenza memorizza l'ordine logico delle lavorazioni e permette di individuare i passaggi tra utensili differenti.
- Non genera ancora il comando macchina di cambio utensile e non postprocessa la sequenza in TPA. La sintassi dovrà essere ricavata da programmi EdiCAD reali.

### Operazione linea
- Selezione della faccia, coordinate U/V, profondità e numero utensile.
- Controllo dei limiti geometrici dei punti.
- Controllo che la profondità non superi la dimensione del pannello lungo la normale alla faccia o la lunghezza tagliente dell'utensile.
- Anteprima 3D parametrica: la traccia viene ricalcolata se cambiano pannello o parametri dell'operazione.
- Stato di validazione geometrica memorizzato nell'oggetto FreeCAD.
- La geometria mostrata è una traccia di riferimento, non un percorso utensile compensato.

## Installazione del workbench

1. Copiare la cartella SprintR12CAM nella directory Mod della propria installazione FreeCAD.
2. Verificare che Mod/SprintR12CAM/InitGui.py esista.
3. Avviare o riavviare FreeCAD.
4. Selezionare il workbench **Sprint R12 CAM**.

## Test del modello geometrico

Da un terminale Python con versione compatibile con il codice del workbench:

```powershell
cd C:\Users\Mimaki\Documents\FreeCAD\SprintR12CAM
python -m unittest discover -s tests -v
```

I test non richiedono l'avvio di FreeCAD perché verificano il modello geometrico indipendente.

## Stato e limitazioni

Il workbench è in sviluppo. Sono implementati setup pannello, definizione utensili, primitive CAD 2D, conversione di profili chiusi in contorni CAM, anteprima linea e pianificazione geometrica 2D di contorni rettangolari, tasche raster e punti di foratura. Non è ancora un CAM pronto per la macchina.

Non sono ancora implementati:
- simulazione di asportazione materiale integrata nella GUI e verificata su geometrie FreeCAD reali;
- libreria utensili macchina completa di geometria 3D e parametri tecnologici verificati;
- validazione completa delle compensazioni OCC su tutti i profili concavi/autointersecanti, ingressi e uscite;
- strategie di lavorazione 3D e cicli macchina specifici Sprint R12;
- verifica collisioni e limiti cinematici;
- postprocessore TPA e validazione con Albatros 2.2.5.

Non viene generato né inviato alcun comando alla macchina.
