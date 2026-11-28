from src.sectors import SECTOR_CONFIG, get_all_tickers, get_ticker_sector_map

# ════════════════════════════════════════════════════════════════
# KONFIGURASI PIPELINE & PARAMETER VALUASI
# ════════════════════════════════════════════════════════════════

DAFTAR_SAHAM = get_all_tickers()

TABLE_VALUATION = "idx_stock_valuation"
TABLE_DETAILS   = "idx_stock_details"

# Fallback mapping dari IDX Sector ke internal sector jika yfinance kosong/'Unknown'
IDX_TO_INTERNAL_SECTOR = {
    "IDXINDUST":  "Industrials",
    "IDXNONCYC":  "Consumer Defensive",
    "IDXFINANCE": "Financial Services",
    "IDXCYCLIC":  "Consumer Cyclical",
    "IDXTECHNO":  "Technology",
    "IDXBASIC":   "Basic Materials",
    "IDXENERGY":  "Energy",
    "IDXHEALTH":  "Healthcare",
    "IDXINFRA":   "Industrials",
    "IDXPROPERT": "Real Estate",
    "IDXTRANS":   "Industrials",
}

# --- DCF Parameters ---
RISK_FREE_RATE   = 0.065
EQUITY_RISK_PREM = 0.055
TERMINAL_GROWTH  = 0.045
DCF_YEARS        = 5
WACC_MIN         = 0.08
WACC_MAX         = 0.20

# --- Fair Value Weights ---
WEIGHT_DCF       = 0.50
WEIGHT_GRAHAM    = 0.30
WEIGHT_EV_EBITDA = 0.20

# --- Signal Thresholds ---
MOS_MURAH        = 0.20
MOS_MAHAL        = -0.10

# ════════════════════════════════════════════════════════════════
# MAPPING yfinance → INTERNAL
# ════════════════════════════════════════════════════════════════

SECTOR_MAP = {
    "Technology":             "Technology",
    "Healthcare":             "Healthcare",
    "Financial Services":     "Financial Services",
    "Consumer Defensive":     "Consumer Defensive",
    "Consumer Cyclical":      "Consumer Cyclical",
    "Communication Services": "Industrials",
    "Utilities":              "Utilities",
    "Industrials":            "Industrials",
    "Basic Materials":        "Basic Materials",
    "Energy":                 "Energy",
    "Real Estate":            "Real Estate",
}

INDUSTRY_MAP = {
    # Technology
    "Software—Application":                     "Software",
    "Software—Infrastructure":                  "Software",
    "Information Technology Services":          "Software",
    "Internet Content & Information":           "Software",
    "Computer Hardware":                        "Computer Hardware",
    "Electronic Components":                    "Computer Hardware",
    "Electronics & Computer Distribution":      "Computer Hardware",
    "Semiconductors":                           "Computer Hardware",
    "Communication Equipment":                  "Computer Hardware",
    "Consumer Electronics":                     "Computer Hardware",
    "Scientific & Technical Instruments":       "Computer Hardware",

    # Healthcare
    "Drug Manufacturers—General":               "Healthcare",
    "Drug Manufacturers—Specialty & Generic":   "Healthcare",
    "Pharmaceutical Retailers":                 "Healthcare",
    "Biotechnology":                            "Healthcare",
    "Medical Devices":                          "Healthcare",
    "Medical Distribution":                     "Healthcare",
    "Medical Instruments & Supplies":           "Healthcare",
    "Health Information Services":              "Healthcare",
    "Healthcare Plans":                         "Healthcare",
    "Medical Care Facilities":                  "Healthcare",
    "Diagnostics & Research":                   "Healthcare",

    # Financial Services
    "Banks—Regional":                           "Banks",
    "Banks—Diversified":                        "Banks",
    "Insurance—Life":                           "Insurance",
    "Insurance—Property & Casualty":            "Insurance",
    "Insurance—Diversified":                    "Insurance",
    "Insurance—Reinsurance":                    "Insurance",
    "Insurance—Specialty":                      "Insurance",
    "Credit Services":                          "Credit Services",
    "Financial Conglomerates":                  "Conglomerates",
    "Capital Markets":                          "Asset Management",
    "Asset Management":                         "Asset Management",
    "Investment—Banking & Investment Services": "Asset Management",
    "Financial Data & Stock Exchanges":         "Asset Management",
    "Mortgage Finance":                         "Credit Services",

    # Consumer Defensive
    "Tobacco":                                  "Tobacco",
    "Household & Personal Products":            "Household & Personal Products",
    "Packaged Foods":                           "Packaged Foods",
    "Confectioners":                            "Packaged Foods",
    "Beverages—Non-Alcoholic":                  "Packaged Foods",
    "Beverages—Alcoholic":                      "Packaged Foods",
    "Beverages—Brewers":                        "Packaged Foods",
    "Farm Products":                            "Packaged Foods",
    "Food Distribution":                        "Packaged Foods",
    "Grocery Stores":                           "Household & Personal Products",
    "Discount Stores":                          "Household & Personal Products",

    # Consumer Cyclical
    "Broadcasting":                             "Entertainment",
    "Entertainment":                            "Entertainment",
    "Publishing":                               "Entertainment",
    "Advertising Agencies":                     "Entertainment",
    "Leisure":                                  "Leisure Products",
    "Travel Services":                          "Restaurants / Travel Services",
    "Gambling":                                 "Leisure Products",
    "Specialty Retail":                         "Specialty Retail",
    "Department Stores":                        "Specialty Retail",
    "Home Improvement Retail":                  "Specialty Retail",
    "Luxury Goods":                             "Apparel Retail",
    "Apparel Retail":                           "Apparel Retail",
    "Apparel Manufacturing":                    "Apparel Retail",
    "Footwear & Accessories":                   "Apparel Retail",
    "Auto Manufacturers":                       "Auto Manufacturers",
    "Auto Parts":                               "Auto Manufacturers",
    "Auto & Truck Dealerships":                 "Auto Manufacturers",
    "Furnishings, Fixtures & Appliances":       "Furnishings / Appliances",
    "Residential Construction":                 "Furnishings / Appliances",
    "Personal Services":                        "Restaurants / Travel Services",
    "Restaurants":                              "Restaurants / Travel Services",
    "Hotels & Motels":                          "Restaurants / Travel Services",

    # Industrials (termasuk Infrastruktur, Konstruksi & Logistik IDX)
    "Telecom Services":                         "Telecom Services",
    "Airport & Air Services":                   "Railroads / Logistics",
    "Toll Roads":                               "Railroads / Logistics",
    "Ports & Services":                         "Railroads / Logistics",
    "Railroads":                                "Airlines / Railroads / Marine",
    "Airlines":                                 "Airlines / Railroads / Marine",
    "Marine Shipping":                          "Airlines / Railroads / Marine",
    "Trucking":                                 "Integrated Freight & Logistics",
    "Integrated Freight & Logistics":           "Integrated Freight & Logistics",
    "Courier & Delivery":                       "Integrated Freight & Logistics",
    "Engineering & Construction":               "Engineering & Construction",
    "Infrastructure Operations":                "Railroads / Logistics",
    "Conglomerates":                            "Conglomerates",
    "Specialty Industrial Machinery":           "Industrial Products",
    "Industrial Distribution":                  "Industrial Products",
    "Electrical Equipment & Parts":             "Industrial Products",
    "Metal Fabrication":                        "Industrial Products",
    "Tools & Accessories":                      "Industrial Products",
    "Staffing & Employment Services":           "Engineering & Construction",
    "Waste Management":                         "Engineering & Construction",
    "Security & Protection Services":           "Engineering & Construction",
    "Rental & Leasing Services":                "Engineering & Construction",
    "Business Equipment & Supplies":            "Industrial Products",
    "Consulting Services":                      "Engineering & Construction",

    # Utilities
    "Utilities—Regulated Electric":             "Utilities",
    "Utilities—Regulated Gas":                  "Utilities",
    "Utilities—Regulated Water":                "Utilities",
    "Utilities—Independent Power Producers":    "Utilities",
    "Utilities—Renewable":                      "Renewable",
    "Utilities—Diversified":                    "Utilities",

    # Energy
    "Oil & Gas Integrated":                     "Oil & Gas",
    "Oil & Gas E&P":                            "Oil & Gas",
    "Oil & Gas Midstream":                      "Oil & Gas",
    "Oil & Gas Refining & Marketing":           "Oil & Gas",
    "Oil & Gas Equipment & Services":           "Oil & Gas",
    "Thermal Coal":                             "Thermal Coal",
    "Coking Coal":                              "Thermal Coal",
    "Solar":                                    "Renewable",

    # Basic Materials
    "Steel":                                    "Basic Materials",
    "Aluminum":                                 "Basic Materials",
    "Copper":                                   "Basic Materials",
    "Gold":                                     "Basic Materials",
    "Silver":                                   "Basic Materials",
    "Specialty Chemicals":                      "Basic Materials",
    "Chemicals":                                "Basic Materials",
    "Paper & Paper Products":                   "Basic Materials",
    "Lumber & Wood Production":                 "Basic Materials",
    "Agricultural Inputs":                      "Basic Materials",
    "Building Materials":                       "Basic Materials",
    "Cement":                                   "Basic Materials",
    "Other Industrial Metals & Mining":         "Basic Materials",

    # Real Estate
    "Real Estate—Development":                  "Real Estate",
    "Real Estate—Diversified":                  "Real Estate",
    "Real Estate Services":                     "Real Estate",
    "REIT—Diversified":                         "Real Estate",
    "REIT—Office":                              "Real Estate",
    "REIT—Retail":                              "Real Estate",
    "REIT—Industrial":                          "Real Estate",
    "REIT—Residential":                         "Real Estate",
}


def normalize_sector(raw: str, idx_sector: str = "") -> str:
    if raw and raw != "Unknown" and raw in SECTOR_MAP:
        return SECTOR_MAP[raw]
    if idx_sector in IDX_TO_INTERNAL_SECTOR:
        return IDX_TO_INTERNAL_SECTOR[idx_sector]
    return raw or "Unknown"


def normalize_industry(raw: str) -> str:
    return INDUSTRY_MAP.get(raw, raw)


# ════════════════════════════════════════════════════════════════
# GRAHAM CONSTANTS & MULTIPLES
# ════════════════════════════════════════════════════════════════

GRAHAM_K_DEFAULT = 22.5

GRAHAM_CONSTANTS = {
    ("Consumer Defensive", "Tobacco"):                        {"K": 35.6608, "target_pe": 17.92, "target_pb": 1.99},
    ("Consumer Defensive", "Household & Personal Products"):  {"K": 97.5664, "target_pe": 16.88, "target_pb": 5.78},
    ("Consumer Defensive", "Packaged Foods"):                 {"K": 33.6000, "target_pe": 12.00, "target_pb": 2.80},

    ("Consumer Cyclical",  "Entertainment"):                  {"K": 28.2880, "target_pe": 10.40, "target_pb": 2.72},
    ("Consumer Cyclical",  "Specialty Retail"):               {"K": 13.3986, "target_pe":  9.78, "target_pb": 1.37},
    ("Consumer Cyclical",  "Apparel Retail"):                 {"K":  8.3239, "target_pe":  3.37, "target_pb": 2.47},
    ("Consumer Cyclical",  "Auto Manufacturers"):             {"K": 28.2880, "target_pe": 10.40, "target_pb": 2.72},
    ("Consumer Cyclical",  "Leisure Products"):               {"K": 28.2880, "target_pe": 10.40, "target_pb": 2.72},
    ("Consumer Cyclical",  "Furnishings / Appliances"):       {"K": 28.2880, "target_pe": 10.40, "target_pb": 2.72},
    ("Consumer Cyclical",  "Restaurants / Travel Services"):  {"K": 28.2880, "target_pe": 10.40, "target_pb": 2.72},

    ("Technology",         "Software"):                       {"K": 66.4598, "target_pe": 17.77, "target_pb": 3.74},
    ("Technology",         "Computer Hardware"):              {"K": 33.8800, "target_pe":  8.80, "target_pb": 3.85},

    ("Healthcare",         "Healthcare"):                     {"K": 15.2448, "target_pe":  7.94, "target_pb": 1.92},

    ("Financial Services", "Banks"):                          {"K": 16.5163, "target_pe":  9.89, "target_pb": 1.67},
    ("Financial Services", "Insurance"):                      {"K": 10.3375, "target_pe":  8.27, "target_pb": 1.25},
    ("Financial Services", "Credit Services"):                {"K": 10.3964, "target_pe": 11.06, "target_pb": 0.94},
    ("Financial Services", "Asset Management"):               {"K": 127.344, "target_pe": 37.90, "target_pb": 3.36},
    ("Financial Services", "Conglomerates"):                  {"K": 79.9968, "target_pe": 19.23, "target_pb": 4.16},

    ("Industrials",        "Conglomerates"):                  {"K": 15.8841, "target_pe":  9.99, "target_pb": 1.59},
    ("Industrials",        "Industrial Products"):            {"K":  8.9090, "target_pe":  7.55, "target_pb": 1.18},
    ("Industrials",        "Engineering & Construction"):     {"K":  7.6120, "target_pe":  6.92, "target_pb": 1.10},
    ("Industrials",        "Railroads / Logistics"):          {"K": 11.9880, "target_pe": 10.80, "target_pb": 1.11},
    ("Industrials",        "Telecom Services"):               {"K": 32.8659, "target_pe": 15.43, "target_pb": 2.13},
    ("Industrials",        "Entertainment"):                  {"K": 28.2880, "target_pe": 10.40, "target_pb": 2.72},
    ("Industrials",        "Airlines / Railroads / Marine"):  {"K":  0.5856, "target_pe":  1.83, "target_pb": 0.32},
    ("Industrials",        "Integrated Freight & Logistics"): {"K": 31.4424, "target_pe": 15.88, "target_pb": 1.98},

    ("Utilities",          "Utilities"):                      {"K": 36.6085, "target_pe": 17.35, "target_pb": 2.11},
    ("Utilities",          "Renewable"):                      {"K": 71.1657, "target_pe": 22.17, "target_pb": 3.21},

    ("Energy",             "Oil & Gas"):                      {"K": 71.1657, "target_pe": 22.17, "target_pb": 3.21},
    ("Energy",             "Thermal Coal"):                   {"K": 71.1657, "target_pe": 22.17, "target_pb": 3.21},
    ("Energy",             "Renewable"):                      {"K": 71.1657, "target_pe": 22.17, "target_pb": 3.21},

    ("Basic Materials",    "Basic Materials"):                {"K": 48.0150, "target_pe": 16.50, "target_pb": 2.91},

    ("Real Estate",        "Real Estate"):                    {"K": 21.5775, "target_pe": 15.75, "target_pb": 1.37},
}

EV_EBITDA_TARGETS = {
    "Technology":         18.0,
    "Healthcare":         14.0,
    "Consumer Defensive": 12.0,
    "Consumer Cyclical":  10.0,
    "Financial Services":  9.0,
    "Energy":              6.0,
    "Basic Materials":     7.0,
    "Industrials":         8.0,
    "Utilities":           8.0,
    "Real Estate":         9.0,
}
EV_EBITDA_DEFAULT = 9.0

EV_SALES_TARGETS = {
    "Technology":         6.0,
    "Healthcare":         4.0,
    "Consumer Defensive": 2.0,
    "Consumer Cyclical":  1.5,
    "Financial Services": 3.0,
    "Energy":             1.0,
    "Basic Materials":    1.0,
    "Industrials":        1.2,
    "Utilities":          2.0,
    "Real Estate":        3.0,
}
EV_SALES_DEFAULT = 2.0

EV_EBITDA_SCORE_SKALA = {
    "Technology":      [(40, None, 1), (30, 40, 2), (20, 30, 3), (12, 20, 4), (None, 12, 5)],
    "Energy":          [(10, None, 1), (8, 10, 2),  (5, 8, 3),   (3, 5, 4),   (None, 3, 5)],
    "Basic Materials": [(10, None, 1), (8, 10, 2),  (5, 8, 3),   (3, 5, 4),   (None, 3, 5)],
}
EV_EBITDA_SCORE_SKALA_DEFAULT = [(20, None, 1), (15, 20, 2), (10, 15, 3), (7, 10, 4), (None, 7, 5)]

CONSUMER_SECTORS = {"Consumer Defensive", "Consumer Cyclical"}


# ════════════════════════════════════════════════════════════════
# SCORING CONFIG
# ════════════════════════════════════════════════════════════════

def get_stock_type(sector: str, industry: str) -> str:
    if sector == "Financial Services":
        return "bank"
    if sector == "Industrials" and industry == "Engineering & Construction":
        return "karya"
    return "umum"


SCORING_CONFIG = [
    # PROFITABILITAS
    {
        "rasio": "GPM %", "label": "GPM (%)", "tipe": "umum",
        "bobot_umum": 0.03, "bobot_bank": 0.00,
        "skala": [(None, 10, 1), (10, 20, 2), (20, 30, 3), (30, 50, 4), (50, None, 5)],
    },
    {
        "rasio": "GPM %", "label": "GPM Karya (%)", "tipe": "karya",
        "bobot_umum": 0.05, "bobot_bank": 0.00,
        "skala": [(None, 5, 1), (5, 10, 2), (10, 15, 3), (15, 20, 4), (20, None, 5)],
    },
    {
        "rasio": "OPM %", "label": "OPM (%)", "tipe": "umum",
        "bobot_umum": 0.08, "bobot_bank": 0.00,
        "skala": [(None, 5, 1), (5, 10, 2), (10, 15, 3), (15, 25, 4), (25, None, 5)],
    },
    {
        "rasio": "OPM %", "label": "OPM Karya (%)", "tipe": "karya",
        "bobot_umum": 0.07, "bobot_bank": 0.00,
        "skala": [(None, 3, 1), (3, 6, 2), (6, 10, 3), (10, 15, 4), (15, None, 5)],
    },
    {
        "rasio": "NPM %", "label": "NPM (%)", "tipe": ["umum", "karya"],
        "bobot_umum": 0.08, "bobot_bank": 0.00,
        "skala": [(None, 0, 1), (0, 5, 2), (5, 10, 3), (10, 15, 4), (15, None, 5)],
    },
    {
        "rasio": "NPM %", "label": "NPM Bank (%)", "tipe": "bank",
        "bobot_umum": 0.00, "bobot_bank": 0.08,
        "skala": [(None, 10, 1), (10, 15, 2), (15, 20, 3), (20, 30, 4), (30, None, 5)],
    },
    {
        "rasio": "ROE %", "label": "ROE (%)", "tipe": ["umum", "karya"],
        "bobot_umum": 0.12, "bobot_bank": 0.00,
        "skala": [(None, 5, 1), (5, 8, 2), (8, 12, 3), (12, 20, 4), (20, None, 5)],
    },
    {
        "rasio": "ROE %", "label": "ROE Bank (%)", "tipe": "bank",
        "bobot_umum": 0.00, "bobot_bank": 0.12,
        "skala": [(None, 5, 1), (5, 8, 2), (8, 12, 3), (12, 20, 4), (20, None, 5)],
    },
    {
        "rasio": "ROA %", "label": "ROA (%)", "tipe": ["umum", "karya"],
        "bobot_umum": 0.04, "bobot_bank": 0.00,
        "skala": [(None, 1, 1), (1, 3, 2), (3, 5, 3), (5, 10, 4), (10, None, 5)],
    },
    {
        "rasio": "ROA %", "label": "ROA Bank (%)", "tipe": "bank",
        "bobot_umum": 0.00, "bobot_bank": 0.08,
        "skala": [(None, 0.5, 1), (0.5, 1.0, 2), (1.0, 1.5, 3), (1.5, 2.5, 4), (2.5, None, 5)],
    },
    {
        "rasio": "FCF_to_NI", "label": "FCF/Net Income", "tipe": ["umum", "karya"],
        "bobot_umum": 0.05, "bobot_bank": 0.00,
        "skala": [(None, 0, 1), (0, 0.3, 2), (0.3, 0.7, 3), (0.7, 1.2, 4), (1.2, None, 5)],
    },
    {
        "rasio": "FCF_to_NI", "label": "FCF/Net Income Bank", "tipe": "bank",
        "bobot_umum": 0.00, "bobot_bank": 0.05,
        "skala": [(None, 0, 1), (0, 0.3, 2), (0.3, 0.7, 3), (0.7, 1.2, 4), (1.2, None, 5)],
    },

    # SOLVABILITAS
    {
        "rasio": "DER (x)", "label": "DER (x)", "tipe": "umum",
        "bobot_umum": 0.06, "bobot_bank": 0.00,
        "skala": [(2.0, None, 1), (1.5, 2.0, 2), (1.0, 1.5, 3), (0.5, 1.0, 4), (None, 0.5, 5)],
        "inverse": True,
    },
    {
        "rasio": "DER (x)", "label": "DER Karya (x)", "tipe": "karya",
        "bobot_umum": 0.06, "bobot_bank": 0.00,
        "skala": [(4.0, None, 1), (3.0, 4.0, 2), (2.0, 3.0, 3), (1.0, 2.0, 4), (None, 1.0, 5)],
        "inverse": True,
    },
    {
        "rasio": "DAR (x)", "label": "DAR (x)", "tipe": ["umum", "karya"],
        "bobot_umum": 0.02, "bobot_bank": 0.00,
        "skala": [(0.8, None, 1), (0.6, 0.8, 2), (0.4, 0.6, 3), (0.2, 0.4, 4), (None, 0.2, 5)],
        "inverse": True,
    },
    {
        "rasio": "Interest_Coverage", "label": "Interest Cov. (x)", "tipe": "umum",
        "bobot_umum": 0.06, "bobot_bank": 0.00,
        "skala": [(None, 1.0, 1), (1.0, 2.0, 2), (2.0, 5.0, 3), (5.0, 10.0, 4), (10.0, None, 5)],
    },
    {
        "rasio": "Interest_Coverage", "label": "Interest Cov. Karya (x)", "tipe": "karya",
        "bobot_umum": 0.06, "bobot_bank": 0.00,
        "skala": [(None, 1.0, 1), (1.0, 2.0, 2), (2.0, 5.0, 3), (5.0, 10.0, 4), (10.0, None, 5)],
    },
    {
        "rasio": "NetDebt_EBITDA", "label": "Net Debt/EBITDA (x)", "tipe": "umum",
        "bobot_umum": 0.06, "bobot_bank": 0.00,
        "skala": [(5.0, None, 1), (3.0, 5.0, 2), (2.0, 3.0, 3), (1.0, 2.0, 4), (None, 1.0, 5)],
        "inverse": True,
    },
    {
        "rasio": "NetDebt_EBITDA", "label": "Net Debt/EBITDA Karya (x)", "tipe": "karya",
        "bobot_umum": 0.05, "bobot_bank": 0.00,
        "skala": [(8.0, None, 1), (6.0, 8.0, 2), (4.0, 6.0, 3), (2.0, 4.0, 4), (None, 2.0, 5)],
        "inverse": True,
    },
    {
        "rasio": "Risk Factor", "label": "Risk Factor", "tipe": "bank",
        "bobot_umum": 0.00, "bobot_bank": 0.17,
        "skala": [(50, None, 1), (40, 50, 2), (30, 40, 3), (20, 30, 4), (None, 20, 5)],
        "inverse": True,
    },
    {
        "rasio": "Asset Turnover (x)", "label": "Asset Turnover Bank (x)", "tipe": "bank",
        "bobot_umum": 0.00, "bobot_bank": 0.17,
        "skala": [(None, 0.05, 1), (0.05, 0.08, 2), (0.08, 0.12, 3), (0.12, 0.15, 4), (0.15, None, 5)],
    },

    # VALUASI
    {
        "rasio": "PER (x)", "label": "PER (x)", "tipe": ["umum", "karya"],
        "bobot_umum": 0.06, "bobot_bank": 0.00,
        "skala": [(25, None, 1), (20, 25, 2), (15, 20, 3), (10, 15, 4), (None, 10, 5)],
        "inverse": True,
    },
    {
        "rasio": "PER (x)", "label": "PER Bank (x)", "tipe": "bank",
        "bobot_umum": 0.00, "bobot_bank": 0.08,
        "skala": [(25, None, 1), (20, 25, 2), (15, 20, 3), (10, 15, 4), (None, 10, 5)],
        "inverse": True,
    },
    {
        "rasio": "PBV (x)", "label": "PBV (x)", "tipe": ["umum", "karya"],
        "bobot_umum": 0.06, "bobot_bank": 0.00,
        "skala": [(3.0, None, 1), (2.0, 3.0, 2), (1.0, 2.0, 3), (0.5, 1.0, 4), (None, 0.5, 5)],
        "inverse": True,
    },
    {
        "rasio": "PBV (x)", "label": "PBV Bank (x)", "tipe": "bank",
        "bobot_umum": 0.00, "bobot_bank": 0.10,
        "skala": [(4.5, None, 1), (3.5, 4.5, 2), (2.5, 3.5, 3), (1.5, 2.5, 4), (None, 1.5, 5)],
        "inverse": True,
    },
    {
        "rasio": "EV_EBITDA_score_input", "label": "EV/EBITDA (x)", "tipe": ["umum", "karya"],
        "bobot_umum": 0.05, "bobot_bank": 0.00,
        "skala": [(20, None, 1), (15, 20, 2), (10, 15, 3), (7, 10, 4), (None, 7, 5)],
        "inverse": True,
    },
    {
        "rasio": "Dividend Yield %", "label": "Div. Yield (%)", "tipe": ["umum", "karya"],
        "bobot_umum": 0.06, "bobot_bank": 0.00,
        "skala": [(None, 0, 1), (0, 2, 2), (2, 4, 3), (4, 6, 4), (6, None, 5)],
    },
    {
        "rasio": "Dividend Yield %", "label": "Div. Yield Bank (%)", "tipe": "bank",
        "bobot_umum": 0.00, "bobot_bank": 0.05,
        "skala": [(None, 0, 1), (0, 2, 2), (2, 4, 3), (4, 6, 4), (6, None, 5)],
    },

    # PERTUMBUHAN
    {
        "rasio": "Revenue_CAGR3", "label": "Revenue CAGR 3Y (%)", "tipe": ["umum", "karya"],
        "bobot_umum": 0.03, "bobot_bank": 0.00,
        "skala": [(None, 0, 1), (0, 5, 2), (5, 10, 3), (10, 20, 4), (20, None, 5)],
    },
    {
        "rasio": "Revenue_CAGR3", "label": "Revenue CAGR 3Y Bank (%)", "tipe": "bank",
        "bobot_umum": 0.00, "bobot_bank": 0.05,
        "skala": [(None, 0, 1), (0, 5, 2), (5, 10, 3), (10, 20, 4), (20, None, 5)],
    },
    {
        "rasio": "EPS_CAGR3", "label": "EPS CAGR 3Y (%)", "tipe": ["umum", "karya"],
        "bobot_umum": 0.03, "bobot_bank": 0.00,
        "skala": [(None, -10, 1), (-10, 0, 2), (0, 8, 3), (8, 20, 4), (20, None, 5)],
    },
    {
        "rasio": "EPS_CAGR3", "label": "EPS CAGR 3Y Bank (%)", "tipe": "bank",
        "bobot_umum": 0.00, "bobot_bank": 0.05,
        "skala": [(None, -10, 1), (-10, 0, 2), (0, 8, 3), (8, 20, 4), (20, None, 5)],
    },

    # LIKUIDITAS & AKTIVITAS
    {
        "rasio": "Current Ratio (x)", "label": "Current Ratio (x)", "tipe": "umum",
        "bobot_umum": 0.03, "bobot_bank": 0.00,
        "skala": [(None, 0.8, 1), (0.8, 1.0, 2), (1.0, 1.5, 3), (1.5, 2.5, 4), (2.5, None, 5)],
    },
    {
        "rasio": "Current Ratio (x)", "label": "Current Ratio Karya (x)", "tipe": "karya",
        "bobot_umum": 0.05, "bobot_bank": 0.00,
        "skala": [(None, 1.0, 1), (1.0, 1.2, 2), (1.2, 1.5, 3), (1.5, 2.0, 4), (2.0, None, 5)],
    },
    {
        "rasio": "Inventory Turnover", "label": "Inventory TO (x)", "tipe": "umum",
        "bobot_umum": 0.03, "bobot_bank": 0.00,
        "skala": [(None, 2, 1), (2, 3, 2), (3, 5, 3), (5, 8, 4), (8, None, 5)],
    },
    {
        "rasio": "Asset Turnover (x)", "label": "Asset Turnover (x)", "tipe": ["umum", "karya"],
        "bobot_umum": 0.03, "bobot_bank": 0.00,
        "skala": [(None, 0.3, 1), (0.3, 0.5, 2), (0.5, 0.8, 3), (0.8, 1.2, 4), (1.2, None, 5)],
    },
    {
        "rasio": "Receivables TO", "label": "Receivables TO (x)", "tipe": "umum",
        "bobot_umum": 0.02, "bobot_bank": 0.00,
        "skala": [(None, 4, 1), (4, 6, 2), (6, 9, 3), (9, 12, 4), (12, None, 5)],
    },
    {
        "rasio": "Receivables TO", "label": "Receivables TO Karya (x)", "tipe": "karya",
        "bobot_umum": 0.03, "bobot_bank": 0.00,
        "skala": [(None, 2, 1), (2, 3, 2), (3, 4, 3), (4, 6, 4), (6, None, 5)],
    },
    {
        "rasio": "CCC", "label": "Cash Conv. Cycle (hari)", "tipe": "consumer",
        "bobot_umum": 0.03, "bobot_bank": 0.00,
        "skala": [(180, None, 1), (90, 180, 2), (30, 90, 3), (0, 30, 4), (None, 0, 5)],
        "inverse": True,
    },
]


def verify_weights() -> None:
    def applies(tipe, stype: str) -> bool:
        if tipe == "consumer":
            return False
        if tipe == "semua":
            return True
        if isinstance(tipe, list):
            return stype in tipe
        return tipe == stype

    for stype in ["umum", "bank", "karya"]:
        total = sum(
            (c["bobot_bank"] if stype == "bank" else c["bobot_umum"])
            for c in SCORING_CONFIG
            if applies(c["tipe"], stype)
            and (c["bobot_bank"] if stype == "bank" else c["bobot_umum"]) > 0
        )
        status = "✅" if abs(total - 1.0) < 0.001 else f"⚠️ diff={total - 1.0:+.4f}"
        print(f"  {status} bobot {stype:5s} = {total:.4f}")