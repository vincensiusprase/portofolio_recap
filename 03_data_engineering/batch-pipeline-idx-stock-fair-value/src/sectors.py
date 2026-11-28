# sectors.py
# Berkas khusus untuk mengelola daftar sektor dan ticker saham

# Ticker tanpa laporan keuangan pada screening terakhir; tetap dicatat, tetapi tidak diproses.
EXCLUDED_NO_FINANCIALS = {
    "ACRO.JK", "AEGS.JK", "AGAR.JK", "AHAP.JK", "AIMS.JK", "AKKU.JK", "AKSI.JK", "ALKA.JK",
    "ALTO.JK", "AMIN.JK", "AMMS.JK", "APII.JK", "AREA.JK", "ASBI.JK", "ASHA.JK", "ASJT.JK",
    "ASPI.JK", "ASPR.JK", "ATAP.JK", "AWAN.JK", "AXIO.JK", "AYLS.JK", "BABY.JK", "BAIK.JK",
    "BAPI.JK", "BATR.JK", "BAUT.JK", "BAYU.JK", "BEER.JK", "BELL.JK", "BIKA.JK", "BIKE.JK",
    "BIMA.JK", "BINO.JK", "BMBL.JK", "BOAT.JK", "BOBA.JK", "BPTR.JK", "BRRC.JK", "BSML.JK",
    "BTON.JK", "CAKK.JK", "CANI.JK", "CASH.JK", "CBPE.JK", "CCSI.JK", "CHEK.JK", "CHEM.JK",
    "CINT.JK", "COAL.JK", "COCO.JK", "CRAB.JK", "CRSN.JK", "CSIS.JK", "DADA.JK", "DEFI.JK",
    "DEWI.JK", "DGNS.JK", "DIGI.JK", "DKHH.JK", "DOSS.JK", "DPNS.JK", "DSFI.JK", "EAST.JK",
    "EKAD.JK", "ELIT.JK", "ENZO.JK", "EPAC.JK", "ERTX.JK", "ESIP.JK", "ESTA.JK", "ESTI.JK",
    "FLMC.JK", "FOOD.JK", "FWCT.JK", "GDYR.JK", "GHON.JK", "GLOB.JK", "GLVA.JK", "GOLD.JK",
    "GPSO.JK", "GRPH.JK", "GRPM.JK", "GTRA.JK", "GULA.JK", "GUNA.JK", "HADE.JK", "HAIS.JK",
    "HAJJ.JK", "HALO.JK", "HBAT.JK", "HDIT.JK", "HGII.JK", "HOPE.JK", "HYGN.JK", "IBFN.JK",
    "ICON.JK", "IDEA.JK", "IKAN.JK", "IKPM.JK", "INCF.JK", "INCI.JK", "INDX.JK", "INOV.JK",
    "INRU.JK", "INTD.JK", "IOTF.JK", "IPAC.JK", "IPPE.JK", "ISAP.JK", "ISEA.JK", "ITIC.JK",
    "JAST.JK", "JATI.JK", "JMAS.JK", "KAQI.JK", "KAYU.JK", "KBAG.JK", "KBLM.JK", "KDSI.JK",
    "KDTN.JK", "KICI.JK", "KING.JK", "KJEN.JK", "KKES.JK", "KLAS.JK", "KLIN.JK", "KMDS.JK",
    "KOBX.JK", "KOCI.JK", "KOKA.JK", "KOPI.JK", "KRYA.JK", "KSIX.JK", "KUAS.JK", "LABA.JK",
    "LABS.JK", "LAJU.JK", "LCKM.JK", "LEAD.JK", "LFLO.JK", "LION.JK", "LIVE.JK", "LMAX.JK",
    "LMPI.JK", "LMSH.JK", "LOPI.JK", "LPIN.JK", "LRNA.JK", "LUCK.JK", "MANG.JK", "MARI.JK",
    "MAXI.JK", "MBTO.JK", "MDKI.JK", "MEDS.JK", "MEJA.JK", "MERI.JK", "MFMI.JK", "MGNA.JK",
    "MPIX.JK", "MPOW.JK", "MPXL.JK", "MSIE.JK", "MTSM.JK", "MTWI.JK", "MUTU.JK", "NANO.JK",
    "NASI.JK", "NAYZ.JK", "NELY.JK", "NICK.JK", "NINE.JK", "NPGF.JK", "NTBK.JK", "NZIA.JK",
    "OBAT.JK", "OBMD.JK", "OILS.JK", "OKAS.JK", "OLIV.JK", "OPMS.JK", "PADA.JK", "PAMG.JK",
    "PANR.JK", "PART.JK", "PDES.JK", "PEVE.JK", "PGJO.JK", "PJHB.JK", "PLAN.JK", "PMMP.JK",
    "PMUI.JK", "PNSE.JK", "POLY.JK", "PPGL.JK", "PPRI.JK", "PSDN.JK", "PTDU.JK", "PTMR.JK",
    "PTPS.JK", "PTPW.JK", "PUDP.JK", "PURA.JK", "PURI.JK", "RAFI.JK", "RBMS.JK", "RCCC.JK",
    "REAL.JK", "RELF.JK", "RELI.JK", "RGAS.JK", "RSCH.JK", "RUNS.JK", "SATU.JK", "SBAT.JK",
    "SBMA.JK", "SCNP.JK", "SEMA.JK", "SICO.JK", "SMGA.JK", "SMKL.JK", "SMKM.JK", "SMLE.JK",
    "SNLK.JK", "SOFA.JK", "SOLA.JK", "SOSS.JK", "SOUL.JK", "SPRE.JK", "SWAT.JK", "SWID.JK",
    "TALF.JK", "TAMA.JK", "TAYS.JK", "TBMS.JK", "TGUK.JK", "TIRA.JK", "TMPO.JK", "TNCA.JK",
    "TOOL.JK", "TOSK.JK", "TOYS.JK", "TRIS.JK", "TRJA.JK", "TRON.JK", "TRUK.JK", "TRUS.JK",
    "TYRE.JK", "UFOE.JK", "UVCR.JK", "VAST.JK", "VERN.JK", "VINS.JK", "VOKS.JK", "VRNA.JK",
    "WAPO.JK", "WGSH.JK", "WICO.JK", "WIDI.JK", "WINR.JK", "WOWS.JK", "YELO.JK", "YOII.JK",
    "ZATA.JK", "ZONE.JK", "ZYRX.JK",
}

SECTOR_CONFIG = {
    "IDXINDUST": [
        "AMFG.JK", "AMIN.JK", "APII.JK", "ARKA.JK", "ARNA.JK", "ASGR.JK", "ASII.JK", "BINO.JK", "BLUE.JK",
        "BNBR.JK", "CAKK.JK", "CCSI.JK", "CRSN.JK", "CTTH.JK", "DYAN.JK", "FOLK.JK", "GPSO.JK", "HEXA.JK", "HOPE.JK",
        "HYGN.JK", "IBFN.JK", "ICON.JK", "IKAI.JK", "IKBI.JK", "IMPC.JK", "INDX.JK", "INTA.JK", "JECC.JK", "JTPE.JK",
        "KBLI.JK", "KBLM.JK", "KIAS.JK", "KING.JK", "KOBX.JK", "KOIN.JK", "KONI.JK", "KUAS.JK", "LABA.JK", "LION.JK", "MARK.JK",
        "MDRN.JK", "MFMI.JK", "MHKI.JK", "MLIA.JK", "MUTU.JK", "NAIK.JK", "NTBK.JK", "PADA.JK", "PIPA.JK", "PTMP.JK",
        "SCCO.JK", "SINI.JK", "SKRN.JK", "SMIL.JK", "SOSS.JK", "SPTO.JK", "TIRA.JK", "TOTO.JK", "UNTR.JK",
        "VISI.JK", "VOKS.JK", "ZBRA.JK"
    ],
    "IDXNONCYC": [
        "AALI.JK", "ADES.JK", "AGAR.JK", "AISA.JK", "ALTO.JK", "AMMS.JK", "AMRT.JK", "ANDI.JK", "ANJT.JK", "ASHA.JK",
        "AYAM.JK", "BEEF.JK", "BEER.JK", "BISI.JK", "BOBA.JK", "BRRC.JK", "BTEK.JK", "BUAH.JK", "BUDI.JK", "BWPT.JK",
        "CAMP.JK", "CBUT.JK", "CEKA.JK", "CLEO.JK", "CMRY.JK", "COCO.JK", "CPIN.JK", "CRAB.JK", "CPRO.JK", "CSRA.JK",
        "DAYA.JK", "DEWI.JK", "DLTA.JK", "DMND.JK", "DPUM.JK", "DSFI.JK", "DSNG.JK", "ENZO.JK", "EPMT.JK", "EURO.JK", "FAPA.JK",
        "FISH.JK", "FLMC.JK", "FOOD.JK", "FORE.JK", "GGRM.JK", "GOOD.JK", "GRPM.JK", "GULA.JK", "GUNA.JK", "GZCO.JK",
        "HERO.JK", "HMSP.JK", "HOKI.JK", "IBOS.JK", "ICBP.JK", "IKAN.JK", "INDF.JK", "IPPE.JK", "ISEA.JK", "ITIC.JK", "JARR.JK",
        "JAWA.JK", "JPFA.JK", "KEJU.JK", "KINO.JK", "KMDS.JK", "LAPD.JK", "LSIP.JK", "MAIN.JK", "MAXI.JK",
        "MBTO.JK", "MGRO.JK", "MIDI.JK", "MKTR.JK", "MLBI.JK", "MLPL.JK", "MPPA.JK", "MRAT.JK", "MSJA.JK", "MYOR.JK", "NANO.JK",
        "NASI.JK", "NAYZ.JK", "NEST.JK", "NSSS.JK", "OILS.JK", "PCAR.JK", "PGUN.JK", "PMMP.JK", "PNGO.JK", "PSDN.JK", "PSGO.JK",
        "PTPS.JK", "RANC.JK", "RLCO.JK", "ROTI.JK", "SDPC.JK", "SGRO.JK", "SIMP.JK", "SIPD.JK", "SKBM.JK", "SKLT.JK",
        "SMAR.JK", "SOUL.JK", "SSMS.JK", "STAA.JK", "STRK.JK", "STTP.JK", "TAPG.JK", "TAYS.JK", "TBLA.JK", "TCID.JK", "TGKA.JK",
        "TGUK.JK", "TLDN.JK", "TRGU.JK", "UCID.JK", "UDNG.JK", "ULTJ.JK", "UNSP.JK", "UNVR.JK", "VICI.JK", "WAPO.JK",
        "WICO.JK", "WIIM.JK", "WINE.JK", "WMPP.JK", "WMUU.JK", "YUPI.JK"
    ],
    "IDXFINANCE": [
        "ABDA.JK", "ADMF.JK", "AGRO.JK", "AGRS.JK", "AHAP.JK", "AMAG.JK", "AMAR.JK", "AMOR.JK", "APIC.JK", "ARTO.JK",
        "ASBI.JK", "ASDM.JK", "ASJT.JK", "ASMI.JK", "ASRM.JK", "BABP.JK", "BACA.JK", "BANK.JK", "BBCA.JK", "BBHI.JK",
        "BBKP.JK", "BBLD.JK", "BBMD.JK", "BBNI.JK", "BBRI.JK", "BBSI.JK", "BBTN.JK", "BBYB.JK", "BCAP.JK", "BCIC.JK",
        "BDMN.JK", "BEKS.JK", "BFIN.JK", "BGTG.JK", "BHAT.JK", "BHIT.JK", "BINA.JK", "BJBR.JK", "BJTM.JK", "BKSW.JK", "BMAS.JK",
        "BMRI.JK", "BNBA.JK", "BNGA.JK", "BNII.JK", "BNLI.JK", "BPFI.JK", "BPII.JK", "BRIS.JK", "BSIM.JK", "BSWD.JK",
        "BTPN.JK", "BTPS.JK", "BVIC.JK", "CASA.JK", "CFIN.JK", "COIN.JK", "DEFI.JK", "DNAR.JK", "DNET.JK", "FUJI.JK", "GSMF.JK", "HBAT.JK",
        "HDFA.JK", "INPC.JK", "IPAC.JK", "JMAS.JK", "KIJA.JK", "LIFE.JK", "LPGI.JK", "LPPS.JK", "MASB.JK", "MAYA.JK", "MCOR.JK", "MEGA.JK",
        "MREI.JK", "MSIE.JK", "MTWI.JK", "NICK.JK", "NISP.JK", "NOBU.JK", "PADI.JK", "PALM.JK", "PANS.JK", "PEGE.JK",
        "PNBN.JK", "PNBS.JK", "PNIN.JK", "PNLF.JK", "POLA.JK", "RELF.JK", "RELI.JK", "SDRA.JK", "SFAN.JK",
        "SMMA.JK", "SRTG.JK", "STAR.JK", "SUPA.JK", "TIFA.JK", "TRIM.JK", "TRUS.JK", "TUGU.JK", "VICO.JK", "VINS.JK",
        "VRNA.JK", "VTNY.JK", "WIDI.JK", "WOMF.JK", "YOII.JK", "YULE.JK"
    ],
    "IDXCYCLIC": [
        "ABBA.JK", "ACES.JK", "ACRO.JK", "AEGS.JK", "AKKU.JK", "ARGO.JK", "ARTA.JK", "ASLC.JK", "AUTO.JK", "BABY.JK",
        "BAIK.JK", "BATA.JK", "BAUT.JK", "BAYU.JK", "BELL.JK", "BIKE.JK", "BIMA.JK", "BLTZ.JK", "BMBL.JK", "BMTR.JK", "BOGA.JK",
        "BOLA.JK", "BOLT.JK", "BRAM.JK", "BUVA.JK", "CARS.JK", "CINT.JK", "CLAY.JK", "CNMA.JK",
        "CSAP.JK", "CSMI.JK", "DEPO.JK", "DFAM.JK", "DIGI.JK", "DOOH.JK", "DOSS.JK", "DRMA.JK", "EAST.JK",
        "ECII.JK", "ENAK.JK", "ERAA.JK", "ERAL.JK", "ERTX.JK", "ESTA.JK", "ESTI.JK", "FAST.JK", "FILM.JK", "FITT.JK",
        "FORU.JK", "FUTR.JK", "GDYR.JK", "GEMA.JK", "GJTL.JK", "GLOB.JK", "GOLF.JK", "GRPH.JK", "GWSA.JK", "HAJJ.JK",
        "HRME.JK", "HRTA.JK", "IDEA.JK", "IMAS.JK", "INDR.JK", "INDS.JK", "INOV.JK", "IPTV.JK", "ISAP.JK",
        "JGLE.JK", "JIHD.JK", "JSPT.JK", "KAQI.JK", "KDTN.JK", "KICI.JK", "KLIN.JK", "KOTA.JK", "KPIG.JK", "LFLO.JK", "LIVE.JK", "LMAX.JK",
        "LMPI.JK", "LPIN.JK", "LPPF.JK", "LUCY.JK", "MAPA.JK", "MAPB.JK", "MAPI.JK", "MARI.JK", "MDIA.JK", "MDIY.JK", "MEJA.JK",
        "MERI.JK", "MGNA.JK", "MGLV.JK", "MICE.JK", "MINA.JK", "MNCN.JK", "MPMX.JK", "MSIN.JK", "MSKY.JK", "MYTX.JK", "NATO.JK",
        "NETV.JK", "OLIV.JK", "PANR.JK", "PART.JK", "PBRX.JK", "PDES.JK", "PGLI.JK", "PJAA.JK", "PLAN.JK", "PMJS.JK", "PMUI.JK",
        "PNSE.JK", "POLU.JK", "POLY.JK", "PSKT.JK", "PTSP.JK", "PZZA.JK", "RAAM.JK", "RAFI.JK", "RALS.JK", "RICY.JK",
        "SBAT.JK", "SCMA.JK", "SCNP.JK", "SHID.JK", "SLIS.JK", "SMSM.JK", "SNLK.JK", "SOFA.JK", "SONA.JK", "SOTS.JK",
        "SPRE.JK", "SSTM.JK", "SWID.JK", "TELE.JK", "TFCO.JK", "TMPO.JK", "TOOL.JK", "TOYS.JK",
        "TRIS.JK", "TYRE.JK", "UFOE.JK", "UNTD.JK", "VERN.JK", "VIVA.JK", "VKTR.JK", "WOOD.JK", "YELO.JK",
        "ZATA.JK", "ZONE.JK"
    ],
    "IDXTECHNO": [
        "AREA.JK", "ATIC.JK", "AWAN.JK", "AXIO.JK", "BELI.JK", "BUKA.JK", "CASH.JK", "CHIP.JK", "CYBR.JK", "DCII.JK",
        "DIVA.JK", "DMMX.JK", "EDGE.JK", "ELIT.JK", "EMTK.JK", "GLVA.JK", "GOTO.JK", "HDIT.JK", "IOTF.JK",
        "IRSX.JK", "JATI.JK", "KIOS.JK", "KREN.JK", "LUCK.JK", "MCAS.JK", "MLPT.JK", "MPIX.JK", "MSTI.JK",
        "MTDL.JK", "NFCX.JK", "NINE.JK", "PGJO.JK", "PTSN.JK", "RUNS.JK", "TFAS.JK", "TOSK.JK",
        "TRON.JK", "UVCR.JK", "WGSH.JK", "WIFI.JK", "WIRG.JK", "ZYRX.JK"
    ],
    "IDXBASIC": [
        "ADMG.JK", "AGII.JK", "AKPI.JK", "ALDO.JK", "ALKA.JK", "ALMI.JK", "AMMN.JK", "ANTM.JK", "APLI.JK", "ARCI.JK",
        "ASPR.JK", "AVIA.JK", "AYLS.JK", "BAJA.JK", "BATR.JK", "BEBS.JK", "BLES.JK", "BMSR.JK", "BRMS.JK", "BRNA.JK",
        "BRPT.JK", "BTON.JK", "CHEM.JK", "CITA.JK", "CLPI.JK", "CMNT.JK", "CTBN.JK", "DAAZ.JK", "DGWG.JK", "DKFT.JK",
        "DPNS.JK", "EKAD.JK", "EMAS.JK", "EPAC.JK", "ESIP.JK", "ESSA.JK", "ETWA.JK", "FASW.JK", "FPNI.JK", "FWCT.JK",
        "GDST.JK", "GGRP.JK", "IFII.JK", "IFSH.JK", "IGAR.JK", "INAI.JK", "INCF.JK", "INCI.JK", "INCO.JK",
        "INKP.JK", "INRU.JK", "INTD.JK", "INTP.JK", "IPOL.JK", "ISSP.JK", "KAYU.JK", "KDSI.JK", "KKES.JK",
        "KMTR.JK", "KRAS.JK", "LMSH.JK", "LTLS.JK", "MBMA.JK", "MDKA.JK", "MDKI.JK", "MINE.JK", "MOLI.JK", "NCKL.JK",
        "NICE.JK", "NICL.JK", "NIKL.JK", "NPGF.JK", "OBMD.JK", "OKAS.JK", "OPMS.JK", "PACK.JK", "PBID.JK", "PDPP.JK",
        "PICO.JK", "PPRI.JK", "PSAB.JK", "PTMR.JK", "SAMF.JK", "SBMA.JK", "SMBR.JK", "SMCB.JK",
        "SMGA.JK", "SMGR.JK", "SMKL.JK", "SMLE.JK", "SOLA.JK", "SPMA.JK", "SQMI.JK", "SRSN.JK", "SULI.JK", "SWAT.JK",
        "TALF.JK", "TBMS.JK", "TINS.JK", "TIRT.JK", "TKIM.JK", "TPIA.JK", "TRST.JK", "UNIC.JK", "WSBP.JK",
        "WTON.JK", "YPAS.JK", "ZINC.JK"
    ],
    "IDXENERGY": [
        "AADI.JK", "ABMM.JK", "ADMR.JK", "ADRO.JK", "AIMS.JK", "AKRA.JK", "ALII.JK", "APEX.JK", "ARII.JK", "ARTI.JK",
        "ATLA.JK", "BBRM.JK", "BESS.JK", "BIPI.JK", "BOAT.JK", "BOSS.JK", "BSML.JK", "BSSR.JK", "BULL.JK", "BUMI.JK",
        "BYAN.JK", "CANI.JK", "CBRE.JK", "CGAS.JK", "CNKO.JK", "COAL.JK", "CUAN.JK", "DEWA.JK", "DOID.JK", "DSSA.JK",
        "DWGL.JK", "ELSA.JK", "ENRG.JK", "FIRE.JK", "GEMS.JK", "GTBO.JK", "GTSI.JK", "HILL.JK", "HITS.JK", "HRUM.JK",
        "HUMI.JK", "IATA.JK", "INDY.JK", "INPS.JK", "ITMA.JK", "ITMG.JK", "KKGI.JK", "KOPI.JK", "LEAD.JK",
        "MAHA.JK", "MBAP.JK", "MBSS.JK", "MCOL.JK", "MEDC.JK", "MKAP.JK", "MTFN.JK", "MYOH.JK", "PGAS.JK", "PKPK.JK",
        "PSAT.JK", "PSSI.JK", "PTBA.JK", "PTIS.JK", "PTRO.JK", "RAJA.JK", "RATU.JK", "RGAS.JK", "RIGS.JK", "RMKE.JK",
        "RMKO.JK", "RUIS.JK", "SEMA.JK", "SGER.JK", "SHIP.JK", "SICO.JK", "SMMT.JK", "SOCI.JK",
        "SUNI.JK", "SURE.JK", "TAMU.JK", "TCPI.JK", "TEBE.JK", "TOBA.JK", "TPMA.JK", "UNIQ.JK", "WINS.JK",
        "WOWS.JK"
    ],
    "IDXHEALTH": [
        "BMHS.JK", "CARE.JK", "CHEK.JK", "DGNS.JK", "DKHH.JK", "DVLA.JK", "HALO.JK", "HEAL.JK", "IKPM.JK", "INAF.JK",
        "IRRA.JK", "KAEF.JK", "KLBF.JK", "LABS.JK", "MDLA.JK", "MEDS.JK", "MERK.JK", "MIKA.JK", "MMIX.JK", "MTMH.JK",
        "OBAT.JK", "OMED.JK", "PEHA.JK", "PEVE.JK", "PRDA.JK", "PRAY.JK", "PRIM.JK", "PYFA.JK", "RSCH.JK", "RSGK.JK",
        "SAME.JK", "SIDO.JK", "SILO.JK", "SOHO.JK", "SRAJ.JK", "SURI.JK", "TSPC.JK"
    ],
    "IDXINFRA": [
        "ACST.JK", "ADHI.JK", "ARKO.JK", "ASLI.JK", "BALI.JK", "BDKR.JK", "BREN.JK", "BUKK.JK", "CASS.JK",
        "CDIA.JK", "CENT.JK", "CMNP.JK", "DATA.JK", "DGIK.JK", "EXCL.JK", "GHON.JK", "GMFI.JK", "GOLD.JK", "HADE.JK",
        "HGII.JK", "IBST.JK", "IDPR.JK", "INET.JK", "IPCC.JK", "IPCM.JK", "ISAT.JK", "JAST.JK", "JKON.JK", "JSMR.JK",
        "KARW.JK", "KBLV.JK", "KEEN.JK", "KETR.JK", "KOKA.JK", "KRYA.JK", "LCKM.JK", "LINK.JK", "MORA.JK",
        "MPOW.JK", "MTEL.JK", "MTPS.JK", "NRCA.JK", "OASA.JK", "PBSA.JK", "PGEO.JK", "PORT.JK", "POWR.JK",
        "PPRE.JK", "PTDU.JK", "PTPP.JK", "PTPW.JK", "RONY.JK", "SMKM.JK", "SSIA.JK", "SUPR.JK", "TAMA.JK", "TBIG.JK",
        "TGRA.JK", "TLKM.JK", "TOPS.JK", "TOTL.JK", "TOWR.JK", "WEGE.JK", "WIKA.JK"
    ],
    "IDXPROPERT": [
        "ADCP.JK", "AMAN.JK", "APLN.JK", "ASPI.JK", "ASRI.JK", "ATAP.JK", "BAPA.JK", "BAPI.JK", "BBSS.JK",
        "BCIP.JK", "BEST.JK", "BIKA.JK", "BIPP.JK", "BKDP.JK", "BKSL.JK", "BSBK.JK", "BSDE.JK", "CBDK.JK", "CBPE.JK",
        "CITY.JK", "CSIS.JK", "CTRA.JK", "DADA.JK", "DART.JK", "DILD.JK", "DMAS.JK", "DUTI.JK",
        "ELTY.JK", "EMDE.JK", "FMII.JK", "GMTD.JK", "GPRA.JK", "GRIA.JK", "HOMI.JK", "INDO.JK", "INPP.JK",
        "JRPT.JK", "KBAG.JK", "KOCI.JK", "KSIX.JK", "LAND.JK", "LPCK.JK", "LPKR.JK", "LPLI.JK", "MANG.JK",
        "MDLN.JK", "MKPI.JK", "MMLP.JK", "MPRO.JK", "MTLA.JK", "MTSM.JK", "NASA.JK", "NIRO.JK", "NZIA.JK", "OMRE.JK",
        "PAMG.JK", "PANI.JK", "PLIN.JK", "POLI.JK", "POLL.JK", "PPRO.JK", "PUDP.JK", "PURI.JK", "PWON.JK",
        "RBMS.JK", "RDTX.JK", "REAL.JK", "RISE.JK", "ROCK.JK", "RODA.JK", "SAGE.JK", "SATU.JK", "SMDM.JK",
        "SMRA.JK", "TARA.JK", "TRIN.JK", "TRUE.JK", "UANG.JK", "URBN.JK", "VAST.JK", "WINR.JK"
    ],
    "IDXTRANS": [
        "AKSI.JK", "ASSA.JK", "BIRD.JK", "BLOG.JK", "BLTA.JK", "BPTR.JK", "CMPP.JK", "DEAL.JK", "ELPI.JK", "GIAA.JK",
        "GTRA.JK", "HAIS.JK", "HATM.JK", "HELI.JK", "IMJS.JK", "JAYA.JK", "KJEN.JK", "KLAS.JK", "LAJU.JK", "LOPI.JK",
        "LRNA.JK", "MIRA.JK", "MITI.JK", "MPXL.JK", "NELY.JK", "PJHB.JK", "PPGL.JK", "PURA.JK", "RCCC.JK", "SAFE.JK", "SAPX.JK",
        "SDMU.JK", "SMDR.JK", "TAXI.JK", "TMAS.JK", "TNCA.JK", "TRJA.JK", "TRUK.JK", "WEHA.JK"
    ]
}


def get_ticker_sector_map(target_sectors: list[str] | None = None) -> dict[str, str]:
    """Kembalikan mapping {ticker: idx_sector} dengan deduplikasi berurutan."""
    selected = (
        [s.strip().upper() for s in target_sectors if s.strip()]
        if target_sectors
        else list(SECTOR_CONFIG.keys())
    )
    ticker_map: dict[str, str] = {}
    for sec in selected:
        for ticker in SECTOR_CONFIG.get(sec, []):
            if ticker in EXCLUDED_NO_FINANCIALS:
                continue
            if ticker not in ticker_map:
                ticker_map[ticker] = sec
    return ticker_map


def get_all_tickers(target_sectors: list[str] | None = None) -> list[str]:
    """Kembalikan list ticker unik untuk sektor yang dipilih (default semua 11 sektor)."""
    return list(get_ticker_sector_map(target_sectors).keys())
