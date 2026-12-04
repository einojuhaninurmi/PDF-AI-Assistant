# Mitä opettelemme tästä toteutuksesta?

## 1. Dokumentti ei ole vain tekstiä

`core.py` määrittelee dokumentin metadatan: nimi, omistaja, tyyppi, versio, tila ja tarkistuspäivät.
Näiden avulla voidaan kertoa, kuka vastaa tiedosta ja milloin se on viimeksi tarkistettu.
RAG ei yksin korjaa vanhentunutta tai ristiriitaista lähdeaineistoa.

## 2. PDF jaetaan sivukohtaisiin tekstipaloihin

Alkuperäisestä toteutuksesta säilyvät 1000 merkin palat ja 200 merkin limitys.
Jokaisella palalla on dokumentin sisältötiivisteeseen perustuva tunniste sekä sivunumero.
Sama tiedosto ei saa uusia tunnisteita vain siksi, että Streamlit suorittaa ohjelman uudelleen.

## 3. SQLite ja Chroma palvelevat eri tarkoituksia

SQLite sisältää dokumenttiluettelon, tarkistustilan ja muutoshistorian. Chroma sisältää tekstipalat ja hakuvektorit.
Haussa hyväksyttävät dokumentit valitaan ensin dokumenttiluettelosta. Vasta sitten niiden tekstipaloista etsitään osumia.
Metadatan korjaaminen ei tarvitse uutta maksullista embedding-kutsua.

## 4. Hakutulos ei vielä ole vastauksen todiste

`store.search()` palauttaa haetut tekstipalat tunnisteilla S1, S2 ja niin edelleen.
Mallin pitää ilmoittaa, mitä paloja se käytti. `validate_answer()` hylkää tunnisteen, jota haussa ei saatu.
Tämä tarkistaa viitteiden olemassaolon, ei vastaustekstin semanttista oikeellisuutta.

## 5. Mitä testit osoittavat?

Ne osoittavat, että ohjelmiston käsittelyketju toimii tarkistetuissa tapauksissa: metadatan säännöt, dokumenttien suodatus,
PDF-käsittely, paikallinen tietokanta, duplikaattien käsittely ja lähdetunnisteiden validointi.
Paikallinen demo ei käytä LLM:ää. Oikeiden OpenAI-vastausten luotettavuus tarvitsee erillisen arviointiaineiston ja aidot mallikutsut.

## Seuraava yhteinen harjoitus

1. Lisää yksi oma pieni PDF luonnoksena ja etsi se dokumenttiluettelosta.
2. Kokeile kysymystä: miksi luonnosta ei löydy oletushaulla?
3. Täytä omistaja, versio ja tarkistuspäivät; merkitse dokumentti tarkistetuksi.
4. Tee sama kysymys uudelleen ja avaa käytetty tekstikatkelma.
5. Lisää täsmälleen sama PDF uudelleen: miksi embedding-kutsua ei tarvita?
6. Kokeile kysymystä, johon aineisto ei vastaa, ja keskustellaan oikeasta pidättäytymisestä.
