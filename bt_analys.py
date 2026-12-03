"""Skriver en tolkning av backtestens resultat i klartext.

Reglerna nedan är öppna tumregler: de avgör rubrik, färg och vilka förklaringar som visas.
"""
import numpy as np


def _p(x, dec=1, sign=False):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "–"
    s = f"{x * 100:.{dec}f} %".replace(".", ",").replace("-", "−")
    return "+" + s if sign and x > 0 else s


def _pe(x, dec=1, sign=True):
    """Procentenheter."""
    s = f"{x * 100:.{dec}f}".replace(".", ",").replace("-", "−")
    return ("+" + s if sign and x > 0 else s) + " procentenheter"


def _palitlighet(res, sam, provade, kol_namn):
    ut = []
    n = len(res)
    if {"Utvecklingsperiod", "Testperiod"} <= set(sam.index):
        u, t = sam.loc["Utvecklingsperiod", "Medelskillnad"], sam.loc["Testperiod", "Medelskillnad"]
        if np.sign(u) == np.sign(t):
            ut.append(("bra", f"Resultatet pekar åt samma håll i utvecklingsperioden ({_pe(u)}) och i testperioden ({_pe(t)}). "
                              "Det tyder på att det inte är en slump."))
        else:
            ut.append(("varning", f"Resultatet byter riktning mellan utvecklingsperioden ({_pe(u)}) och testperioden ({_pe(t)}). "
                                  "Regeln har inte fungerat stabilt över tid – dra inga stora slutsatser."))
    per = res.groupby("ticker")["skillnad"].mean()
    if len(per) >= 2:
        bra = int((per > 0).sum())
        ton = "bra" if bra in (0, len(per)) else "neutral"
        start = (f"Regeln var sämre på alla {len(per)} aktier och index. " if bra == 0 else
                 f"Regeln var bättre på alla {len(per)} aktier och index. " if bra == len(per) else
                 f"Regeln var bättre på {bra} av {len(per)} aktier och index. ")
        ut.append((ton, start
                        + ("Samma utfall överallt gör resultatet mer trovärdigt." if ton == "bra" else
                           "Resultatet skiljer sig mellan aktierna, så det beror delvis på vilken aktie det gäller.")))
    ut.append(("bra" if n >= 300 else "neutral",
               f"Testet bygger på {n} startdatum" + (" – ett stort underlag." if n >= 300 else " – ett ganska litet underlag.")))
    if provade > 3:
        ut.append(("varning", f"Du har provat {provade} olika inställningar. Ju fler försök, desto större risk att det bästa "
                              "resultatet bara är tur (Harvey, Liu & Zhu 2016)."))
    return ut


def gav(res, sam, horisont, vikter, provade):
    h = sam.loc["Hela perioden"]
    vann, diff = h["Andel där regeln vann"], h["Medelskillnad"]
    direkt, steg = h["direkt"], h["steg"]
    oinv = float(res["oinvesterat"].mean())
    f2 = float(res["fylld_2"].mean())
    f3 = float(res["fylld_3"].mean()) if res["fylld_3"].notna().any() else None
    snitt = float(res["snittkurs_mot_start"].mean())

    if diff > 0.005 and vann > 0.55:
        dom, farg = "Regeln fungerade", "gron"
        rubrik = f"Att köpa i steg gav i snitt {_pe(diff)} bättre resultat än att köpa allt direkt."
    elif diff < -0.005 and vann < 0.45:
        dom, farg = "Regeln fungerade inte", "rod"
        rubrik = f"Att köpa i steg gav i snitt {_pe(diff)} sämre resultat än att köpa allt direkt."
    else:
        dom, farg = "Ingen tydlig skillnad", "gul"
        rubrik = "Att köpa i steg och att köpa allt direkt gav ungefär samma resultat."
    ingress = (f"Efter {horisont} månader gav köp i steg bättre resultat i {_p(vann, 0)} av fallen. "
               f"Allt direkt gav i snitt {_p(direkt, 1, True)}, i steg {_p(steg, 1, True)}.")

    varfor = []
    if direkt > 0.03:
        varfor.append(f"**Marknaden steg oftare än den föll.** Att köpa allt direkt gav i snitt {_p(direkt, 0, True)} på "
                      f"{horisont} månader. Pengar som väntar på ett stöd missar den uppgången.")
    if oinv >= 0.10:
        varfor.append(f"**Stöden nåddes ofta inte.** Steg 2 köptes i {_p(f2, 0)} av fallen"
                      + (f" och steg 3 i {_p(f3, 0)}" if f3 is not None else "")
                      + f". I snitt låg **{_p(oinv, 0)} av pengarna kvar oinvesterade** under hela perioden.")
    if snitt > -0.04:
        varfor.append(f"**Vinsten när stöden nåddes var liten.** Snittkursen blev bara {_p(abs(snitt), 1)} lägre än "
                      "startkursen – för lite för att väga upp pengarna som stod utanför marknaden.")
    else:
        varfor.append(f"**Stöden gav en klart bättre snittkurs:** {_p(abs(snitt), 1)} lägre än startkursen.")
    if diff > 0:
        varfor.append("**Stegen skyddade i nedgångar.** När kursen föll köptes resten billigare, vilket lyfte resultatet.")

    inte = [
        "**Ränta på väntande pengar.** I testet gav oinvesterade pengar 0 %. På ett sparkonto hade de gett lite ränta.",
        "**Trygghet och ånger.** Testet mäter bara avkastning. Att köpa i steg kan ge mindre ånger vid stora fall – det har ett värde.",
        "**Var köpet startar.** Din checklista gör att du redan köper nära ett stöd. Testet startar på vilken dag som helst.",
    ]
    if diff < 0:
        gora = ["**Köp resten efter en tid:** når kursen inte stödet inom 2–3 månader köper du resten ändå. Då står inga pengar "
                "utanför marknaden.",
                f"**Större första köp:** t.ex. 60/20/20 i stället för {'/'.join(str(round(v * 100)) for v in vikter)}.",
                "**Steg bara i nedåtgående trend:** ligger kursen över sitt 200-dagars medelvärde köper du allt direkt."]
    else:
        gora = ["**Behåll regeln** och följ upp resultatet i journalen.",
                "**Testa en kortare köpperiod** för att minska tiden pengarna står utanför marknaden."]
    return {"dom": dom, "farg": farg, "rubrik": rubrik, "ingress": ingress, "varfor": varfor,
            "palitlighet": _palitlighet(res, sam, provade, "steg"), "inte": inte, "gora": gora}


def sakra(res, sam, horisont, troskel, andel, provade):
    h = sam.loc["Hela perioden"]
    vann, diff = h["Andel där regeln vann"], h["Medelskillnad"]
    behall, sak = h["behall"], h["sakra"]
    dd_b, dd_s = float(res["maxdd_behall"].mean()), float(res["maxdd_sakra"].mean())
    dd_vinst = dd_s - dd_b  # positivt = mindre nedgång med regeln
    salj = float(res["antal_salj"].mean())
    ingen = float((res["antal_salj"] == 0).mean())

    if diff > 0.005 and vann > 0.55:
        dom, farg = "Regeln fungerade", "gron"
        rubrik = f"Att säkra vinst gav i snitt {_pe(diff)} bättre resultat än att behålla allt."
    elif diff < -0.005 and dd_vinst > 0.02:
        dom, farg = "En avvägning", "gul"
        rubrik = (f"Att säkra vinst gav {_pe(diff)} lägre avkastning, men nedgångarna blev i snitt "
                  f"{_pe(dd_vinst, sign=False)} mindre.")
    elif diff < -0.005:
        dom, farg = "Regeln fungerade inte", "rod"
        rubrik = f"Att säkra vinst gav i snitt {_pe(diff)} sämre resultat utan att minska nedgångarna nämnvärt."
    else:
        dom, farg = "Ingen tydlig skillnad", "gul"
        rubrik = "Att säkra vinst och att behålla allt gav ungefär samma resultat."
    ingress = (f"Efter {horisont} månader var regeln bättre i {_p(vann, 0)} av fallen. Behålla allt gav i snitt "
               f"{_p(behall, 1, True)}, säkra {_p(sak, 1, True)}. Största nedgång: {_p(dd_b, 0)} mot {_p(dd_s, 0)}.")

    varfor = []
    if diff < 0:
        varfor.append(f"**Aktier som stigit {_p(troskel, 0)} fortsatte ofta att stiga.** Det sålda gick miste om den "
                      "fortsatta uppgången. Det stämmer med forskningen om momentum: vinnare tenderar att fortsätta vinna "
                      "på kort sikt (Jegadeesh & Titman 1993).")
    else:
        varfor.append("**Uppgångarna följdes ofta av nedgångar.** Att sälja en del på toppen låste in vinster som annars försvann.")
    varfor.append(f"**Regeln slog till i snitt {str(round(salj, 1)).replace('.', ',')} gånger** per startdatum. "
                  f"I {_p(ingen, 0)} av fallen nåddes aldrig +{_p(troskel, 0)}, och då blev det ingen skillnad alls.")
    if dd_vinst > 0.01:
        varfor.append(f"**Resan blev lugnare.** Med pengar på kontot blev den största nedgången i snitt "
                      f"{_pe(dd_vinst, sign=False)} mindre.")

    inte = [
        "**Ränta på sålda pengar.** I testet gav de 0 %. Återinvesterade i nästa köp hade de kunnat ge mer.",
        "**Skatt.** På ett vanligt depåkonto beskattas varje vinst vid försäljning. På ISK påverkas inte skatten av försäljningar.",
        "**Känslan.** Att ha säkrat en del gör det lättare att sitta kvar med resten när kursen svänger.",
    ]
    if diff < 0:
        gora = [f"**Sälj en mindre andel:** t.ex. 10–15 % i stället för {_p(andel, 0)}.",
                f"**Höj tröskeln:** t.ex. +50 % i stället för +{_p(troskel, 0)}.",
                "**Använd en följande stop-loss i stället:** sälj bara när kursen faller en viss procent från toppen."]
    else:
        gora = ["**Behåll regeln** och följ upp i journalen.",
                "**Testa en lägre tröskel** för att se om det blir ännu bättre – men akta dig för för många försök."]
    return {"dom": dom, "farg": farg, "rubrik": rubrik, "ingress": ingress, "varfor": varfor,
            "palitlighet": _palitlighet(res, sam, provade, "sakra"), "inte": inte, "gora": gora}


def hogsta(sam, hand, n, tyst_ar, provade, index_namn="OMXS30", bara_omx=True):
    """Tolkning av händelsestudien 'ny n-dagars högsta efter lång tystnad'."""
    rad = sam.set_index("Horisont")
    huvud = "1 år" if "1 år" in rad.index else ("6 månader" if "6 månader" in rad.index else rad.index[-1])
    h = rad.loc[huvud]
    antal = int(rad["Signaler"].max())
    mot = h["Mot normalläge"]
    if antal < 20:
        dom, farg = "För få signaler", "gul"
        rubrik = f"Bara {antal} signaler – för få för att säga om signalen fungerar."
    elif mot > 0.02 and h["Andel positiva"] > 0.55:
        dom, farg = "Signalen har fungerat", "gron"
        rubrik = f"Efter en signal steg aktierna i snitt {_pe(mot)} mer än normalt på {huvud.lower()}."
    elif mot < -0.02:
        dom, farg = "Signalen har inte fungerat", "rod"
        rubrik = f"Efter en signal gick aktierna i snitt {_pe(mot)} sämre än normalt på {huvud.lower()}."
    else:
        dom, farg = "Ingen tydlig fördel", "gul"
        rubrik = f"Efter en signal gick aktierna ungefär som vanligt ({_pe(mot)} mot normalläget på {huvud.lower()})."
    delar = [f"{k.lower()} {_p(rad.loc[k, 'Snitt'], 1, True)}" for k in rad.index]
    ingress = (f"{antal} gånger slog en aktie ny {n}-dagars högsta för första gången på {str(tyst_ar).replace('.', ',')} år. "
               f"Snittavkastning efter signalen: " + ", ".join(delar) + ".")

    varfor = []
    kort = rad.loc["1 månad"] if "1 månad" in rad.index else None
    if kort is not None:
        varfor.append(f"**På kort sikt (1 månad)** gick aktierna {_p(kort['Snitt'], 1, True)} i snitt, mot "
                      f"{_p(kort['Normalläge'], 1, True)} normalt. Andel positiva: {_p(kort['Andel positiva'], 0)}.")
    varfor.append(f"**På {huvud.lower()}** blev avkastningen {_p(h['Snitt'], 1, True)} i snitt mot {_p(h['Normalläge'], 1, True)} "
                  "normalt" + (f", och {index_namn} slogs i {_p(h['Slog index'], 0)} av fallen." if index_namn else "."))
    if mot > 0:
        varfor.append("**Det stämmer med forskningen om momentum:** aktier nära sina högsta nivåer har historiskt fortsatt "
                      "att gå bättre än andra (George & Hwang 2004), och trender tenderar att hålla i sig ett tag "
                      "(Moskowitz, Ooi & Pedersen 2012).")
    else:
        varfor.append("**Forskningen pekar annars åt andra hållet:** aktier nära sina högsta nivåer har historiskt fortsatt "
                      "att gå bättre (George & Hwang 2004). Att det inte syns här kan bero på få signaler eller på att "
                      "kravet på två års tystnad fångar bolag i svag form.")

    pal = []
    pal.append(("bra" if antal >= 50 else "varning" if antal < 20 else "neutral",
                f"Testet bygger på {antal} signaler. " + ("Det är ett rimligt underlag." if antal >= 50 else
                "Det är lite – ett par enstaka affärer kan påverka snittet mycket.")))
    t = h["t-värde"]
    if t == t:  # inte NaN
        pal.append(("bra" if abs(t) >= 3 else "neutral" if abs(t) >= 2 else "varning",
                    f"t-värdet är {str(round(t, 1)).replace('.', ',')}. "
                    + ("Det är över 3 – starkt statistiskt stöd." if abs(t) >= 3 else
                       "Det är under 3, så resultatet kan vara slump (Harvey, Liu & Zhu 2016 föreslår minst 3)." )))
    if len(hand) >= 10 and huvud in hand:
        grans = hand["start"].min() + (hand["start"].max() - hand["start"].min()) * 0.7
        tidig, sen = hand[hand["start"] <= grans][huvud].dropna(), hand[hand["start"] > grans][huvud].dropna()
        if len(tidig) and len(sen):
            samma = np.sign(tidig.mean() - h["Normalläge"]) == np.sign(sen.mean() - h["Normalläge"])
            pal.append(("bra" if samma else "varning",
                        f"Tidiga signaler gav {_p(tidig.mean(), 1, True)}, senare {_p(sen.mean(), 1, True)}. "
                        + ("Samma riktning – resultatet verkar stabilt." if samma else "Olika riktning – resultatet är inte stabilt.")))
    if provade > 3:
        pal.append(("varning", f"Du har provat {provade} olika inställningar. Ju fler försök, desto större risk att det "
                               "bästa resultatet är tur."))

    inte = []
    if bara_omx:
        inte.append("**Överlevnadsbias.** Testet använder dagens OMXS30-bolag. Bolag som åkt ur indexet eller gått dåligt "
                    "saknas, vilket gör resultatet något för optimistiskt.")
    if index_namn:
        inte.append(f"**Index utan utdelningar.** Aktiernas avkastning inkluderar utdelningar men {index_namn}-indexet gör det "
                    "inte, så jämförelsen mot index blir något för positiv för aktier. Jämförelsen mot normalläget är rättvisare.")
    inte.append("**Courtage och spread** är inte medräknade. På kort sikt (1 vecka) kan de äta upp hela skillnaden.")
    inte.append("**Råvaror och krypto** saknar utdelning och rör sig av andra skäl än aktier – jämför helst mot normalläget, "
                "inte mot ett aktieindex.")
    gora = ["**Följ upp signalen \"på papper\"** i journalen i några månader innan du använder den med riktiga pengar.",
            "**Kombinera med regelboken:** en signal ersätter inte checklistan innan köp.",
            "**Testa en kortare tystnadsperiod** (t.ex. 1 år) för fler signaler – men bestäm dig i förväg, inte efter "
            "att ha sett resultatet."]
    return {"dom": dom, "farg": farg, "rubrik": rubrik, "ingress": ingress, "varfor": varfor,
            "palitlighet": pal, "inte": inte, "gora": gora}


def _konsekvent(rad_utv, rad_test, kol):
    """True om skillnaden pekar åt samma håll i båda perioderna."""
    return np.sign(rad_utv[kol]) == np.sign(rad_test[kol])


def trend(res, dagar, provade):
    hela = res[res["period"] == "Hela perioden"]
    d_cagr = float((hela["cagr_s"] - hela["cagr_h"]).mean())
    d_dd = float((hela["dd_s"] - hela["dd_h"]).mean())  # positivt = mindre nedgång
    d_sharpe = float((hela["sharpe_s"] - hela["sharpe_h"]).mean())
    tid = float(hela["tid"].mean())
    if d_cagr > 0.005 and d_dd > 0.03:
        dom, farg = "Regeln fungerade", "gron"
        rubrik = f"Trendfiltret gav både högre avkastning ({_pe(d_cagr)} per år) och mindre nedgångar."
    elif d_dd > 0.05 and d_sharpe >= -0.05:
        dom, farg = "En avvägning", "gul"
        rubrik = (f"Trendfiltret gav {_pe(d_cagr)} per år i avkastning, men de största nedgångarna blev "
                  f"{_pe(d_dd, sign=False)} mindre.")
    elif d_cagr < -0.005 and d_dd <= 0.03:
        dom, farg = "Regeln fungerade inte", "rod"
        rubrik = f"Trendfiltret gav {_pe(d_cagr)} per år i avkastning utan att skydda nämnvärt mot nedgångar."
    else:
        dom, farg = "Ingen tydlig skillnad", "gul"
        rubrik = "Trendfiltret och att bara äga gav ungefär samma resultat."
    ingress = (f"I snitt över {len(hela)} tillgångar: årlig avkastning {_p(hela['cagr_s'].mean(), 1, True)} med filter mot "
               f"{_p(hela['cagr_h'].mean(), 1, True)} utan. Största nedgång {_p(hela['dd_s'].mean(), 0)} mot "
               f"{_p(hela['dd_h'].mean(), 0)}. Tid i marknaden: {_p(tid, 0)}.")
    varfor = [
        f"**Filtret hoppar av i långa nedgångar.** När kursen faller under {dagar}-dagars medelvärdet säljs allt, och det "
        "skyddar mot de riktigt stora krascherna – där kommer den mindre nedgången ifrån.",
        "**Men det kostar i sidledes marknader.** Kursen korsar medelvärdet fram och tillbaka, och varje gång säljer man lite "
        f"lägre och köper lite högre. I snitt gjordes {round(float(hela['affarer'].mean()))} byten per tillgång.",
        f"**Pengarna är utanför marknaden {_p(1 - tid, 0)} av tiden** och missar ofta de första dagarna i en ny uppgång.",
    ]
    if d_sharpe > 0.05:
        varfor.append(f"**Avkastningen per risk (Sharpekvot) blev bättre** med filtret ({'+' if d_sharpe > 0 else ''}"
                      f"{str(round(d_sharpe, 2)).replace('.', ',')}).")
    pal = []
    utv, test = res[res["period"] == "Utvecklingsperiod"], res[res["period"] == "Testperiod"]
    if len(utv) and len(test):
        u = float((utv["dd_s"] - utv["dd_h"]).mean()); t_ = float((test["dd_s"] - test["dd_h"]).mean())
        uc = float((utv["cagr_s"] - utv["cagr_h"]).mean()); tc = float((test["cagr_s"] - test["cagr_h"]).mean())
        pal.append(("bra" if np.sign(u) == np.sign(t_) else "varning",
                    f"Skyddet mot nedgångar: {_pe(u, sign=False)} i utvecklingsperioden och {_pe(t_, sign=False)} i testperioden. "
                    + ("Samma riktning – stabilt." if np.sign(u) == np.sign(t_) else "Olika riktning – inte stabilt.")))
        pal.append(("bra" if np.sign(uc) == np.sign(tc) else "varning",
                    f"Avkastningsskillnaden: {_pe(uc)} i utvecklingsperioden och {_pe(tc)} i testperioden."))
    battre = int(((hela["dd_s"] - hela["dd_h"]) > 0).sum())
    pal.append(("bra" if battre == len(hela) else "neutral",
                f"Filtret minskade den största nedgången på {battre} av {len(hela)} tillgångar."))
    pal.append(("bra", "Forskningen stödjer resultatet i stort: Faber (2007) fann att ett 10-månaders medelvärde minskade "
                       "nedgångarna kraftigt på index med ungefär samma avkastning."))
    if provade > 3:
        pal.append(("varning", f"Du har provat {provade} olika inställningar – välj helst 200 dagar i förväg och håll fast vid det."))
    inte = ["**Skatt.** På ett vanligt depåkonto ger varje försäljning skatt. På ISK spelar det ingen roll.",
            "**Utdelningar.** Index utan utdelningar (t.ex. ^OMX) gör att att-bara-äga ser något sämre ut än i verkligheten.",
            "**Känslan.** Att sälja allt när alla andra är rädda – och köpa tillbaka när kursen redan stigit – är svårare i "
            "verkligheten än i ett test."]
    gora = ["**Använd filtret på index, inte enskilda aktier.** Det är där forskningen har starkast stöd.",
            "**Kombinera med regel 4:** filtret kan vara ett sätt att säkra den långsiktiga portföljen i djupa nedgångar.",
            "**Testa ett månadsfilter** (kolla bara sista dagen i månaden) för färre falska signaler – bestäm i förväg."]
    return {"dom": dom, "farg": farg, "rubrik": rubrik, "ingress": ingress, "varfor": varfor, "palitlighet": pal,
            "inte": inte, "gora": gora}


def swing(s, a, provade):
    snitt, jfr = s["snitt"], s["jfr"]
    diff = snitt - jfr
    if s["antal"] < 30:
        dom, farg = "För få affärer", "gul"
        rubrik = f"Bara {s['antal']} affärer – för få för en slutsats."
    elif snitt > 0.003 and diff > 0.003 and (s["profitfaktor"] or 0) > 1.1:
        dom, farg = "Regeln fungerade", "gron"
        rubrik = f"Swingregeln gav i snitt {_p(snitt, 1, True)} per affär efter courtage – bättre än att bara äga aktien lika länge."
    elif snitt < 0 or diff < -0.003:
        dom, farg = "Regeln fungerade inte", "rod"
        rubrik = f"Swingregeln gav i snitt {_p(snitt, 1, True)} per affär efter courtage – sämre än att bara äga aktien lika länge."
    else:
        dom, farg = "Ingen tydlig fördel", "gul"
        rubrik = f"Swingregeln gav i snitt {_p(snitt, 1, True)} per affär – ungefär som att bara äga aktien lika länge."
    ingress = (f"{s['antal']} affärer. {_p(s['traffsakerhet'], 0)} gick med vinst. Snittvinst {_p(s['snittvinst'], 1, True)}, "
               f"snittförlust {_p(s['snittforlust'], 1, True)}. En affär varade i snitt {round(s['dagar'])} handelsdagar.")
    o = s["orsaker"]
    varfor = [
        f"**Hur affärerna slutade:** {_p(o.get('Motstånd', 0), 0)} nådde motståndet, {_p(o.get('Stop-loss', 0), 0)} stoppades ut "
        f"och {_p(o.get('Tiden ute', 0), 0)} såldes när tiden gick ut.",
        f"**Jämförelse:** att bara äga aktien lika många dagar från samma köpdag gav i snitt {_p(jfr, 1, True)}. "
        f"Regeln gav {_pe(diff)} {'mer' if diff > 0 else 'mindre'} per affär.",
        f"**Profitfaktor {str(round(s['profitfaktor'], 2)).replace('.', ',') if s['profitfaktor'] == s['profitfaktor'] else '–'}:** "
        "summan av alla vinster delat med summan av alla förluster. Över 1 betyder att vinsterna var större totalt.",
        "**Courtaget väger tungt.** Med korta affärer och små vinster per affär äter avgifterna en stor del av resultatet.",
    ]
    pal = []
    t = s["t"]
    if t == t:
        pal.append(("bra" if abs(t) >= 3 else "neutral" if abs(t) >= 2 else "varning",
                    f"t-värdet för snittet per affär är {str(round(t, 1)).replace('.', ',')}. "
                    + ("Starkt stöd." if abs(t) >= 3 else "Under 3 – resultatet kan vara slump.")))
    if len(a) >= 20:
        grans = a["start"].min() + (a["start"].max() - a["start"].min()) * 0.7
        u, te = a[a["start"] <= grans]["avk"].mean(), a[a["start"] > grans]["avk"].mean()
        pal.append(("bra" if np.sign(u) == np.sign(te) else "varning",
                    f"Snitt per affär: {_p(u, 1, True)} i utvecklingsperioden, {_p(te, 1, True)} i testperioden."))
    per = a.groupby("ticker")["avk"].mean()
    if len(per) >= 2:
        pal.append(("neutral", f"Regeln gav plus på {int((per > 0).sum())} av {len(per)} aktier/index."))
    pal.append(("neutral", "Forskningen: Osler (2000) fann att stöd och motstånd har viss förklaringskraft på kort sikt, "
                           "men flera studier visar att fördelen ofta försvinner efter avgifter."))
    if provade > 3:
        pal.append(("varning", f"Du har provat {provade} olika inställningar. Var extra försiktig med swingregler – de är lätta att överanpassa."))
    inte = ["**Din egen bedömning.** Testet hittar stöd mekaniskt. Du väljer stöd med ögonen och kombinerar med nyheter och källor.",
            "**Spread i mindre aktier** kan vara större än courtaget i testet.",
            "**Flera affärer samtidigt.** Testet gör en affär i taget per aktie och räknar inte hur kapitalet räcker till alla."]
    gora = ["**Följ swingaffärerna i journalen** och jämför ditt verkliga resultat med testets.",
            "**Höj kravet på studsen**, t.ex. att volymen ska vara hög – bestäm i förväg.",
            "**Använd regeln som filter, inte ensam signal:** kombinera med trendfiltret eller dina källor."]
    return {"dom": dom, "farg": farg, "rubrik": rubrik, "ingress": ingress, "varfor": varfor, "palitlighet": pal,
            "inte": inte, "gora": gora}


def krut(res, sam, horisont, reserv, nivaer, ranta, provade):
    h = sam.loc["Hela perioden"]
    vann, diff = h["Andel där regeln vann"], h["Medelskillnad"]
    dd_f, dd_k = float(res["dd_full"].mean()), float(res["dd_krut"].mean())
    dd_vinst = dd_k - dd_f
    if diff > 0.005 and vann > 0.55:
        dom, farg = "Regeln fungerade", "gron"
        rubrik = f"Att hålla {_p(reserv, 0)} i reserv för börsfall gav i snitt {_pe(diff)} bättre resultat."
    elif diff < -0.005 and dd_vinst > 0.02:
        dom, farg = "En avvägning", "gul"
        rubrik = (f"Reserven gav {_pe(diff)} lägre avkastning, men de största nedgångarna blev "
                  f"{_pe(dd_vinst, sign=False)} mindre.")
    elif diff < -0.005:
        dom, farg = "Regeln fungerade inte", "rod"
        rubrik = f"Att hålla reserv gav i snitt {_pe(diff)} sämre resultat än att vara fullt investerad."
    else:
        dom, farg = "Ingen tydlig skillnad", "gul"
        rubrik = "Med och utan reserv gav ungefär samma resultat."
    niv = " och ".join(_p(n, 0) for n in nivaer)
    ingress = (f"Efter {horisont // 12} år var reserven bättre i {_p(vann, 0)} av fallen. Fullt investerad gav i snitt "
               f"{_p(h['full'], 1, True)}, med reserv {_p(h['krut'], 1, True)}. Största nedgång {_p(dd_f, 0)} mot {_p(dd_k, 0)}.")
    varfor = [
        f"**Reserven användes i snitt {str(round(float(res['kop'].mean()), 1)).replace('.', ',')} gånger** per startdatum "
        f"– varje gång kursen föll {niv} från toppen.",
        f"**Väntande pengar kostar.** Marknaden stiger oftare än den faller, så {_p(reserv, 0)} som väntar missar uppgången "
        f"{'(även med ' + _p(ranta, 1) + ' ränta)' if ranta else '(utan ränta i testet)'}.",
        "**Men i djupa krascher lönar det sig.** När index faller 20–40 % köper reserven billigt, och det lyfter resultatet efteråt.",
    ]
    pal = _palitlighet(res, sam, provade, "krut")
    inte = ["**Psykologin.** Att faktiskt köpa när index fallit 20 % är svårt – testet köper alltid.",
            "**Månadssparande.** Testet utgår från en klumpsumma. Sparar du varje månad fungerar nya pengar redan som en reserv.",
            "**Skatt och courtage** vid återuppbyggnad av reserven är förenklade."]
    gora = ["**Låt månadssparandet vara ditt torra krut** i stället för en stor reserv som väntar.",
            "**Mindre reserv:** testa 10 % i stället för 20 %.",
            "**Köp vid djupare fall:** t.ex. −15 % och −30 %, så att reserven bara används i verkliga krascher."]
    return {"dom": dom, "farg": farg, "rubrik": rubrik, "ingress": ingress, "varfor": varfor, "palitlighet": pal,
            "inte": inte, "gora": gora}


def kombination(res, provade):
    bas = res.iloc[0]
    hjalper, stjalper, for_fa = [], [], []
    for _, r in res.iloc[1:].iterrows():
        if r["antal"] < 30:
            for_fa.append(r["Variant"])
            continue
        du, dt = r["utv"] - bas["utv"], r["test"] - bas["test"]
        if du > 0 and dt > 0:
            hjalper.append((r["Variant"], r["snitt"] - bas["snitt"]))
        elif du < 0 and dt < 0:
            stjalper.append((r["Variant"], r["snitt"] - bas["snitt"]))
    if hjalper:
        dom, farg = "Några filter hjälper", "gron"
        rubrik = "Filter som förbättrade resultatet i båda perioderna: " + ", ".join(v.replace("+ ", "") for v, _ in hjalper) + "."
    elif stjalper and not hjalper:
        dom, farg = "Filtren hjälpte inte", "rod"
        rubrik = "Inget filter förbättrade swingregeln stabilt – flera gjorde den sämre."
    else:
        dom, farg = "Ingen tydlig effekt", "gul"
        rubrik = "Inget filter förbättrade resultatet i både utvecklings- och testperioden."
    ingress = (f"Utan filter: {int(bas['antal'])} affärer, {_p(bas['snitt'], 2, True)} i snitt per affär. "
               "Varje filter läggs till ett i taget, och sist alla tillsammans.")
    varfor = []
    for v, d in hjalper:
        varfor.append(f"**{v.replace('+ ', '')} hjälpte:** {_pe(d, 2)} per affär jämfört med utan filter, och bättre i båda perioderna.")
    for v, d in stjalper:
        varfor.append(f"**{v.replace('+ ', '')} stjälpte:** {_pe(d, 2)} per affär, sämre i båda perioderna.")
    if for_fa:
        varfor.append("**För få affärer (under 30) för att bedöma:** " + ", ".join(v.replace("+ ", "") for v in for_fa)
                      + ". Ju fler filter, desto färre affärer – och desto osäkrare resultat.")
    varfor.append("**Fler filter ger alltid färre affärer.** Ett filter är bara värt något om snittet per affär blir bättre "
                  "– inte bara om antalet minskar.")
    pal = [("neutral", "Ett filter räknas som hjälpsamt bara om det förbättrar resultatet i både utvecklings- och testperioden."),
           ("varning" if provade > 3 else "neutral",
            f"Du har provat {provade} olika inställningar. Kombinationstester är där överanpassning är lättast – "
            "bestäm gränserna (t.ex. RSI 40, 15 %) i förväg.")]
    inte = ["**Fundamenta, insiderköp och makro** ingår inte – de kräver historisk data som inte finns gratis.",
            "**Överlevnadsbias** om du testar dagens OMXS30-bolag.",
            "**Din egen bedömning** av stöd och nyheter."]
    gora = ["**Behåll bara filter som hjälper i båda perioderna** och lägg in dem i checklistan innan köp.",
            "**Använd screeningen** för att hitta bolag som klarar de filter som visat sig hjälpa.",
            "**Följ upp i journalen** – fungerar filtren lika bra med riktiga pengar?"]
    return {"dom": dom, "farg": farg, "rubrik": rubrik, "ingress": ingress, "varfor": varfor, "palitlighet": pal,
            "inte": inte, "gora": gora}
