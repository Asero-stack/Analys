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
