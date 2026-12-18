"""D-158 (2026-12-16): the dated parent table for the market reaction test. Pure.

Every census sponsor (D-157: at least 10 unreached industry trials) classified as on NYSE or Nasdaq,
itself or its parent, or as listed abroad with a US OTC ADR (`docs/market_reaction/
sponsor_census_classified.csv`), has a row here or a stated reason in LEFT (D-155 rule 2). A row
is a fact about a sponsor, never about a trial: it applies to every trial of that sponsor whose
date falls in [start, end), whatever its label. Listed abroad only and private sponsors are left
(the owner, D-158); the tail's sponsors are left (their share is known, D-157 RESULT).

ROUTES. "us": the trial's stock is the US-listed company named by `resolve`, priced at `ticker`
(the ticker traded at the readout), and it must pass the SEC stages (a periodic report before
primary completion, an 8-K or 6-K in the window) on that company's filings. "otc": the stock is a
US OTC ADR (`ticker`); the company files nothing with SEC (Level I, Rule 12g3-2(b)), so no SEC
stage applies and the announcement day must come from elsewhere (step 2). OTC trials are a
measurement of their own (the owner: they carry more risk).

RESOLVE (for "us", on the owner's machine). "ticker": the parent's CURRENT ticker in the pinned
ticker file names exactly one CIK (for a parent that still exists); "name": SEC names (alternates
separated by " ; ", tried in order) matched by sponsor_coverage's tier A key: the first that names
any CIK gives the candidates (for a company since gone); "cik": the census key's own CIK. When a
name gives several CIKs (D-158 RESULT: a company and an older registrant of the same name), the
one candidate filing periodic reports at the trial's date is used, else none (outcome-blind, per
trial: market_reaction.pick_reporting). A row that does not resolve leaves its trials unreached.

The facts are the assistant's knowledge (cutoff mid-2026), dated; "date approximate" marks dates
not checked to the day. Columns: key type, key (exactly as the census), route, resolve, value,
ticker at the readout, start, end, basis.
"""
from __future__ import annotations

from datetime import date
from typing import NamedTuple, Optional

ROUTE_US, ROUTE_OTC = "us", "otc"
RESOLVE_TICKER, RESOLVE_NAME, RESOLVE_CIK, RESOLVE_NONE = "ticker", "name", "cik", "-"
KEY_TYPES = ("name", "cik")


class Row(NamedTuple):
    route: str
    resolve: str
    value: str
    ticker: str
    start: Optional[date]
    end: Optional[date]
    basis: str


ROWS = (
    ('name', 'AstraZeneca', 'us', 'ticker', 'AZN', 'AZN', '', '', 'AstraZeneca PLC ADS (NYSE, Nasdaq from 2021; same ticker)'),
    ('name', 'Novartis Pharmaceuticals', 'us', 'ticker', 'NVS', 'NVS', '', '', 'Novartis AG ADS, NYSE'),
    ('name', 'Merck Sharp & Dohme LLC', 'us', 'ticker', 'MRK', 'MRK', '', '', 'Merck & Co., NYSE'),
    ('name', 'Janssen Research & Development, LLC', 'us', 'ticker', 'JNJ', 'JNJ', '', '', 'a Johnson & Johnson company, NYSE JNJ'),
    ('cik', '1284393', 'otc', '-', '-', 'RHHBY', '', '', 'Roche Holding ADR, OTCQX (roche.com)'),
    ('cik', '1008007', 'otc', '-', '-', 'BAYRY', '', '', 'Bayer AG Level I ADR, OTCQX since 2007-09-27 (bayer.com)'),
    ('name', 'Takeda', 'otc', '-', '-', 'TKPYY', '', '2018-12-28', 'Takeda before its NYSE listing: OTC ADR'),
    ('name', 'Takeda', 'us', 'ticker', 'TAK', 'TAK', '2018-12-28', '', 'Takeda ADS, NYSE from 2018-12-28'),
    ('cik', '816284', 'us', 'cik', '816284', 'CELG', '', '2019-11-20', 'Celgene, Nasdaq CELG, until Bristol Myers Squibb bought it'),
    ('cik', '816284', 'us', 'ticker', 'BMY', 'BMY', '2019-11-20', '', 'Celgene owned by Bristol Myers Squibb from 2019-11-20'),
    ('name', 'Vertex Pharmaceuticals Incorporated', 'us', 'ticker', 'VRTX', 'VRTX', '', '', 'Vertex Pharmaceuticals, Nasdaq'),
    ('name', 'Biogen', 'us', 'ticker', 'BIIB', 'BIIB', '', '', 'Biogen, Nasdaq'),
    ('cik', '899866', 'us', 'cik', '899866', 'ALXN', '', '2021-07-21', 'Alexion, Nasdaq ALXN, until AstraZeneca bought it'),
    ('cik', '899866', 'us', 'ticker', 'AZN', 'AZN', '2021-07-21', '', 'Alexion owned by AstraZeneca from 2021-07-21'),
    ('name', 'Sanofi Pasteur, a Sanofi Company', 'us', 'ticker', 'SNY', 'SNY', '', '', 'a Sanofi company; Sanofi ADS (NYSE, Nasdaq from 2019)'),
    ('name', 'H. Lundbeck A/S', 'otc', '-', '-', 'HLUYY', '', '', 'H. Lundbeck ADR, OTC'),
    ('name', 'UCB Biopharma SRL', 'otc', '-', '-', 'UCBJY', '', '', 'UCB ADR, OTC'),
    ('name', 'Otsuka Pharmaceutical Development & Commercialization, Inc.', 'otc', '-', '-', 'OTSKY', '', '', 'Otsuka Holdings ADR, OTC'),
    ('cik', '318771', 'otc', '-', '-', 'RHHBY', '', '', 'Genentech owned by Roche since 2009; RHHBY'),
    ('name', 'Astellas Pharma Global Development, Inc.', 'otc', '-', '-', 'ALPMY', '', '', 'Astellas ADR, OTC'),
    ('name', 'ViiV Healthcare', 'us', 'ticker', 'GSK', 'GSK', '', '', 'ViiV majority-owned by GSK, NYSE GSK'),
    ('name', 'Eisai Inc.', 'otc', '-', '-', 'ESALY', '', '', 'Eisai ADR, OTC'),
    ('cik', '1962626', 'us', 'ticker', 'MRNA', 'MRNA', '2018-12-07', '', 'ModernaTX owned by Moderna, Nasdaq from 2018-12-07'),
    ('name', 'Daiichi Sankyo', 'otc', '-', '-', 'DSNKY', '', '', 'Daiichi Sankyo ADR, OTC'),
    ('cik', '936402', 'us', 'cik', '936402', 'SHPG', '', '2019-01-08', 'Shire ADS, Nasdaq SHPG, until Takeda bought it'),
    ('cik', '936402', 'us', 'ticker', 'TAK', 'TAK', '2019-01-08', '', 'Shire owned by Takeda from 2019-01-08'),
    ('name', 'EMD Serono Research & Development Institute, Inc.', 'otc', '-', '-', 'MKKGY', '', '', 'a Merck KGaA company; ADR, OTC'),
    ('name', 'Allergan', 'us', 'name', 'Allergan plc', 'AGN', '', '2020-05-08', 'Allergan plc, NYSE AGN, until AbbVie bought it'),
    ('name', 'Allergan', 'us', 'ticker', 'ABBV', 'ABBV', '2020-05-08', '', 'Allergan owned by AbbVie from 2020-05-08'),
    ('cik', '1281721', 'otc', '-', '-', 'SGIOY', '', '', 'Shionogi ADR, OTC'),
    ('cik', '1790714', 'us', 'ticker', 'AZN', 'AZN', '', '', 'MedImmune owned by AstraZeneca since 2007'),
    ('cik', '1034230', 'otc', '-', '-', 'OTSKY', '', '', 'Otsuka Holdings ADR, OTC'),
    ('name', 'Janssen Vaccines & Prevention B.V.', 'us', 'ticker', 'JNJ', 'JNJ', '', '', 'a Johnson & Johnson company, NYSE JNJ'),
    ('cik', '1002637', 'otc', '-', '-', 'TKPYY', '', '2018-12-28', "Millennium owned by Takeda; before Takeda's NYSE listing"),
    ('cik', '1002637', 'us', 'ticker', 'TAK', 'TAK', '2018-12-28', '', 'Millennium owned by Takeda; NYSE from 2018-12-28'),
    ('name', 'Actelion', 'us', 'ticker', 'JNJ', 'JNJ', '2017-06-16', '', 'Actelion owned by Johnson & Johnson from 2017-06-16'),
    ('name', 'Janssen Pharmaceutical K.K.', 'us', 'ticker', 'JNJ', 'JNJ', '', '', 'a Johnson & Johnson company, NYSE JNJ'),
    ('name', 'Ipsen', 'otc', '-', '-', 'IPSEY', '', '', 'Ipsen ADR, OTC'),
    ('name', 'Merck Healthcare KGaA, Darmstadt, Germany, an affiliate of Merck KGaA, Darmstadt, Germany', 'otc', '-', '-', 'MKKGY', '', '', 'a Merck KGaA company; ADR, OTC'),
    ('name', 'Teva Branded Pharmaceutical Products R&D, Inc.', 'us', 'ticker', 'TEVA', 'TEVA', '', '', 'Teva, NYSE'),
    ('name', 'CSL Behring', 'otc', '-', '-', 'CSLLY', '', '', 'CSL ADR, OTC'),
    ('cik', '1356576', 'us', 'cik', '1356576', 'SUPN', '', '2026-11-02', 'Supernus, Nasdaq SUPN, until its merger with Indivior'),
    ('name', 'Merck KGaA, Darmstadt, Germany', 'otc', '-', '-', 'MKKGY', '', '', 'Merck KGaA ADR, OTC'),
    ('name', 'Eisai Co., Ltd.', 'otc', '-', '-', 'ESALY', '', '', 'Eisai ADR, OTC'),
    ('name', 'Hutchison Medipharma Limited', 'us', 'ticker', 'HCM', 'HCM', '', '', 'HUTCHMED ADS, Nasdaq'),
    ('name', 'Hutchmed', 'us', 'ticker', 'HCM', 'HCM', '', '', 'HUTCHMED ADS, Nasdaq'),
    ('name', 'UCB Biopharma S.P.R.L.', 'otc', '-', '-', 'UCBJY', '', '', 'UCB ADR, OTC'),
    ('cik', '1060736', 'us', 'cik', '1060736', 'SGEN', '', '2023-12-14', 'Seagen, Nasdaq SGEN, until Pfizer bought it'),
    ('cik', '1583107', 'us', 'cik', '1583107', 'TBPH', '', '', 'Theravance Biopharma, Nasdaq TBPH'),
    ('name', 'Vanda Pharmaceuticals', 'us', 'ticker', 'VNDA', 'VNDA', '', '', 'Vanda, Nasdaq'),
    ('cik', '1396814', 'us', 'cik', '1396814', 'PCRX', '', '2026-11-17', 'Pacira, Nasdaq PCRX, until Viatris bought it'),
    ('name', 'Astellas Pharma Inc', 'otc', '-', '-', 'ALPMY', '', '', 'Astellas ADR, OTC'),
    ('name', 'Cerevel Therapeutics, LLC', 'us', 'name', 'Cerevel Therapeutics Holdings, Inc.', 'CERE', '', '2024-08-01', 'Cerevel, Nasdaq CERE, until AbbVie bought it'),
    ('name', 'Cerevel Therapeutics, LLC', 'us', 'ticker', 'ABBV', 'ABBV', '2024-08-01', '', 'Cerevel owned by AbbVie from 2024-08-01'),
    ('name', 'Daiichi Sankyo Co., Ltd.', 'otc', '-', '-', 'DSNKY', '', '', 'Daiichi Sankyo ADR, OTC'),
    ('name', 'Zealand Pharma', 'us', 'name', 'Zealand Pharma A/S', 'ZEAL', '', '', 'Zealand Pharma ADS, Nasdaq (medium: ADS status after 2022 unchecked)'),
    ('cik', '1367920', 'us', 'cik', '1367920', 'CNCE', '', '2023-03-06', 'Concert, Nasdaq CNCE, until Sun Pharma bought it'),
    ('cik', '1576263', 'us', 'cik', '1576263', 'MRTX', '', '2024-01-23', 'Mirati, Nasdaq MRTX, until Bristol Myers Squibb bought it'),
    ('name', 'Bausch Health Americas, Inc.', 'us', 'ticker', 'BHC', 'BHC', '', '', 'Bausch Health, NYSE'),
    ('name', 'Endo USA Inc., a Keenova Therapeutics Company', 'us', 'name', 'Endo International plc', 'ENDP', '', '2022-08-16', 'Endo International, Nasdaq ENDP, until its 2022 bankruptcy (date approximate)'),
    ('name', 'Taiho Oncology, Inc.', 'otc', '-', '-', 'OTSKY', '', '', 'Taiho owned by Otsuka Holdings; ADR, OTC'),
    ('name', 'Bavarian Nordic', 'otc', '-', '-', 'BVNRY', '', '', 'Bavarian Nordic ADR, OTC'),
    ('cik', '1496398', 'us', 'ticker', 'TNXP', 'TNXP', '', '', 'Tonix Pharmaceuticals Holding, Nasdaq'),
    ('cik', '924074', 'us', 'ticker', 'NVS', 'NVS', '', '2023-10-04', 'Sandoz, a Novartis division until its spin-off'),
    ('cik', '924074', 'otc', '-', '-', 'SDZNY', '2023-10-04', '', 'Sandoz Group ADR, OTC, from the spin-off'),
    ('cik', '1492422', 'us', 'cik', '1492422', 'APLS', '', '', 'Apellis, Nasdaq APLS'),
    ('name', 'Bausch & Lomb Incorporated', 'us', 'ticker', 'BHC', 'BHC', '', '2022-05-06', 'Bausch + Lomb inside Bausch Health before its IPO'),
    ('name', 'Bausch & Lomb Incorporated', 'us', 'ticker', 'BLCO', 'BLCO', '2022-05-06', '', 'Bausch + Lomb, NYSE from 2022-05-06'),
    ('name', 'Genzyme, a Sanofi Company', 'us', 'ticker', 'SNY', 'SNY', '', '', 'Genzyme owned by Sanofi'),
    ('name', 'Intra-Cellular Therapies, Inc.', 'us', 'name', 'Intra-Cellular Therapies, Inc.', 'ITCI', '', '2025-04-02', 'Intra-Cellular, Nasdaq ITCI, until Johnson & Johnson bought it'),
    ('name', 'Intra-Cellular Therapies, Inc.', 'us', 'ticker', 'JNJ', 'JNJ', '2025-04-02', '', 'Intra-Cellular owned by Johnson & Johnson from 2025-04-02'),
    ('name', 'Otsuka Beijing Research Institute', 'otc', '-', '-', 'OTSKY', '', '', 'Otsuka Holdings ADR, OTC'),
    ('cik', '1337553', 'us', 'cik', '1337553', 'AERI', '', '2022-11-21', 'Aerie, Nasdaq AERI, until Alcon bought it'),
    ('cik', '1496671', 'us', 'cik', '1496671', 'CALA', '', '', 'Calithera, Nasdaq CALA'),
    ('name', 'Alvotech Swiss AG', 'us', 'ticker', 'ALVO', 'ALVO', '2022-06-16', '', 'Alvotech, Nasdaq from 2022-06-16'),
    ('name', 'Kite, A Gilead Company', 'us', 'name', 'Kite Pharma, Inc.', 'KITE', '', '2017-10-03', 'Kite, Nasdaq KITE, until Gilead bought it'),
    ('name', 'Kite, A Gilead Company', 'us', 'ticker', 'GILD', 'GILD', '2017-10-03', '', 'Kite owned by Gilead from 2017-10-03'),
    ('name', 'Seqirus', 'otc', '-', '-', 'CSLLY', '', '', 'Seqirus owned by CSL; ADR, OTC'),
    ('name', 'Zai Lab (Shanghai) Co., Ltd.', 'us', 'ticker', 'ZLAB', 'ZLAB', '', '', 'Zai Lab ADS, Nasdaq'),
    ('cik', '1426332', 'us', 'cik', '1426332', 'NGM', '', '', 'NGM Bio, Nasdaq NGM'),
    ('cik', '1564824', 'us', 'cik', '1564824', 'ALLK', '', '', 'Allakos, Nasdaq ALLK'),
    ('name', 'Galera Therapeutics, Inc.', 'us', 'name', 'Galera Therapeutics, Inc.', 'GRTX', '2019-11-07', '', 'Galera, Nasdaq GRTX from its 2019-11-07 IPO'),
    ('name', 'Genmab', 'us', 'ticker', 'GMAB', 'GMAB', '2019-07-18', '', 'Genmab ADS, Nasdaq from 2019-07-18'),
    ('name', 'Janssen-Cilag International NV', 'us', 'ticker', 'JNJ', 'JNJ', '', '', 'a Johnson & Johnson company, NYSE JNJ'),
    ('name', 'NewAmsterdam Pharma', 'us', 'ticker', 'NAMS', 'NAMS', '2022-11-22', '', 'NewAmsterdam Pharma, Nasdaq from 2022-11-22'),
    ('name', 'Rhythm Pharmaceuticals, Inc.', 'us', 'ticker', 'RYTM', 'RYTM', '', '', 'Rhythm, Nasdaq'),
    ('name', 'Valneva Austria GmbH', 'us', 'ticker', 'VALN', 'VALN', '2021-05-06', '', 'Valneva ADS, Nasdaq from 2021-05-06'),
    ('cik', '831547', 'us', 'cik', '831547', 'SPPI', '', '2023-08-01', 'Spectrum, Nasdaq SPPI, until Assertio bought it'),
    ('cik', '919722', 'otc', '-', '-', 'OTSKY', '', '', 'Astex owned by Otsuka; ADR, OTC'),
    ('name', 'Astellas Pharma China, Inc.', 'otc', '-', '-', 'ALPMY', '', '', 'Astellas ADR, OTC'),
    ('name', 'Celldex Therapeutics', 'us', 'ticker', 'CLDX', 'CLDX', '', '', 'Celldex, Nasdaq'),
    ('name', 'Janssen Pharmaceutica N.V., Belgium', 'us', 'ticker', 'JNJ', 'JNJ', '', '', 'a Johnson & Johnson company, NYSE JNJ'),
    ('name', 'Sorrento Therapeutics, Inc.', 'us', 'name', 'Sorrento Therapeutics, Inc.', 'SRNE', '', '2023-03-01', 'Sorrento, Nasdaq SRNE, until its 2023 bankruptcy (date approximate)'),
    ('name', 'Viatris Innovation GmbH', 'us', 'name', 'Mylan N.V.', 'MYL', '', '2020-11-16', 'Mylan, Nasdaq MYL, until it became Viatris'),
    ('name', 'Viatris Innovation GmbH', 'us', 'ticker', 'VTRS', 'VTRS', '2020-11-16', '', 'Viatris, Nasdaq from 2020-11-16'),
    ('cik', '1597264', 'us', 'cik', '1597264', 'BPMC', '', '2025-07-18', 'Blueprint Medicines, Nasdaq BPMC, until Sanofi bought it'),
    ('cik', '2117529', 'us', 'ticker', 'RDY', 'RDY', '', '', "Dr. Reddy's ADS, NYSE"),
    ('name', 'ADC Therapeutics S.A.', 'us', 'ticker', 'ADCT', 'ADCT', '2020-05-15', '', 'ADC Therapeutics, NYSE from 2020-05-15'),
    ('name', 'Alkermes, Inc.', 'us', 'ticker', 'ALKS', 'ALKS', '', '', 'Alkermes plc, Nasdaq'),
    ('name', 'Arcturus Therapeutics, Inc.', 'us', 'ticker', 'ARCT', 'ARCT', '', '', 'Arcturus, Nasdaq'),
    ('name', 'Baxalta now part of Shire', 'us', 'cik', '936402', 'SHPG', '', '2019-01-08', 'Baxalta owned by Shire, Nasdaq SHPG'),
    ('name', 'Baxalta now part of Shire', 'us', 'ticker', 'TAK', 'TAK', '2019-01-08', '', 'Baxalta owned by Takeda from 2019-01-08'),
    ('name', 'Bioverativ, a Sanofi company', 'us', 'name', 'Bioverativ Inc.', 'BIVV', '', '2018-03-08', 'Bioverativ, Nasdaq BIVV, until Sanofi bought it'),
    ('name', 'Bioverativ, a Sanofi company', 'us', 'ticker', 'SNY', 'SNY', '2018-03-08', '', 'Bioverativ owned by Sanofi from 2018-03-08'),
    ('name', 'Ocuphire Pharma, Inc.', 'us', 'name', 'Ocuphire Pharma, Inc.', 'OCUP', '', '', 'Ocuphire, Nasdaq OCUP (renamed Opus Genetics, IRD, in 2024)'),
    ('cik', '1491576', 'us', 'cik', '1491576', 'TSRO', '', '2019-01-22', 'Tesaro, Nasdaq TSRO, until GSK bought it'),
    ('cik', '1491576', 'us', 'ticker', 'GSK', 'GSK', '2019-01-22', '', 'Tesaro owned by GSK from 2019-01-22'),
    ('cik', '1560241', 'us', 'cik', '1560241', 'GTHX', '', '2024-09-18', 'G1 Therapeutics, Nasdaq GTHX, until Pharmacosmos bought it'),
    ('cik', '1615386', 'us', 'ticker', 'GRFS', 'GRFS', '2021-02-01', '', 'Alkahest owned by Grifols (date approximate); Grifols ADS, Nasdaq'),
    ('cik', '1625297', 'otc', '-', '-', 'INVVY', '', '2023-06-26', 'Indivior ADR, OTC, before its Nasdaq listing'),
    ('cik', '1625297', 'us', 'cik', '1625297', 'INDV', '2023-06-26', '2026-11-02', 'Indivior, Nasdaq INDV, until its merger with Supernus'),
    ('cik', '1694665', 'us', 'cik', '1694665', 'EVLO', '', '', 'Evelo, Nasdaq EVLO'),
    ('cik', '1705337', 'otc', '-', '-', 'FSNUY', '', '', 'Fresenius SE ADR, OTC'),
    ('cik', '1900304', 'us', 'ticker', 'GSK', 'GSK', '', '2022-07-18', "GSK Consumer Healthcare inside GSK before Haleon's listing"),
    ('cik', '1900304', 'us', 'cik', '1900304', 'HLN', '2022-07-18', '', 'Haleon ADS, NYSE from 2022-07-18'),
    ('name', 'Acceleron Pharma, Inc., a wholly-owned subsidiary of Merck & Co., Inc., Rahway, NJ USA', 'us', 'name', 'Acceleron Pharma Inc', 'XLRN', '', '2021-11-22', 'Acceleron, Nasdaq XLRN, until Merck & Co bought it'),
    ('name', 'Acceleron Pharma, Inc., a wholly-owned subsidiary of Merck & Co., Inc., Rahway, NJ USA', 'us', 'ticker', 'MRK', 'MRK', '2021-11-22', '', 'Acceleron owned by Merck & Co from 2021-11-22'),
    ('name', 'GE Healthcare', 'us', 'ticker', 'GE', 'GE', '', '2023-01-04', 'GE Healthcare inside GE before its spin-off'),
    ('name', 'GE Healthcare', 'us', 'ticker', 'GEHC', 'GEHC', '2023-01-04', '', 'GE HealthCare, Nasdaq from 2023-01-04'),
    ('name', 'Genfit', 'us', 'name', 'GENFIT S.A. ; Genfit', 'GNFT', '2019-03-27', '', 'Genfit ADS, Nasdaq from 2019-03-27 (SEC writes GENFIT S.A.)'),
    ('name', 'Janssen Sciences Ireland UC', 'us', 'ticker', 'JNJ', 'JNJ', '', '', 'a Johnson & Johnson company, NYSE JNJ'),
    ('name', 'Johnson & Johnson Consumer Inc. (J&JCI)', 'us', 'ticker', 'JNJ', 'JNJ', '', '2023-05-04', "Johnson & Johnson Consumer inside J&J before Kenvue's IPO"),
    ('name', 'Johnson & Johnson Consumer Inc. (J&JCI)', 'us', 'name', 'Kenvue Inc.', 'KVUE', '2023-05-04', '2026-11-02', 'Kenvue, NYSE from 2023-05-04'),
    ('name', 'Karuna Therapeutics, Inc., a Bristol Myers Squibb company', 'us', 'name', 'Karuna Therapeutics, Inc.', 'KRTX', '', '2024-03-18', 'Karuna, Nasdaq KRTX, until Bristol Myers Squibb bought it'),
    ('name', 'Karuna Therapeutics, Inc., a Bristol Myers Squibb company', 'us', 'ticker', 'BMY', 'BMY', '2024-03-18', '', 'Karuna owned by Bristol Myers Squibb from 2024-03-18'),
    ('name', 'Procter and Gamble', 'us', 'ticker', 'PG', 'PG', '', '', 'Procter & Gamble, NYSE'),
    ('name', 'Santen Inc.', 'otc', '-', '-', 'SNPHY', '', '', 'Santen ADR, OTC'),
    ('name', 'Synlogic', 'us', 'ticker', 'SYBX', 'SYBX', '', '', 'Synlogic, Nasdaq'),
    ('name', 'Teva Branded Pharmaceutical Products R&D LLC', 'us', 'ticker', 'TEVA', 'TEVA', '', '', 'Teva, NYSE'),
    ('name', 'Vaxart', 'us', 'ticker', 'VXRT', 'VXRT', '', '', 'Vaxart, Nasdaq'),
    ('name', 'Wave Life Sciences USA, Inc.', 'us', 'ticker', 'WVE', 'WVE', '', '', 'Wave Life Sciences, Nasdaq'),
)

# Census sponsors in a US-listed or OTC class that get no row, with the reason (D-155 rule 2).
LEFT = (
    ('name', 'Sinovac Research and Development Co., Ltd.', 'Sinovac: Nasdaq SVA trading halted since 2019, no prices'),
    ('name', 'Sinovac Life Sciences Co., Ltd.', 'Sinovac: Nasdaq SVA trading halted since 2019, no prices'),
)


def _day(s: str) -> Optional[date]:
    return date.fromisoformat(s) if s else None


def parse(rows=ROWS) -> dict:
    """-> {(key type, key): (Row, ...) sorted by start}. Raises ValueError on a malformed row or
    on two rows of one key whose dates overlap: a sponsor has one parent on any day."""
    out = {}
    for t in rows:
        if len(t) != 9:
            raise ValueError(f"row of {len(t)} fields: {t!r}")
        kt, key, route, resolve, value, ticker, start, end, basis = t
        if kt not in KEY_TYPES or not key:
            raise ValueError(f"bad key {kt!r} {key!r}")
        if route == ROUTE_OTC:
            if resolve != RESOLVE_NONE:
                raise ValueError(f"an OTC row resolves nothing: {t!r}")
        elif route == ROUTE_US:
            if resolve not in (RESOLVE_TICKER, RESOLVE_NAME, RESOLVE_CIK) or not value:
                raise ValueError(f"a US row must resolve by ticker, name or cik: {t!r}")
            if resolve == RESOLVE_CIK and not value.isdigit():
                raise ValueError(f"cik {value!r} is not digits: {t!r}")
        else:
            raise ValueError(f"route {route!r}: {t!r}")
        if not ticker or ticker != ticker.strip().upper():
            raise ValueError(f"ticker {ticker!r}: {t!r}")
        s, e = _day(start), _day(end)
        if s and e and not s < e:
            raise ValueError(f"start {s} not before end {e}: {t!r}")
        out.setdefault((kt, key), []).append(Row(route, resolve, value, ticker, s, e, basis))
    for key, rs in out.items():
        rs.sort(key=lambda r: r.start or date.min)
        for a, b in zip(rs, rs[1:]):
            if a.end is None or b.start is None or b.start < a.end:
                raise ValueError(f"{key}: rows overlap ({a.start} to {a.end}, {b.start} to {b.end})")
        out[key] = tuple(rs)
    return out


def row_on(rows: tuple, day: Optional[date]) -> Optional[Row]:
    """The row valid on `day` (start <= day < end), or None."""
    if day is None:
        return None
    for r in rows:
        if (r.start is None or r.start <= day) and (r.end is None or day < r.end):
            return r
    return None


def ticker_index(tickers: dict) -> dict:
    """{cik: ((ticker, exchange), ...)} -> {ticker: cik} for tickers held by exactly one CIK."""
    seen = {}
    for cik, pairs in tickers.items():
        for t, _ in pairs:
            seen.setdefault(t, set()).add(cik)
    return {t: next(iter(c)) for t, c in seen.items() if len(c) == 1}


def resolve(row: Row, by_ticker: dict, candidates_of) -> tuple:
    """A US row -> (candidate CIKs, sorted; empty when unresolved, how). `candidates_of(name)`
    returns the CIKs a name's tier-A key names (possibly several)."""
    if row.route != ROUTE_US:
        return (), "OTC: no CIK"
    if row.resolve == RESOLVE_CIK:
        return (int(row.value),), "its own CIK"
    if row.resolve == RESOLVE_TICKER:
        c = by_ticker.get(row.value)
        return ((int(c),), f"ticker {row.value}") if c is not None else \
            ((), f"ticker {row.value} not in the pinned ticker file")
    for name in (n.strip() for n in row.value.split(" ; ")):
        ciks = sorted(int(c) for c in (candidates_of(name) or ()))
        if ciks:
            return tuple(ciks), (f"name {name!r}" + (f": {len(ciks)} candidates, the one reporting "
                                                       f"at each trial's date" if len(ciks) > 1 else ""))
    return (), f"name {row.value!r}: no SEC filer by that name"
