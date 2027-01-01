# Dexa tool

Het exporteren van dexa afbeeldingen en getallen gebeurt in verschillende stappen.
1. Na het analyseren worden de dexa afbeelingen en getallen geëxporteerd. Voor het exporteren van de afbeeldingen is het nodig dat de tool DCMTK actief is. De getallen kunnen op de gebruikelijke manier geëxporteerd worden naar een .mdb bestand.
2. De geëxporteerde bestanden worden geuploadet via de 'Dexa Tool' om deze goed te laten werken is het van belang dat de config.ini goed is ingesteld. Hierin kan oa worden aangegeven waar de bestanden moeten worden gelezen.
3. Met de 'Format en verstuur' button kunnen de bestanden naar de webserver verzonden worden.
   Als `incoming_dir` is ingesteld, worden eerst de bestanden uit deze map naar `watch_dir`
   gekopieerd en na een succesvolle kopie uit `incoming_dir` verwijderd. Bestaande bestanden
   in `watch_dir` worden overschreven; bij een fout stopt de verwerking. Zonder
   `incoming_dir` worden de bestanden rechtstreeks uit `watch_dir` verwerkt.


### Match van dexa getallen en plaatjes
Om de juiste match te vinden voor de patiënt is het belangrijk om de identifier in Hologic goed te gebruiken. Dit moet gebeuren door te starten met de bron van de identier. Meest betrouwbare optie is als identifier1 het aanvraagnr (zorgdomeinnr) en voor identifier2 een patientnr te gebruiken.
Start mogelijkheden (let op case sensitive)
 - 'c' of 'm' betreft het een mijn.salt patientnr bv. m23452
 - 'a' of 'p' betreft een agenda.salt patientnr
 - 'l' betreft een labtrain patientnr
 - 'ZD' zorgdomeinnummer (meest veilige optie)


## MCDTK tool (verzamelen van Dicom bestanden)
Op laptop installeren DCMTK
-  op 32 bits systeem werkt de 3.60 versie prima, dit is hier te downloaden https://dicom.offis.de/download/dcmtk/dcmtk360/bin/

Op 64 bit systemen kan de nieuwste versie 3.7.1 gebruikt worden

Te nemen stappen
Via CMD (elke keer opnieuw uitvoeren)
```
mkdir C:\dicom_test
C:\dcmtk\bin\storescp.exe -v -aet HOLOGIC_SCP -od C:\dicom_test 11112
```

Voor altijd opstarten
.bat script aanmaken (kan ook met een service)
```
@echo off
cd /d C:\dcmtk\bin
storescp.exe -v -aet HOLOGIC_SCP -od C:\dicom_test 11112 >> C:\dicom_test\storescp.log 2>&1
```

Bij holdex bij Utilities -> system configuration -> tabblad DICOM -> tabblad Send 
DESTINATION toevoegen
```
AE Title: HOLOGIC_SCP
Hostname: localhost
SCP port: 11112
DESTINATION name: SALT_EXPORT
```

Bij exporteren worden 3 dicom bestanden weggeschreven in c:\dicom_test (dit zou natuurlijk ook een USB of anders locatie kunnen zijn)

## Configuratie paden
In het .ini bestand staan de configuratie padden van het verstuur programma
Voor het het converteren zijn mdb-tools nodig voor windows zijn ze hier te downloaden https://github.com/lsgunth/mdbtools-win



## Directory tree
dexa_tool/
├── config.ini
├── main.py                  # Startpunt (GUI)
├── dexa_tool/
│   ├── __init__.py
│   ├── config.py            # INI laden + AppConfig + logging setup
│   ├── copy.py              # Bestanden van incoming_dir naar watch_dir kopiëren
│   ├── formatters.py        # Datums (m/d/y + eeuw), gewicht, ROI_TYPE, getallencheck
│   ├── mdb_export.py        # Aanroep mdb-export.exe + kolomfiltering naar CSV
│   ├── converter.py         # Bundelen op PATIENT_KEY, IVA filteren, JSON bouwen
│   ├── uploader.py          # DICOM-check, POST JSON/DICOM, done/delete afhandeling
│   ├── pipeline.py          # Orkestratie van 1 run (format_en_verstuur)
│   └── gui.py               # Tkinter-venster met "Format en verstuur"-knop
└── tests/
    ├── test_formatters.py
    └── test_converter.py

# Development

## Build applicatie
```powershell
pyinstaller --noconfirm --onedir --windowed --name DexaTool --collect-all pydicom --hidden-import PIL._tkinter_finder main.py
```

## testen
```pytest```


## Start van de applicatie
```python main.py```