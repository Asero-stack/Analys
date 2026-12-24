"""Marknader för screeningen: Large Cap- och Mid Cap-bolag per börs, med index för marknadstrenden.

Listorna är ett urval av de mest omsatta Large- och Mid Cap-bolagen (december 2026). Lägg till eller ta bort
bolag genom att ändra raderna nedan – formatet är "TICKER:Namn". Tickers som Yahoo inte känner igen hoppas över.
"""


def _lista(txt: str) -> dict:
    ut = {}
    for del_ in txt.replace("\n", ";").split(";"):
        del_ = del_.strip()
        if ":" in del_:
            t, n = del_.split(":", 1)
            ut[t.strip()] = n.strip()
    return ut


MARKNADER = {
    "Stockholm": {"flagga": "🇸🇪", "index": ["^OMX", "^OMXSPI"], "indexnamn": "OMXS30", "valuta": "SEK", "bolag": _lista("""
ABB.ST:ABB;ALFA.ST:Alfa Laval;ASSA-B.ST:Assa Abloy;ATCO-A.ST:Atlas Copco;AZN.ST:AstraZeneca;BOL.ST:Boliden;ELUX-B.ST:Electrolux;
ERIC-B.ST:Ericsson;ESSITY-B.ST:Essity;EVO.ST:Evolution;GETI-B.ST:Getinge;HEXA-B.ST:Hexagon;HM-B.ST:H&M;INVE-B.ST:Investor;
KINV-B.ST:Kinnevik;NDA-SE.ST:Nordea;NIBE-B.ST:NIBE;SAND.ST:Sandvik;SCA-B.ST:SCA;SEB-A.ST:SEB;SHB-A.ST:Handelsbanken;
SINCH.ST:Sinch;SKA-B.ST:Skanska;SKF-B.ST:SKF;SWED-A.ST:Swedbank;TEL2-B.ST:Tele2;TELIA.ST:Telia;VOLV-B.ST:Volvo;
SAAB-B.ST:Saab;EPI-A.ST:Epiroc;EQT.ST:EQT;INDU-C.ST:Industrivärden;LUND-B.ST:L E Lundbergföretagen;LIFCO-B.ST:Lifco;
LATO-B.ST:Latour;INDT.ST:Indutrade;ADDT-B.ST:Addtech;AAK.ST:AAK;AXFO.ST:Axfood;BALD-B.ST:Balder;BEIJ-B.ST:Beijer Ref;
CAST.ST:Castellum;FABG.ST:Fabege;SAGA-B.ST:Sagax;WALL-B.ST:Wallenstam;WIHL.ST:Wihlborgs;HUSQ-B.ST:Husqvarna;HOLM-B.ST:Holmen;
HPOL-B.ST:Hexpol;SECU-B.ST:Securitas;SECT-B.ST:Sectra;SWEC-B.ST:Sweco;TREL-B.ST:Trelleborg;THULE.ST:Thule;VITR.ST:Vitrolife;
BILL.ST:Billerud;CLA-B.ST:Cloetta;DOM.ST:Dometic;EKTA-B.ST:Elekta;AFRY.ST:AFRY;ALIV-SDB.ST:Autoliv;LUMI.ST:Lundin Mining;
LUG.ST:Lundin Gold;SSAB-A.ST:SSAB;STE-R.ST:Stora Enso;SOBI.ST:Sobi;SAVE.ST:Nordnet;AZA.ST:Avanza;MTG-B.ST:MTG;MYCR.ST:Mycronic;
NCC-B.ST:NCC;PEAB-B.ST:Peab;NOLA-B.ST:Nolato;BRAV.ST:Bravida;BURE.ST:Bure Equity;CATE.ST:Catena;DIOS.ST:Dios;NYF.ST:Nyfosa;
PNDX-B.ST:Pandox;RATO-B.ST:Ratos;SDIP-B.ST:Sdiptech;TROAX.ST:Troax;VOLCAR-B.ST:Volvo Cars;ATRLJ-B.ST:Atrium Ljungberg;
ARJO-B.ST:Arjo;BETS-B.ST:Betsson;BIOA-B.ST:BioArctic;CAMX.ST:Camurus;HMS.ST:HMS Networks;INSTAL.ST:Instalco;INWI.ST:Inwido;
KNOW.ST:Knowit;LAGR-B.ST:Lagercrantz;MCOV-B.ST:Medicover;MEKO.ST:Meko;MIPS.ST:MIPS;NCAB.ST:NCAB;NMAN.ST:Nederman;
OEM-B.ST:OEM International;SKIS-B.ST:SkiStar;SYSR.ST:Systemair;TIETOS.ST:Tietoevry;XVIVO.ST:Xvivo;YUBICO.ST:Yubico;
RUSTA.ST:Rusta;SCST.ST:Scandi Standard;MSON-B.ST:Midsona;HTRO.ST:Hexatronic;EMBRAC-B.ST:Embracer;BOOZT.ST:Boozt;
ELAN-B.ST:Elanders;SBB-B.ST:SBB;VPLAY-B.ST:Viaplay;CIBUS.ST:Cibus;AMBEA.ST:Ambea;ATT.ST:Attendo;CINT.ST:Cint;CTM.ST:Catella
""")},
    "Oslo": {"flagga": "🇳🇴", "index": ["OSEBX.OL", "^OSEAX", "OBX.OL"], "indexnamn": "OSEBX", "valuta": "NOK", "bolag": _lista("""
EQNR.OL:Equinor;DNB.OL:DNB;TEL.OL:Telenor;NHY.OL:Norsk Hydro;YAR.OL:Yara;ORK.OL:Orkla;MOWI.OL:Mowi;AKRBP.OL:Aker BP;
VAR.OL:Vår Energi;SALM.OL:SalMar;GJF.OL:Gjensidige;STB.OL:Storebrand;KOG.OL:Kongsberg Gruppen;SUBC.OL:Subsea 7;
TOM.OL:Tomra;NAS.OL:Norwegian Air;FRO.OL:Frontline;BAKKA.OL:Bakkafrost;AKER.OL:Aker;SCHA.OL:Schibsted A;ADE.OL:Adevinta;
BWLPG.OL:BW LPG;HAFNI.OL:Hafnia;MPCC.OL:MPC Container;NOD.OL:Nordic Semiconductor;AUSS.OL:Austevoll;LSG.OL:Lerøy;
ENTRA.OL:Entra;EPR.OL:Europris;BORR.OL:Borr Drilling;DOFG.OL:DOF;TGS.OL:TGS;AKSO.OL:Aker Solutions;VEI.OL:Veidekke;
AFG.OL:AF Gruppen;KIT.OL:Kitron;ATEA.OL:Atea;CRAYN.OL:Crayon;NONG.OL:SpareBank 1 Nord-Norge;MING.OL:SpareBank 1 SMN;
SRBNK.OL:SpareBank 1 SR-Bank;ELK.OL:Elkem;WAWI.OL:Wallenius Wilhelmsen;HAUTO.OL:Höegh Autoliners;ODL.OL:Odfjell Drilling;
AKAST.OL:Aker Carbon Capture;PROT.OL:Protector;SPOL.OL:SpareBank 1 Østlandet;OET.OL:Okeanis Eco Tankers
""")},
    "Köpenhamn": {"flagga": "🇩🇰", "index": ["^OMXC25", "^OMXC20"], "indexnamn": "OMXC25", "valuta": "DKK", "bolag": _lista("""
NOVO-B.CO:Novo Nordisk;DSV.CO:DSV;MAERSK-B.CO:A.P. Møller-Mærsk;ORSTED.CO:Ørsted;CARL-B.CO:Carlsberg;COLO-B.CO:Coloplast;
DANSKE.CO:Danske Bank;GMAB.CO:Genmab;NSIS-B.CO:Novonesis;VWS.CO:Vestas;PNDORA.CO:Pandora;DEMANT.CO:Demant;GN.CO:GN Store Nord;
ROCK-B.CO:Rockwool;TRYG.CO:Tryg;ISS.CO:ISS;JYSK.CO:Jyske Bank;NKT.CO:NKT;AMBU-B.CO:Ambu;BAVA.CO:Bavarian Nordic;FLS.CO:FLSmidth;
RBREW.CO:Royal Unibrew;NETC.CO:Netcompany;ZEAL.CO:Zealand Pharma;SYDB.CO:Sydbank;ALMB.CO:Alm. Brand;TOP.CO:Topdanmark;
SCHO.CO:Schouw;RILBA.CO:Ringkjøbing Landbobank;NTG.CO:NTG Nordic Transport;DFDS.CO:DFDS;DNORD.CO:D/S Norden;
HLUN-B.CO:H. Lundbeck;MATAS.CO:Matas;SPNO.CO:Spar Nord;CHEMM.CO:ChemoMetec;GN.CO:GN Store Nord
""")},
    "Helsingfors": {"flagga": "🇫🇮", "index": ["^OMXH25", "^OMXHPI"], "indexnamn": "OMXH25", "valuta": "EUR", "bolag": _lista("""
NOKIA.HE:Nokia;NDA-FI.HE:Nordea;SAMPO.HE:Sampo;KNEBV.HE:Kone;NESTE.HE:Neste;UPM.HE:UPM-Kymmene;STERV.HE:Stora Enso;
FORTUM.HE:Fortum;WRT1V.HE:Wärtsilä;ELISA.HE:Elisa;ORNBV.HE:Orion;KESKOB.HE:Kesko;METSO.HE:Metso;OUT1V.HE:Outokumpu;
HUH1V.HE:Huhtamäki;VALMT.HE:Valmet;KCR.HE:Konecranes;KEMIRA.HE:Kemira;TIETO.HE:Tietoevry;TYRES.HE:Nokian Tyres;
CGCBV.HE:Cargotec;METSB.HE:Metsä Board;QTCOM.HE:Qt Group;FSKRS.HE:Fiskars;KOJAMO.HE:Kojamo;YIT.HE:YIT;TOKMAN.HE:Tokmanni;
PUUILO.HE:Puuilo;HARVIA.HE:Harvia;ALMA.HE:Alma Media;SANOMA.HE:Sanoma;MANTA.HE:Mandatum;KALMAR.HE:Kalmar;TTALO.HE:Terveystalo
""")},
    "Amsterdam": {"flagga": "🇳🇱", "index": ["^AEX"], "indexnamn": "AEX", "valuta": "EUR", "bolag": _lista("""
ASML.AS:ASML;ADYEN.AS:Adyen;PRX.AS:Prosus;INGA.AS:ING;UNA.AS:Unilever;SHELL.AS:Shell;HEIA.AS:Heineken;AD.AS:Ahold Delhaize;
PHIA.AS:Philips;KPN.AS:KPN;WKL.AS:Wolters Kluwer;ASM.AS:ASM International;BESI.AS:BE Semiconductor;AKZA.AS:AkzoNobel;
DSFIR.AS:DSM-Firmenich;ABN.AS:ABN AMRO;NN.AS:NN Group;AGN.AS:Aegon;RAND.AS:Randstad;IMCD.AS:IMCD;EXO.AS:Exor;UMG.AS:Universal Music;
MT.AS:ArcelorMittal;ASRNL.AS:ASR Nederland;INPST.AS:InPost;HEIO.AS:Heineken Holding;JDEP.AS:JDE Peet's;CTPNV.AS:CTP;
AALB.AS:Aalberts;ARCAD.AS:Arcadis;BAMNB.AS:BAM;FUR.AS:Fugro;SBMO.AS:SBM Offshore;VPK.AS:Vopak;WHA.AS:Wereldhave;
BFIT.AS:Basic-Fit;CRBN.AS:Corbion;FLOW.AS:Flow Traders;OCI.AS:OCI;PHARM.AS:Pharming;ALFEN.AS:Alfen;AMG.AS:AMG;APAM.AS:Aperam;
ECMPA.AS:Eurocommercial;TKWY.AS:Just Eat Takeaway
""")},
    "Tyskland": {"flagga": "🇩🇪", "index": ["^GDAXI"], "indexnamn": "DAX", "valuta": "EUR", "bolag": _lista("""
ADS.DE:Adidas;AIR.DE:Airbus;ALV.DE:Allianz;BAS.DE:BASF;BAYN.DE:Bayer;BEI.DE:Beiersdorf;BMW.DE:BMW;BNR.DE:Brenntag;
CBK.DE:Commerzbank;CON.DE:Continental;1COV.DE:Covestro;DTG.DE:Daimler Truck;DBK.DE:Deutsche Bank;DB1.DE:Deutsche Börse;
DHL.DE:DHL Group;DTE.DE:Deutsche Telekom;EOAN.DE:E.ON;FRE.DE:Fresenius;HNR1.DE:Hannover Rück;HEI.DE:Heidelberg Materials;
HEN3.DE:Henkel;IFX.DE:Infineon;MBG.DE:Mercedes-Benz;MRK.DE:Merck KGaA;MTX.DE:MTU Aero Engines;MUV2.DE:Munich Re;
P911.DE:Porsche AG;PAH3.DE:Porsche SE;QIA.DE:Qiagen;RHM.DE:Rheinmetall;RWE.DE:RWE;SAP.DE:SAP;SRT3.DE:Sartorius;SIE.DE:Siemens;
ENR.DE:Siemens Energy;SHL.DE:Siemens Healthineers;SY1.DE:Symrise;VOW3.DE:Volkswagen;VNA.DE:Vonovia;ZAL.DE:Zalando;
AIXA.DE:Aixtron;BOSS.DE:Hugo Boss;DHER.DE:Delivery Hero;EVK.DE:Evonik;FRA.DE:Fraport;G1A.DE:GEA;HAG.DE:Hensoldt;HOT.DE:Hochtief;
KGX.DE:Kion;LEG.DE:LEG Immobilien;LHA.DE:Lufthansa;NEM.DE:Nemetschek;PUM.DE:Puma;RAA.DE:Rational;RRTL.DE:RTL Group;
SDF.DE:K+S;TKA.DE:Thyssenkrupp;TLX.DE:Talanx;TMV.DE:TeamViewer;UTDI.DE:United Internet;WCH.DE:Wacker Chemie;
FPE3.DE:Fuchs;JUN3.DE:Jungheinrich;KBX.DE:Knorr-Bremse;LXS.DE:Lanxess;AFX.DE:Carl Zeiss Meditec;BC8.DE:Bechtle;
EVD.DE:CTS Eventim;FNTN.DE:Freenet;GXI.DE:Gerresheimer;NDA.DE:Aurubis;TEG.DE:TAG Immobilien;8TRA.DE:Traton;
DWNI.DE:Deutsche Wohnen;HLE.DE:Hella;HFG.DE:HelloFresh;AT1.DE:Aroundtown;SZG.DE:Salzgitter;RENK.DE:Renk;SIX2.DE:Sixt
""")},
    "Frankrike": {"flagga": "🇫🇷", "index": ["^FCHI"], "indexnamn": "CAC 40", "valuta": "EUR", "bolag": _lista("""
AI.PA:Air Liquide;AIR.PA:Airbus;ALO.PA:Alstom;ACA.PA:Crédit Agricole;BN.PA:Danone;BNP.PA:BNP Paribas;CA.PA:Carrefour;
CAP.PA:Capgemini;CS.PA:AXA;DG.PA:Vinci;DSY.PA:Dassault Systèmes;EL.PA:EssilorLuxottica;EN.PA:Bouygues;ENGI.PA:Engie;
ERF.PA:Eurofins;GLE.PA:Société Générale;HO.PA:Thales;KER.PA:Kering;LR.PA:Legrand;MC.PA:LVMH;ML.PA:Michelin;OR.PA:L'Oréal;
ORA.PA:Orange;PUB.PA:Publicis;RI.PA:Pernod Ricard;RMS.PA:Hermès;RNO.PA:Renault;SAF.PA:Safran;SAN.PA:Sanofi;SGO.PA:Saint-Gobain;
STLAP.PA:Stellantis;STMPA.PA:STMicroelectronics;SU.PA:Schneider Electric;TTE.PA:TotalEnergies;URW.PA:Unibail-Rodamco;
VIE.PA:Veolia;VIV.PA:Vivendi;BVI.PA:Bureau Veritas;AC.PA:Accor;ADP.PA:Aéroports de Paris;AF.PA:Air France-KLM;
AMUN.PA:Amundi;BB.PA:Bic;BIM.PA:bioMérieux;COFA.PA:Coface;COV.PA:Covivio;DIM.PA:Sartorius Stedim;EDEN.PA:Edenred;
ELIS.PA:Elis;ERA.PA:Eramet;FGR.PA:Eiffage;FR.PA:Valeo;GET.PA:Getlink;GFC.PA:Gecina;IPN.PA:Ipsen;IPS.PA:Ipsos;LI.PA:Klépierre;
NEX.PA:Nexans;NK.PA:Imerys;RCO.PA:Rémy Cointreau;RXL.PA:Rexel;SCR.PA:SCOR;SESG.PA:SES;SK.PA:SEB;SOI.PA:Soitec;SOP.PA:Sopra Steria;
SPIE.PA:SPIE;TEP.PA:Teleperformance;TFI.PA:TF1;UBI.PA:Ubisoft;VK.PA:Vallourec;WLN.PA:Worldline;FDJ.PA:FDJ;OVH.PA:OVHcloud;
RUI.PA:Rubis;TRI.PA:Trigano;VCT.PA:Vicat
""")},
    "Storbritannien": {"flagga": "🇬🇧", "index": ["^FTSE"], "indexnamn": "FTSE 100", "valuta": "GBp", "bolag": _lista("""
AZN.L:AstraZeneca;SHEL.L:Shell;HSBA.L:HSBC;ULVR.L:Unilever;BP.L:BP;GSK.L:GSK;RIO.L:Rio Tinto;REL.L:RELX;DGE.L:Diageo;
BATS.L:British American Tobacco;LSEG.L:London Stock Exchange;GLEN.L:Glencore;AAL.L:Anglo American;CPG.L:Compass;
NG.L:National Grid;BARC.L:Barclays;LLOY.L:Lloyds;NWG.L:NatWest;PRU.L:Prudential;VOD.L:Vodafone;TSCO.L:Tesco;RKT.L:Reckitt;
BA.L:BAE Systems;IMB.L:Imperial Brands;EXPN.L:Experian;AHT.L:Ashtead;HLN.L:Haleon;III.L:3i;ANTO.L:Antofagasta;AV.L:Aviva;
LGEN.L:Legal & General;SSE.L:SSE;STAN.L:Standard Chartered;IHG.L:InterContinental Hotels;NXT.L:Next;BT-A.L:BT Group;SGE.L:Sage;
RR.L:Rolls-Royce;WPP.L:WPP;HLMA.L:Halma;SPX.L:Spirax;ITRK.L:Intertek;SMIN.L:Smiths Group;MNDI.L:Mondi;ABF.L:Associated British Foods;
SBRY.L:Sainsbury's;KGF.L:Kingfisher;MKS.L:Marks & Spencer;JD.L:JD Sports;BNZL.L:Bunzl;BRBY.L:Burberry;CNA.L:Centrica;DCC.L:DCC;
ENT.L:Entain;FRES.L:Fresnillo;HWDN.L:Howden Joinery;IAG.L:IAG;INF.L:Informa;LAND.L:Land Securities;BLND.L:British Land;
SGRO.L:Segro;PSN.L:Persimmon;BDEV.L:Barratt Redrow;TW.L:Taylor Wimpey;BKG.L:Berkeley;PSON.L:Pearson;RTO.L:Rentokil;
SDR.L:Schroders;SMDS.L:DS Smith;SN.L:Smith & Nephew;UU.L:United Utilities;SVT.L:Severn Trent;WEIR.L:Weir;WTB.L:Whitbread;
AUTO.L:Auto Trader;ADM.L:Admiral;BEZ.L:Beazley;CCH.L:Coca-Cola HBC;CTEC.L:ConvaTec;DPLM.L:Diploma;EZJ.L:easyJet;
HIK.L:Hikma;ICG.L:Intermediate Capital;IMI.L:IMI;MNG.L:M&G;PHNX.L:Phoenix;RMV.L:Rightmove;BME.L:B&M;HSX.L:Hiscox;
BAB.L:Babcock;GAW.L:Games Workshop;IGG.L:IG Group;JMAT.L:Johnson Matthey;ROR.L:Rotork;TATE.L:Tate & Lyle;VTY.L:Vistry;
WOSG.L:Watches of Switzerland;DLN.L:Derwent London;GRG.L:Greggs;INCH.L:Inchcape;OCDO.L:Ocado;QQ.L:QinetiQ;SRP.L:Serco;
CKN.L:Clarkson;DRX.L:Drax;ELM.L:Elementis;IWG.L:IWG;JET2.L:Jet2;PETS.L:Pets at Home;PLUS.L:Plus500;BWY.L:Bellway;
CRDA.L:Croda;DOCS.L:Dr. Martens;BVIC.L:Britvic;SXS.L:Spectris;RS1.L:RS Group;WG.L:John Wood Group;TPK.L:Travis Perkins
""")},
    "Schweiz": {"flagga": "🇨🇭", "index": ["^SSMI"], "indexnamn": "SMI", "valuta": "CHF", "bolag": _lista("""
NESN.SW:Nestlé;NOVN.SW:Novartis;ROG.SW:Roche;UBSG.SW:UBS;ZURN.SW:Zurich Insurance;ABBN.SW:ABB;CFR.SW:Richemont;LONN.SW:Lonza;
SIKA.SW:Sika;GIVN.SW:Givaudan;ALC.SW:Alcon;HOLN.SW:Holcim;SREN.SW:Swiss Re;PGHN.SW:Partners Group;SLHN.SW:Swiss Life;
SCMN.SW:Swisscom;GEBN.SW:Geberit;KNIN.SW:Kuehne+Nagel;LOGN.SW:Logitech;SOON.SW:Sonova;ADEN.SW:Adecco;BALN.SW:Bâloise;
BARN.SW:Barry Callebaut;BEAN.SW:Belimo;CLN.SW:Clariant;EMSN.SW:EMS-Chemie;FHZN.SW:Flughafen Zürich;GALE.SW:Galenica;
HELN.SW:Helvetia;LISN.SW:Lindt & Sprüngli;PSPN.SW:PSP Swiss Property;SCHP.SW:Schindler;SGSN.SW:SGS;SPSN.SW:Swiss Prime Site;
STMN.SW:Straumann;SQN.SW:Swissquote;TEMN.SW:Temenos;UHR.SW:Swatch Group;VACN.SW:VAT Group;BKW.SW:BKW;BUCN.SW:Bucher;
DOKA.SW:Dormakaba;FI-N.SW:Georg Fischer;SFSN.SW:SFS Group;AVOL.SW:Avolta;BANB.SW:Bachem;DAE.SW:Dätwyler;SUN.SW:Sulzer
""")},
    "USA": {"flagga": "🇺🇸", "index": ["^GSPC"], "indexnamn": "S&P 500", "valuta": "USD", "bolag": _lista("""
AAPL:Apple;ABBV:AbbVie;ABT:Abbott;ACN:Accenture;ADBE:Adobe;AIG:AIG;AMD:AMD;AMGN:Amgen;AMT:American Tower;AMZN:Amazon;
AVGO:Broadcom;AXP:American Express;BA:Boeing;BAC:Bank of America;BK:BNY Mellon;BKNG:Booking;BLK:BlackRock;BMY:Bristol-Myers;
BRK-B:Berkshire Hathaway;C:Citigroup;CAT:Caterpillar;CHTR:Charter;CL:Colgate-Palmolive;CMCSA:Comcast;COF:Capital One;
COP:ConocoPhillips;COST:Costco;CRM:Salesforce;CSCO:Cisco;CVS:CVS Health;CVX:Chevron;DE:Deere;DHR:Danaher;DIS:Disney;
DUK:Duke Energy;EMR:Emerson;F:Ford;FDX:FedEx;GD:General Dynamics;GE:GE Aerospace;GILD:Gilead;GM:General Motors;
GOOGL:Alphabet;GS:Goldman Sachs;HD:Home Depot;HON:Honeywell;IBM:IBM;INTC:Intel;INTU:Intuit;ISRG:Intuitive Surgical;
JNJ:Johnson & Johnson;JPM:JPMorgan;KHC:Kraft Heinz;KO:Coca-Cola;LIN:Linde;LLY:Eli Lilly;LMT:Lockheed Martin;LOW:Lowe's;
MA:Mastercard;MCD:McDonald's;MDLZ:Mondelez;MDT:Medtronic;MET:MetLife;META:Meta;MMM:3M;MO:Altria;MRK:Merck;MS:Morgan Stanley;
MSFT:Microsoft;NEE:NextEra;NFLX:Netflix;NKE:Nike;NOW:ServiceNow;NVDA:Nvidia;ORCL:Oracle;PEP:PepsiCo;PFE:Pfizer;
PG:Procter & Gamble;PM:Philip Morris;PLTR:Palantir;PYPL:PayPal;QCOM:Qualcomm;RTX:RTX;SBUX:Starbucks;SCHW:Charles Schwab;
SO:Southern Co;SPG:Simon Property;T:AT&T;TGT:Target;TMO:Thermo Fisher;TMUS:T-Mobile;TSLA:Tesla;TXN:Texas Instruments;
UBER:Uber;UNH:UnitedHealth;UNP:Union Pacific;UPS:UPS;USB:U.S. Bancorp;V:Visa;VZ:Verizon;WFC:Wells Fargo;WMT:Walmart;XOM:ExxonMobil
""")},
}


# Hela Stockholmsbörsens huvudlista (Large, Mid och Small Cap ≈ OMXSPI), ett aktieslag per bolag.
# Används av strategier som kräver hela marknaden, t.ex. Rekylfångaren. Källa: Nasdaq Stockholms bolagslista
# (jan 2024) kompletterad med senare noteringar. Avnoterade bolag hoppas över automatiskt (saknar kursdata).
STOCKHOLM_ALLA = _lista("""
8TRA.ST:TRATON;AAK.ST:AAK;ABB.ST:ABB;ABLI.ST:Abliva;ACAD.ST:AcadeMedia;ACE.ST:Ascelia Pharma;ACRI-B.ST:Acrinova;
ACTI.ST:Active Biotech;ADDT-B.ST:Addtech;AFRY.ST:AFRY;ALFA.ST:Alfa Laval;ALIF-B.ST:AddLife;ALIG.ST:Alimak Group;
ALIV-SDB.ST:Autoliv;ALLEI.ST:Alleima;ALLIGO-B.ST:Alligo;AMBEA.ST:Ambea;ANNE-B.ST:Annehem Fastigheter;
ANOD-B.ST:Addnode Group;ANOT.ST:Anoto Group;AOI.ST:Africa Oil;APOTEA.ST:Apotea;AQ.ST:AQ Group;ARION-SDB.ST:Arion
Banki;ARISE.ST:Arise;ARJO-B.ST:Arjo;ARP.ST:Arctic Paper;ARPL.ST:Arla Plast;ASMDEE-B.ST:Asmodee;ASSA-B.ST:Assa
Abloy;ATCO-A.ST:Atlas Copco;ATIC.ST:Actic Group;ATORX.ST:Alligator Bioscience;ATRLJ-B.ST:Atrium Ljungberg;
ATT.ST:Attendo;AXFO.ST:Axfood;AZA.ST:Avanza;AZN.ST:AstraZeneca;B3.ST:B3 Consulting Group;BACTI-B.ST:Bactiguard
Holding;BALCO.ST:Balco Group;BALD-B.ST:Balder;BEGR.ST:BE Group;BEIA-B.ST:Beijer Alma;BEIJ-B.ST:Beijer Ref;
BERG-B.ST:Bergman & Beving;BESQ.ST:Besqab;BETCO.ST:Better Collective;BETS-B.ST:Betsson;BFG.ST:Byggfakta Group Nordic
HoldCo;BHG.ST:BHG Group;BICO.ST:BICO Group;BILI-A.ST:Bilia;BILL.ST:Billerud;BINV.ST:BioInvent International;
BIOA-B.ST:BioArctic;BIOG-B.ST:BioGaia;BIOT.ST:Biotage;BMAX.ST:Byggmax Group;BOL.ST:Boliden;BONAV-B.ST:Bonava;
BONEX.ST:BONESUPPORT HOLDING;BONG.ST:Bong;BOOZT.ST:Boozt;BORG.ST:Björn Borg;BOUL.ST:Boule Diagnostics;
BRAV.ST:Bravida;BRIN-B.ST:Brinova Fastigheter;BTS-B.ST:BTS Group;BUFAB.ST:Bufab;BULTEN.ST:Bulten;BURE.ST:Bure
Equity;CALTX.ST:Calliditas Therapeutics;CAMX.ST:Camurus;CANTA.ST:Cantargia;CAST.ST:Castellum;CAT-B.ST:Catella;
CATE.ST:Catena;CBTT-B.ST:Christian Berner Tech Trade;CCC.ST:Cavotec;CCOR-B.ST:Concordia Maritime;
CEVI.ST:CellaVision;CIBUS.ST:Cibus;CINT.ST:Cint;CLA-B.ST:Cloetta;CLAS-B.ST:Clas Ohlson;CNCJO-B.ST:Concejo;
COIC.ST:Concentric;COOR.ST:Coor Service Management Hold.;COPP.ST:Copperstone Resources;CORE-B.ST:Corem Property
Group;CRAD-B.ST:C-RAD;CRED-A.ST:Creades;CS.ST:CoinShares International;CTEK.ST:CTEK;CTM.ST:Catella;CTT.ST:CTT
Systems;DEDI.ST:Dedicare;DIOS.ST:Dios;DOM.ST:Dometic;DORO.ST:DORO;DUNI.ST:Duni;DURC-B.ST:Duroc;DUST.ST:Dustin
Group;EAST.ST:Eastnine;EGTX.ST:Egetis Therapeutics;EKTA-B.ST:Elekta;ELAN-B.ST:Elanders;ELON.ST:Elon;
ELTEL.ST:Eltel;ELUX-B.ST:Electrolux;EMBRAC-B.ST:Embracer;EMIL-B.ST:Fastighetsbolaget Emilshus;ENEA.ST:Enea;
ENGCON-B.ST:engcon;ENRO.ST:Eniro Group;EOLU-B.ST:Eolus Vind;EPEN.ST:Ependion;EPI-A.ST:Epiroc;EPIS-B.ST:Episurf;
EPRO-B.ST:Electrolux Professional;EQT.ST:EQT;ERIC-B.ST:Ericsson;ESSITY-B.ST:Essity;EVO.ST:Evolution;EWRK.ST:Ework
Group;FABG.ST:Fabege;FAG.ST:Fagerhult Group;FASTAT.ST:Fastator;FG.ST:Fasadgruppen Group;FING-B.ST:Fingerprint
Cards;FMM-B.ST:FM Mattsson Mora Group;FNM.ST:Ferronordic;FNOX.ST:Fortnox;FOI-B.ST:Fenix Outdoor International;
FPAR-A.ST:Fastpartner;FPIP.ST:Formpipe Software;G5EN.ST:G5 Entertainment;GARO.ST:Garo;GETI-B.ST:Getinge;
GIGSEK.ST:Gaming Innovation Group;GPG.ST:Genova Property Group;GREEN.ST:Green Landscaping Group;GRNG.ST:Gränges;
HACK.ST:Hacksaw;HAKI-B.ST:HAKI Safety;HANZA.ST:HANZA;HAV-B.ST:Havsfrun Investment;HEBA-B.ST:HEBA;HEM.ST:Hemnet
Group;HEXA-B.ST:Hexagon;HM-B.ST:H&M;HMS.ST:HMS Networks;HNSA.ST:Hansa Biopharma;HOFI.ST:Hoist Finance;
HOLM-B.ST:Holmen;HPOL-B.ST:Hexpol;HTRO.ST:Hexatronic;HUFV-A.ST:Hufvudstaden;HUM.ST:Humana;HUSQ-B.ST:Husqvarna;
IAR-B.ST:I.A.R Systems Group;IBT-B.ST:Infant Bacterial Therapeutics;IMMNOV.ST:Immunovia;IMMU.ST:Mendus;
INDT.ST:Indutrade;INDU-C.ST:Industrivärden;INFREA.ST:Infrea;INSTAL.ST:Instalco;INTRUM.ST:Intrum;INVE-B.ST:Investor;
INWI.ST:Inwido;IPCO.ST:International Petroleum Corp.;IRLAB-A.ST:IRLAB Therapeutics;IS.ST:Image Systems;
ISOFOL.ST:Isofol Medical;ITAB.ST:ITAB Shop Concept;IVSO.ST:INVISIO;JM.ST:JM;JOMA.ST:John Mattson
Fastighetsföretagen;K2A-B.ST:K2A Knaust & Andersson;KABE-B.ST:KABE Group;KAR.ST:Karnov Group;KDEV.ST:Karolinska
Development;KFAST-B.ST:K-Fast Holding;KIND-SDB.ST:Kindred Group;KINV-B.ST:Kinnevik;KLARA-B.ST:KlaraBo Sverige;
KNOW.ST:Knowit;LAGR-B.ST:Lagercrantz;LAMM-B.ST:Lammhults Design Group;LATO-B.ST:Latour;LIAB.ST:Lindab International;
LIFCO-B.ST:Lifco;LIME.ST:Lime Technologies;LINC.ST:Linc;LOGI-B.ST:Logistea;LOOMIS.ST:Loomis;LUC.ST:Lucara Diamond
Corp;LUG.ST:Lundin Gold;LUMI.ST:Lundin Mining;LUND-B.ST:L E Lundbergföretagen;MAHA-A.ST:Maha Energy;
MANG.ST:Mangold;MCAP.ST:MedCap;MCOV-B.ST:Medicover;MEAB-B.ST:Malmbergs Elektriska;MEKO.ST:Meko;MILDEF.ST:Mildef
Group;MIPS.ST:MIPS;MMGR-B.ST:Momentum Group;MOB.ST:Moberg Pharma;MOMENT.ST:Moment Group;MSAB-B.ST:Micro
Systemation;MSON-B.ST:Midsona;MTG-B.ST:MTG;MTRS.ST:Munters Group;MVIR.ST:Medivir;MYCR.ST:Mycronic;NAXS.ST:NAXS;
NCAB.ST:NCAB;NCC-B.ST:NCC;NDA-SE.ST:Nordea;NELLY.ST:Nelly Group;NETEL.ST:Netel Holding;NETI-B.ST:Net Insight;
NEWA-B.ST:New Wave;NGS.ST:NGS Group;NIBE-B.ST:NIBE;NICA.ST:Nanologica;NIL-B.ST:Nilörngruppen;NIVI-B.ST:Nivika
Fastigheter;NMAN.ST:Nederman;NOBI.ST:Nobia;NOLA-B.ST:Nolato;NORB-B.ST:Nordisk Bergteknik;NORION.ST:Norion Bank;
NORVA.ST:Norva24 Group;NOTE.ST:NOTE;NP3.ST:NP3 Fastigheter;NPAPER.ST:Nordic Paper Holding;NTEK-B.ST:NOVOTEK;
NWG.ST:Nordic Waterproofing Holding;NYF.ST:Nyfosa;OEM-B.ST:OEM International;ONCO.ST:Oncopeptides;OP.ST:Oscar
Properties Holding;ORES.ST:Öresund;ORRON.ST:Orrön Energy;ORTI-B.ST:Ortivus;ORX.ST:Orexo;OVZON.ST:Ovzon;OX2.ST:OX2;
PACT.ST:Proact IT Group;PCELL.ST:PowerCell Sweden;PEAB-B.ST:Peab;PENG-B.ST:Projektengagemang Sweden;PIERCE.ST:Pierce
Group;PION-B.ST:PION Group;PLAZ-B.ST:Platzer Fastigheter Holding;PNDX-B.ST:Pandox;PREC.ST:Precise Biometrics;
PREV-B.ST:Prevas;PRFO.ST:Profoto Holding;PRIC-B.ST:Pricer;PROB.ST:Probi;PROF-B.ST:Profilgruppen;QLINEA.ST:Q-Linea;
QLIRO.ST:Qliro;RAIL.ST:Railcare Group;RATO-B.ST:Ratos;RAY-B.ST:RaySearch Laboratories;REJL-B.ST:Rejlers;
RESURS.ST:Resurs Holding;RIZZO-B.ST:Rizzo Group;RROS.ST:Rottneros;RUSTA.ST:Rusta;RVRC.ST:RVRC Holding;
SAAB-B.ST:Saab;SAFETY-B.ST:mySafety Group;SAGA-B.ST:Sagax;SAMPO-SDB.ST:Sampo Oyj;SAND.ST:Sandvik;SANION.ST:Saniona;
SAS.ST:SAS;SAVE.ST:Nordnet;SBB-B.ST:SBB;SCA-B.ST:SCA;SCST.ST:Scandi Standard;SDIP-B.ST:Sdiptech;SEAF.ST:Seafire;
SEB-A.ST:SEB;SECT-B.ST:Sectra;SECU-B.ST:Securitas;SEDANA.ST:Sedana Medical;SEZI.ST:Senzime;SF.ST:Stillfront Group;
SFAB.ST:Solid Försäkringsaktiebolag;SGG.ST:Sensys Gatso Group;SHB-A.ST:Handelsbanken;SHOT.ST:Scandic Hotels Group;
SINCH.ST:Sinch;SINT.ST:SinterCast;SIVE.ST:Sivers Semiconductors;SKA-B.ST:Skanska;SKF-B.ST:SKF;SKIS-B.ST:SkiStar;
SLEEP.ST:Sleep Cycle;SLP-B.ST:Swedish Logistic Property;SOBI.ST:Sobi;SOF-B.ST:Softronic;SSAB-A.ST:SSAB;
STAR-B.ST:Starbreeze;STE-R.ST:Stora Enso;STEF-B.ST:Stendörren Fastigheter;STOR-B.ST:Storskogen Group;STRAX.ST:Strax;
STWK.ST:Stockwik Förvaltning;SVED-B.ST:Svedbergs;SVIK.ST:Studsvik;SVOL-B.ST:Svolder;SWEC-B.ST:Sweco;
SWED-A.ST:Swedbank;SYNACT.ST:SynAct Pharma;SYNSAM.ST:Synsam;SYSR.ST:Systemair;TDVOX.ST:Tobii Dynavox;
TEBEDE-A.ST:Tebede;TEL2-B.ST:Tele2;TELIA.ST:Telia;TETY.ST:Tethys Oil;TFBANK.ST:TF Bank;THULE.ST:Thule;
TIETOS.ST:Tietoevry;TIGO-SDB.ST:Millicom Int. Cellular;TOBII.ST:Tobii;TRAC-B.ST:Traction;TRAD.ST:TradeDoubler;
TRANS.ST:Transtema Group;TREL-B.ST:Trelleborg;TRIAN-B.ST:Trianon;TROAX.ST:Troax;TRUE-B.ST:Truecaller;VBG-B.ST:VBG
GROUP;VEFAB.ST:VEF;VESTUM.ST:Vestum;VICO.ST:Vicore Pharma Holding;VIT-B.ST:Vitec Software Group;VITR.ST:Vitrolife;
VIVE.ST:Vivesto;VNV.ST:VNV Global;VOLCAR-B.ST:Volvo Cars;VOLO.ST:Volati;VOLV-B.ST:Volvo;VPLAY-B.ST:Viaplay;
VSURE.ST:Verisure;WALL-B.ST:Wallenstam;WBGR-B.ST:Wästbygg Gruppen;WIHL.ST:Wihlborgs;WISE.ST:Wise Group;
XANO-B.ST:XANO Industri;XBRANE.ST:Xbrane Biopharma;XSPRAY.ST:Xspray Pharma;XVIVO.ST:Xvivo;YUBICO.ST:Yubico
""")


def marknad_for(ticker: str) -> str | None:
    t = ticker.upper()
    for namn, m in MARKNADER.items():
        if t in m["bolag"]:
            return namn
    suf = {".ST": "Stockholm", ".OL": "Oslo", ".CO": "Köpenhamn", ".HE": "Helsingfors", ".AS": "Amsterdam", ".DE": "Tyskland",
           ".PA": "Frankrike", ".L": "Storbritannien", ".SW": "Schweiz"}
    for s, n in suf.items():
        if t.endswith(s):
            return n
    return "USA" if "." not in t and "^" not in t and "=" not in t else None


def namn(ticker: str) -> str:
    for m in MARKNADER.values():
        if ticker in m["bolag"]:
            return m["bolag"][ticker]
    return STOCKHOLM_ALLA.get(ticker, ticker)
