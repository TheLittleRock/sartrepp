
makra pro embedding ktera jsem pouzival
pro koherentni J/psi ze Starlight jsou zde:

   /star/u/jaroslav/starsim/slight14e1x3/

Spousti a konfiguruje se to v

   SubmitEmb.sh

Vyznam parametru je:

   prod: jmeno slozky kde jsou makra a jmeno slozky
         pro vysledne muDst

   slight: generovany soubor ze Starlightu

   daqlist: seznam zero-bias souboru, za kazdym
            je pocet eventu v souboru

   ntot: pocet eventu ktere se maji simulovat

   geom: geometrie pro starsim

   basedir, jobdir: slozky kde jsou makra a vystupy

   bfc: makro pro bfc chain

   kumac: makro pro starsim, tam se nastavuje vertex spread

   xml: makro pro scheduler

   selector: makro pro eventy ze starlight souboru
             pro jednotlive joby

Seznam souboru v daqlist se vyrobi pres:

   /star/u/jaroslav/hpss/daq/prepare_daqlist.sh

Parametry pro prepare_daqlist.sh jsou:

   daqlist: seznam souboru, jeden soubor na radek
            jako napr. daqlist.txt ve stejne slozce

   nevtlist: vystupni seznam ve kterem jsou soubory
             nasledovane poctem eventu, jak je potreba
             pro SubmitEmb.sh.

Po spusteni pres SubmitEmb.sh se vytvori joby
podle poctu eventu v daq souborech, tak aby vsechny
eventy ze vsech daq souboru byly plne vyuzite.

Kdyz se v seznamu daq souboru dojde na konec
a pocet submitovanych eventu je porad mensi nez ntot,
v seznamu se pokracuje od zacatku. Predpoklada se
ze Stalight eventy jsou unikatni, bias z opetovneho
pouziti daq souboru nevznika.

Runy pro daq soubory jsem vybiral podle runu kde
je nejvic J/psi kandidatu, aby co nejvic zastupovaly
realna data.
