from src.sectors import SECTOR_CONFIG, get_all_tickers, get_ticker_sector_map

# ════════════════════════════════════════════════════════════════
# KONFIGURASI PIPELINE & PARAMETER VALUASI
# ════════════════════════════════════════════════════════════════

DAFTAR_SAHAM = get_all_tickers()

TABLE_VALUATION = "idx_stock_valuation"
TABLE_DETAILS = "idx_stock_details"

BENCHMARK_TICKER = "^JKSE"
FX_USD_IDR_TICKER = "USDIDR=X"

# Fallback mapping dari IDX Sector ke internal sector jika yfinance kosong/'Unknown'
IDX_TO_INTERNAL_SECTOR = {
    "IDXINDUST": "Industrials",
    "IDXNONCYC": "Consumer Defensive",
    "IDXFINANCE": "Financial Services",
    "IDXCYCLIC": "Consumer Cyclical",
    "IDXTECHNO": "Technology",
    "IDXBASIC": "Basic Materials",
    "IDXENERGY": "Energy",
    "IDXHEALTH": "Healthcare",
    "IDXINFRA": "Communication Services",
    "IDXPROPERT": "Real Estate",
    "IDXTRANS": "Industrials",
}

# --- DCF & WACC Parameters (Indonesia Context) ---
RISK_FREE_RATE = 0.065
EQUITY_RISK_PREM = 0.055
TERMINAL_GROWTH = 0.045
BANK_TERMINAL_GROWTH = 0.050
BANK_KE_MIN = 0.110
BETA_MIN = 0.70
BETA_MAX = 2.50
DCF_YEARS = 5
WACC_MIN = 0.08
WACC_MAX = 0.20
TAX_RATE_DEFAULT = 0.22
COST_OF_DEBT_DEFAULT = 0.085
DCF_MIN_CAGR = -0.15
DCF_MAX_CAGR = 0.20

# --- Fair Value Weights ---
WEIGHT_DCF = 0.50
WEIGHT_GRAHAM = 0.30
WEIGHT_EV_EBITDA = 0.20

# --- Signal Thresholds ---
MOS_MURAH = 0.20
MOS_MAHAL = -0.10

# --- Liquidity Filters (IDX) ---
LIQUIDITY_MIN_ADV_IDR = 500_000_000.0
MIN_PRICE_IDR = 50.0

# Sektor siklikal yang menggunakan normalisasi laba/EBITDA mid-cycle
CYCLICAL_SECTORS = {"Energy", "Basic Materials"}

# ════════════════════════════════════════════════════════════════
# MAPPING yfinance → INTERNAL
# ════════════════════════════════════════════════════════════════

SECTOR_MAP = {
    "Technology": "Technology",
    "Healthcare": "Healthcare",
    "Financial Services": "Financial Services",
    "Consumer Defensive": "Consumer Defensive",
    "Consumer Cyclical": "Consumer Cyclical",
    "Communication Services": "Communication Services",
    "Utilities": "Utilities",
    "Industrials": "Industrials",
    "Basic Materials": "Basic Materials",
    "Energy": "Energy",
    "Real Estate": "Real Estate",
}

INDUSTRY_MAP = {
    # Technology
    "Software—Application": "Software",
    "Software—Infrastructure": "Software",
    "Information Technology Services": "Software",
    "Internet Content & Information": "Software",
    "Computer Hardware": "Computer Hardware",
    "Electronic Components": "Computer Hardware",
    "Electronics & Computer Distribution": "Computer Hardware",
    "Semiconductors": "Computer Hardware",
    "Communication Equipment": "Computer Hardware",
    "Consumer Electronics": "Computer Hardware",
    "Scientific & Technical Instruments": "Computer Hardware",

    # Healthcare
    "Drug Manufacturers—General": "Healthcare",
    "Drug Manufacturers—Specialty & Generic": "Healthcare",
    "Pharmaceutical Retailers": "Healthcare",
    "Biotechnology": "Healthcare",
    "Medical Devices": "Healthcare",
    "Medical Distribution": "Healthcare",
    "Medical Instruments & Supplies": "Healthcare",
    "Health Information Services": "Healthcare",
    "Healthcare Plans": "Healthcare",
    "Medical Care Facilities": "Healthcare",
    "Diagnostics & Research": "Healthcare",

    # Financial Services
    "Banks—Regional": "Banks",
    "Banks—Diversified": "Banks",
    "Insurance—Life": "Insurance",
    "Insurance—Property & Casualty": "Insurance",
    "Insurance—Diversified": "Insurance",
    "Insurance—Reinsurance": "Insurance",
    "Insurance—Specialty": "Insurance",
    "Credit Services": "Credit Services",
    "Financial Conglomerates": "Conglomerates",
    "Capital Markets": "Asset Management",
    "Asset Management": "Asset Management",
    "Investment—Banking & Investment Services": "Asset Management",
    "Financial Data & Stock Exchanges": "Asset Management",
    "Mortgage Finance": "Credit Services",

    # Consumer Defensive
    "Tobacco": "Tobacco",
    "Household & Personal Products": "Household & Personal Products",
    "Packaged Foods": "Packaged Foods",
    "Confectioners": "Packaged Foods",
    "Beverages—Non-Alcoholic": "Packaged Foods",
    "Beverages—Alcoholic": "Packaged Foods",
    "Beverages—Brewers": "Packaged Foods",
    "Farm Products": "Packaged Foods",
    "Food Distribution": "Packaged Foods",
    "Grocery Stores": "Household & Personal Products",
    "Discount Stores": "Household & Personal Products",

    # Consumer Cyclical
    "Broadcasting": "Entertainment",
    "Entertainment": "Entertainment",
    "Publishing": "Entertainment",
    "Advertising Agencies": "Entertainment",
    "Leisure": "Leisure Products",
    "Travel Services": "Restaurants / Travel Services",
    "Gambling": "Leisure Products",
    "Specialty Retail": "Specialty Retail",
    "Department Stores": "Specialty Retail",
    "Home Improvement Retail": "Specialty Retail",
    "Luxury Goods": "Apparel Retail",
    "Apparel Retail": "Apparel Retail",
    "Apparel Manufacturing": "Apparel Retail",
    "Footwear & Accessories": "Apparel Retail",
    "Auto Manufacturers": "Auto Manufacturers",
    "Auto Parts": "Auto Manufacturers",
    "Auto & Truck Dealerships": "Auto Manufacturers",
    "Furnishings, Fixtures & Appliances": "Furnishings / Appliances",
    "Residential Construction": "Furnishings / Appliances",
    "Personal Services": "Restaurants / Travel Services",
    "Restaurants": "Restaurants / Travel Services",
    "Hotels & Motels": "Restaurants / Travel Services",

    # Communication Services (Telco & Media)
    "Telecom Services": "Telecom Services",

    # Industrials (Manufaktur, Konstruksi & Logistik)
    "Airport & Air Services": "Railroads / Logistics",
    "Toll Roads": "Railroads / Logistics",
    "Ports & Services": "Railroads / Logistics",
    "Railroads": "Airlines / Railroads / Marine",
    "Airlines": "Airlines / Railroads / Marine",
    "Marine Shipping": "Airlines / Railroads / Marine",
    "Trucking": "Integrated Freight & Logistics",
    "Integrated Freight & Logistics": "Integrated Freight & Logistics",
    "Courier & Delivery": "Integrated Freight & Logistics",
    "Engineering & Construction": "Engineering & Construction",
    "Infrastructure Operations": "Railroads / Logistics",
    "Conglomerates": "Conglomerates",
    "Specialty Industrial Machinery": "Industrial Products",
    "Industrial Distribution": "Industrial Products",
    "Electrical Equipment & Parts": "Industrial Products",
    "Metal Fabrication": "Industrial Products",
    "Tools & Accessories": "Industrial Products",
    "Staffing & Employment Services": "Engineering & Construction",
    "Waste Management": "Engineering & Construction",
    "Security & Protection Services": "Engineering & Construction",
    "Rental & Leasing Services": "Engineering & Construction",
    "Business Equipment & Supplies": "Industrial Products",
    "Consulting Services": "Engineering & Construction",

    # Utilities
    "Utilities—Regulated Electric": "Utilities",
    "Utilities—Regulated Gas": "Utilities",
    "Utilities—Regulated Water": "Utilities",
    "Utilities—Independent Power Producers": "Utilities",
    "Utilities—Renewable": "Renewable",
    "Utilities—Diversified": "Utilities",

    # Energy
    "Oil & Gas Integrated": "Oil & Gas",
    "Oil & Gas E&P": "Oil & Gas",
    "Oil & Gas Midstream": "Oil & Gas",
    "Oil & Gas Refining & Marketing": "Oil & Gas",
    "Oil & Gas Equipment & Services": "Oil & Gas",
    "Thermal Coal": "Thermal Coal",
    "Coking Coal": "Thermal Coal",
    "Solar": "Renewable",

    # Basic Materials
    "Steel": "Basic Materials",
    "Aluminum": "Basic Materials",
    "Copper": "Basic Materials",
    "Gold": "Basic Materials",
    "Silver": "Basic Materials",
    "Specialty Chemicals": "Basic Materials",
    "Chemicals": "Basic Materials",
    "Paper & Paper Products": "Basic Materials",
    "Lumber & Wood Production": "Basic Materials",
    "Agricultural Inputs": "Basic Materials",
    "Building Materials": "Basic Materials",
    "Cement": "Basic Materials",
    "Other Industrial Metals & Mining": "Basic Materials",

    # Real Estate
    "Real Estate—Development": "Real Estate",
    "Real Estate—Diversified": "Real Estate",
    "Real Estate Services": "Real Estate",
    "REIT—Diversified": "Real Estate",
    "REIT—Office": "Real Estate",
    "REIT—Retail": "Real Estate",
    "REIT—Industrial": "Real Estate",
    "REIT—Residential": "Real Estate",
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
# GRAHAM CONSTANTS & MULTIPLES (TERKALIBRASI UNTUK IDX)
# ════════════════════════════════════════════════════════════════

GRAHAM_K_DEFAULT = 22.5

GRAHAM_CONSTANTS = {
    ("Consumer Defensive", "Tobacco"):                       {"K": 21.60, "target_pe": 12.00, "target_pb": 1.80},
    ("Consumer Defensive", "Household & Personal Products"): {"K": 70.00, "target_pe": 20.00, "target_pb": 3.50},
    ("Consumer Defensive", "Packaged Foods"):                {"K": 40.00, "target_pe": 16.00, "target_pb": 2.50},

    ("Consumer Cyclical",  "Entertainment"):                 {"K": 18.00, "target_pe": 12.00, "target_pb": 1.50},
    ("Consumer Cyclical",  "Specialty Retail"):              {"K": 21.00, "target_pe": 14.00, "target_pb": 1.50},
    ("Consumer Cyclical",  "Apparel Retail"):                {"K": 14.40, "target_pe": 12.00, "target_pb": 1.20},
    ("Consumer Cyclical",  "Auto Manufacturers"):            {"K": 16.80, "target_pe": 12.00, "target_pb": 1.40},
    ("Consumer Cyclical",  "Leisure Products"):              {"K": 18.00, "target_pe": 12.00, "target_pb": 1.50},
    ("Consumer Cyclical",  "Furnishings / Appliances"):      {"K": 15.60, "target_pe": 12.00, "target_pb": 1.30},
    ("Consumer Cyclical",  "Restaurants / Travel Services"): {"K": 24.00, "target_pe": 15.00, "target_pb": 1.60},

    ("Communication Services", "Telecom Services"):          {"K": 33.00, "target_pe": 15.00, "target_pb": 2.20},
    ("Communication Services", "Entertainment"):             {"K": 18.00, "target_pe": 12.00, "target_pb": 1.50},

    ("Technology",         "Software"):                      {"K": 66.00, "target_pe": 22.00, "target_pb": 3.00},
    ("Technology",         "Computer Hardware"):             {"K": 28.00, "target_pe": 14.00, "target_pb": 2.00},

    ("Healthcare",         "Healthcare"):                    {"K": 60.00, "target_pe": 20.00, "target_pb": 3.00},

    ("Financial Services", "Banks"):                         {"K": 23.40, "target_pe": 13.00, "target_pb": 1.80},
    ("Financial Services", "Insurance"):                     {"K": 12.00, "target_pe": 10.00, "target_pb": 1.20},
    ("Financial Services", "Credit Services"):               {"K": 12.00, "target_pe": 10.00, "target_pb": 1.20},
    ("Financial Services", "Asset Management"):              {"K": 30.00, "target_pe": 15.00, "target_pb": 2.00},
    ("Financial Services", "Conglomerates"):                 {"K": 19.20, "target_pe": 12.00, "target_pb": 1.60},

    ("Industrials",        "Conglomerates"):                 {"K": 14.00, "target_pe": 10.00, "target_pb": 1.40},
    ("Industrials",        "Industrial Products"):           {"K": 13.00, "target_pe": 10.00, "target_pb": 1.30},
    ("Industrials",        "Engineering & Construction"):    {"K":  8.00, "target_pe":  8.00, "target_pb": 1.00},
    ("Industrials",        "Railroads / Logistics"):         {"K": 18.00, "target_pe": 12.00, "target_pb": 1.50},
    ("Industrials",        "Telecom Services"):              {"K": 33.00, "target_pe": 15.00, "target_pb": 2.20},
    ("Industrials",        "Entertainment"):                 {"K": 18.00, "target_pe": 12.00, "target_pb": 1.50},
    ("Industrials",        "Airlines / Railroads / Marine"): {"K":  8.00, "target_pe":  8.00, "target_pb": 1.00},
    ("Industrials",        "Integrated Freight & Logistics"):{"K": 19.20, "target_pe": 12.00, "target_pb": 1.60},

    ("Utilities",          "Utilities"):                     {"K": 25.20, "target_pe": 14.00, "target_pb": 1.80},
    ("Utilities",          "Renewable"):                     {"K": 45.00, "target_pe": 18.00, "target_pb": 2.50},

    ("Energy",             "Oil & Gas"):                     {"K": 11.20, "target_pe":  8.00, "target_pb": 1.40},
    ("Energy",             "Thermal Coal"):                  {"K":  9.75, "target_pe":  6.50, "target_pb": 1.50},
    ("Energy",             "Renewable"):                     {"K": 45.00, "target_pe": 18.00, "target_pb": 2.50},

    ("Basic Materials",    "Basic Materials"):               {"K": 18.00, "target_pe": 12.00, "target_pb": 1.50},

    ("Real Estate",        "Real Estate"):                   {"K": 12.00, "target_pe": 12.00, "target_pb": 1.00},
}

EV_EBITDA_TARGETS = {
    "Technology":             15.0,
    "Healthcare":             13.0,
    "Consumer Defensive":     11.0,
    "Consumer Cyclical":       9.0,
    "Communication Services":  8.5,
    "Financial Services":      9.0,
    "Energy":                  5.0,
    "Basic Materials":         6.5,
    "Industrials":             7.5,
    "Utilities":               9.0,
    "Real Estate":             9.0,
}
EV_EBITDA_DEFAULT = 8.0

EV_SALES_TARGETS = {
    "Technology":             4.0,
    "Healthcare":             3.0,
    "Consumer Defensive":     1.8,
    "Consumer Cyclical":      1.2,
    "Communication Services": 2.2,
    "Financial Services":     2.5,
    "Energy":                 1.0,
    "Basic Materials":        1.0,
    "Industrials":            1.0,
    "Utilities":              2.0,
    "Real Estate":            2.5,
}
EV_SALES_DEFAULT = 1.5

EV_EBITDA_SCORE_SKALA = {
    "Technology":             [(30, None, 1), (22, 30, 2), (15, 22, 3), (10, 15, 4), (None, 10, 5)],
    "Healthcare":             [(25, None, 1), (18, 25, 2), (13, 18, 3), (9, 13, 4),  (None, 9, 5)],
    "Communication Services": [(15, None, 1), (12, 15, 2), (8.5, 12, 3), (6, 8.5, 4), (None, 6, 5)],
    "Energy":                 [(8, None, 1),  (6, 8, 2),   (4.5, 6, 3), (3, 4.5, 4), (None, 3, 5)],
    "Basic Materials":        [(10, None, 1), (8, 10, 2),  (5.5, 8, 3), (3.5, 5.5, 4), (None, 3.5, 5)],
}
EV_EBITDA_SCORE_SKALA_DEFAULT = [(18, None, 1), (13, 18, 2), (9, 13, 3), (6, 9, 4), (None, 6, 5)]

CONSUMER_SECTORS = {"Consumer Defensive", "Consumer Cyclical"}


# ════════════════════════════════════════════════════════════════
# SCORING CONFIG (Label seragam per metrik agar bebas kolom sparse)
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
        "kategori": "Profitabilitas", "rasio": "GPM %", "label": "GPM (%)", "tipe": "umum",
        "bobot_umum": 0.03, "bobot_bank": 0.00,
        "skala": [(None, 10, 1), (10, 20, 2), (20, 30, 3), (30, 50, 4), (50, None, 5)],
    },
    {
        "kategori": "Profitabilitas", "rasio": "GPM %", "label": "GPM (%)", "tipe": "karya",
        "bobot_umum": 0.05, "bobot_bank": 0.00,
        "skala": [(None, 5, 1), (5, 10, 2), (10, 15, 3), (15, 20, 4), (20, None, 5)],
    },
    {
        "kategori": "Profitabilitas", "rasio": "OPM %", "label": "OPM (%)", "tipe": "umum",
        "bobot_umum": 0.08, "bobot_bank": 0.00,
        "skala": [(None, 5, 1), (5, 10, 2), (10, 15, 3), (15, 25, 4), (25, None, 5)],
    },
    {
        "kategori": "Profitabilitas", "rasio": "OPM %", "label": "OPM (%)", "tipe": "karya",
        "bobot_umum": 0.07, "bobot_bank": 0.00,
        "skala": [(None, 3, 1), (3, 6, 2), (6, 10, 3), (10, 15, 4), (15, None, 5)],
    },
    {
        "kategori": "Profitabilitas", "rasio": "NPM %", "label": "NPM (%)", "tipe": ["umum", "karya"],
        "bobot_umum": 0.08, "bobot_bank": 0.00,
        "skala": [(None, 0, 1), (0, 5, 2), (5, 10, 3), (10, 15, 4), (15, None, 5)],
    },
    {
        "kategori": "Profitabilitas", "rasio": "NPM %", "label": "NPM (%)", "tipe": "bank",
        "bobot_umum": 0.00, "bobot_bank": 0.08,
        "skala": [(None, 10, 1), (10, 15, 2), (15, 20, 3), (20, 30, 4), (30, None, 5)],
    },
    {
        "kategori": "Profitabilitas", "rasio": "ROE %", "label": "ROE (%)", "tipe": ["umum", "karya"],
        "bobot_umum": 0.12, "bobot_bank": 0.00,
        "skala": [(None, 5, 1), (5, 8, 2), (8, 12, 3), (12, 20, 4), (20, None, 5)],
    },
    {
        "kategori": "Profitabilitas", "rasio": "ROE %", "label": "ROE (%)", "tipe": "bank",
        "bobot_umum": 0.00, "bobot_bank": 0.22,
        "skala": [(None, 5, 1), (5, 10, 2), (10, 14, 3), (14, 18, 4), (18, None, 5)],
    },
    {
        "kategori": "Profitabilitas", "rasio": "ROA %", "label": "ROA (%)", "tipe": ["umum", "karya"],
        "bobot_umum": 0.04, "bobot_bank": 0.00,
        "skala": [(None, 1, 1), (1, 3, 2), (3, 5, 3), (5, 10, 4), (10, None, 5)],
    },
    {
        "kategori": "Profitabilitas", "rasio": "ROA %", "label": "ROA (%)", "tipe": "bank",
        "bobot_umum": 0.00, "bobot_bank": 0.14,
        "skala": [(None, 0.5, 1), (0.5, 1.0, 2), (1.0, 1.5, 3), (1.5, 2.5, 4), (2.5, None, 5)],
    },
    {
        "kategori": "Profitabilitas", "rasio": "FCF_to_NI", "label": "FCF/Net Income", "tipe": ["umum", "karya"],
        "bobot_umum": 0.05, "bobot_bank": 0.00,
        "skala": [(None, 0, 1), (0, 0.3, 2), (0.3, 0.7, 3), (0.7, 1.2, 4), (1.2, None, 5)],
    },

    # SOLVABILITAS
    {
        "kategori": "Solvabilitas", "rasio": "DER (x)", "label": "DER (x)", "tipe": "umum",
        "bobot_umum": 0.06, "bobot_bank": 0.00,
        "skala": [(2.0, None, 1), (1.5, 2.0, 2), (1.0, 1.5, 3), (0.5, 1.0, 4), (None, 0.5, 5)],
        "inverse": True,
    },
    {
        "kategori": "Solvabilitas", "rasio": "DER (x)", "label": "DER (x)", "tipe": "karya",
        "bobot_umum": 0.06, "bobot_bank": 0.00,
        "skala": [(4.0, None, 1), (3.0, 4.0, 2), (2.0, 3.0, 3), (1.0, 2.0, 4), (None, 1.0, 5)],
        "inverse": True,
    },
    {
        "kategori": "Solvabilitas", "rasio": "DAR (x)", "label": "DAR (x)", "tipe": ["umum", "karya"],
        "bobot_umum": 0.02, "bobot_bank": 0.00,
        "skala": [(0.8, None, 1), (0.6, 0.8, 2), (0.4, 0.6, 3), (0.2, 0.4, 4), (None, 0.2, 5)],
        "inverse": True,
    },
    {
        "kategori": "Solvabilitas", "rasio": "Interest_Coverage", "label": "Interest Cov. (x)", "tipe": ["umum", "karya"],
        "bobot_umum": 0.06, "bobot_bank": 0.00,
        "skala": [(None, 1.0, 1), (1.0, 2.0, 2), (2.0, 5.0, 3), (5.0, 10.0, 4), (10.0, None, 5)],
    },
    {
        "kategori": "Solvabilitas", "rasio": "NetDebt_EBITDA", "label": "Net Debt/EBITDA (x)", "tipe": "umum",
        "bobot_umum": 0.06, "bobot_bank": 0.00,
        "skala": [(5.0, None, 1), (3.0, 5.0, 2), (2.0, 3.0, 3), (1.0, 2.0, 4), (None, 1.0, 5)],
        "inverse": True,
    },
    {
        "kategori": "Solvabilitas", "rasio": "NetDebt_EBITDA", "label": "Net Debt/EBITDA (x)", "tipe": "karya",
        "bobot_umum": 0.05, "bobot_bank": 0.00,
        "skala": [(8.0, None, 1), (6.0, 8.0, 2), (4.0, 6.0, 3), (2.0, 4.0, 4), (None, 2.0, 5)],
        "inverse": True,
    },
    {
        "kategori": "Solvabilitas", "rasio": "Capital_Ratio_Pct", "label": "Capital Ratio (%)", "tipe": "bank",
        "bobot_umum": 0.00, "bobot_bank": 0.12,
        "skala": [(None, 6, 1), (6, 9, 2), (9, 12, 3), (12, 15, 4), (15, None, 5)],
    },
    {
        "kategori": "Solvabilitas", "rasio": "Risk Factor", "label": "Risk Factor (%)", "tipe": "bank",
        "bobot_umum": 0.00, "bobot_bank": 0.06,
        "skala": [(50, None, 1), (40, 50, 2), (30, 40, 3), (20, 30, 4), (None, 20, 5)],
        "inverse": True,
    },

    # VALUASI
    {
        "kategori": "Valuasi", "rasio": "PER (x)", "label": "PER (x)", "tipe": ["umum", "karya"],
        "bobot_umum": 0.06, "bobot_bank": 0.00,
        "skala": [(25, None, 1), (20, 25, 2), (15, 20, 3), (10, 15, 4), (None, 10, 5)],
        "inverse": True,
    },
    {
        "kategori": "Valuasi", "rasio": "PER (x)", "label": "PER (x)", "tipe": "bank",
        "bobot_umum": 0.00, "bobot_bank": 0.08,
        "skala": [(25, None, 1), (20, 25, 2), (15, 20, 3), (10, 15, 4), (None, 10, 5)],
        "inverse": True,
    },
    {
        "kategori": "Valuasi", "rasio": "PBV (x)", "label": "PBV (x)", "tipe": ["umum", "karya"],
        "bobot_umum": 0.06, "bobot_bank": 0.00,
        "skala": [(3.0, None, 1), (2.0, 3.0, 2), (1.0, 2.0, 3), (0.5, 1.0, 4), (None, 0.5, 5)],
        "inverse": True,
    },
    {
        "kategori": "Valuasi", "rasio": "PBV (x)", "label": "PBV (x)", "tipe": "bank",
        "bobot_umum": 0.00, "bobot_bank": 0.12,
        "skala": [(4.0, None, 1), (3.0, 4.0, 2), (2.0, 3.0, 3), (1.2, 2.0, 4), (None, 1.2, 5)],
        "inverse": True,
    },
    {
        "kategori": "Valuasi", "rasio": "EV_EBITDA_score_input", "label": "EV/EBITDA (x)", "tipe": ["umum", "karya"],
        "bobot_umum": 0.05, "bobot_bank": 0.00,
        "skala": [(18, None, 1), (13, 18, 2), (9, 13, 3), (6, 9, 4), (None, 6, 5)],
        "inverse": True,
    },
    {
        "kategori": "Valuasi", "rasio": "Dividend Yield %", "label": "Div. Yield (%)", "tipe": ["umum", "karya"],
        "bobot_umum": 0.06, "bobot_bank": 0.00,
        "skala": [(None, 0, 1), (0, 2, 2), (2, 4, 3), (4, 6, 4), (6, None, 5)],
    },
    {
        "kategori": "Valuasi", "rasio": "Dividend Yield %", "label": "Div. Yield (%)", "tipe": "bank",
        "bobot_umum": 0.00, "bobot_bank": 0.08,
        "skala": [(None, 0, 1), (0, 2, 2), (2, 4, 3), (4, 6, 4), (6, None, 5)],
    },

    # PERTUMBUHAN
    {
        "kategori": "Pertumbuhan", "rasio": "Revenue_CAGR3", "label": "Revenue CAGR 3Y (%)", "tipe": ["umum", "karya"],
        "bobot_umum": 0.03, "bobot_bank": 0.00,
        "skala": [(None, 0, 1), (0, 5, 2), (5, 10, 3), (10, 20, 4), (20, None, 5)],
    },
    {
        "kategori": "Pertumbuhan", "rasio": "Revenue_CAGR3", "label": "Revenue CAGR 3Y (%)", "tipe": "bank",
        "bobot_umum": 0.00, "bobot_bank": 0.05,
        "skala": [(None, 0, 1), (0, 5, 2), (5, 10, 3), (10, 20, 4), (20, None, 5)],
    },
    {
        "kategori": "Pertumbuhan", "rasio": "EPS_CAGR3", "label": "EPS CAGR 3Y (%)", "tipe": ["umum", "karya"],
        "bobot_umum": 0.03, "bobot_bank": 0.00,
        "skala": [(None, -10, 1), (-10, 0, 2), (0, 8, 3), (8, 20, 4), (20, None, 5)],
    },
    {
        "kategori": "Pertumbuhan", "rasio": "EPS_CAGR3", "label": "EPS CAGR 3Y (%)", "tipe": "bank",
        "bobot_umum": 0.00, "bobot_bank": 0.05,
        "skala": [(None, -10, 1), (-10, 0, 2), (0, 8, 3), (8, 20, 4), (20, None, 5)],
    },

    # LIKUIDITAS & AKTIVITAS
    {
        "kategori": "Likuiditas & Aktivitas", "rasio": "Current Ratio (x)", "label": "Current Ratio (x)", "tipe": "umum",
        "bobot_umum": 0.03, "bobot_bank": 0.00,
        "skala": [(None, 0.8, 1), (0.8, 1.0, 2), (1.0, 1.5, 3), (1.5, 2.5, 4), (2.5, None, 5)],
    },
    {
        "kategori": "Likuiditas & Aktivitas", "rasio": "Current Ratio (x)", "label": "Current Ratio (x)", "tipe": "karya",
        "bobot_umum": 0.05, "bobot_bank": 0.00,
        "skala": [(None, 1.0, 1), (1.0, 1.2, 2), (1.2, 1.5, 3), (1.5, 2.0, 4), (2.0, None, 5)],
    },
    {
        "kategori": "Likuiditas & Aktivitas", "rasio": "Inventory Turnover", "label": "Inventory TO (x)", "tipe": "umum",
        "bobot_umum": 0.03, "bobot_bank": 0.00,
        "skala": [(None, 2, 1), (2, 3, 2), (3, 5, 3), (5, 8, 4), (8, None, 5)],
    },
    {
        "kategori": "Likuiditas & Aktivitas", "rasio": "Asset Turnover (x)", "label": "Asset Turnover (x)", "tipe": ["umum", "karya"],
        "bobot_umum": 0.03, "bobot_bank": 0.00,
        "skala": [(None, 0.3, 1), (0.3, 0.5, 2), (0.5, 0.8, 3), (0.8, 1.2, 4), (1.2, None, 5)],
    },
    {
        "kategori": "Likuiditas & Aktivitas", "rasio": "Receivables TO", "label": "Receivables TO (x)", "tipe": "umum",
        "bobot_umum": 0.02, "bobot_bank": 0.00,
        "skala": [(None, 4, 1), (4, 6, 2), (6, 9, 3), (9, 12, 4), (12, None, 5)],
    },
    {
        "kategori": "Likuiditas & Aktivitas", "rasio": "Receivables TO", "label": "Receivables TO (x)", "tipe": "karya",
        "bobot_umum": 0.03, "bobot_bank": 0.00,
        "skala": [(None, 2, 1), (2, 3, 2), (3, 4, 3), (4, 6, 4), (6, None, 5)],
    },
    {
        "kategori": "Likuiditas & Aktivitas", "rasio": "CCC", "label": "Cash Conv. Cycle (hari)", "tipe": "consumer",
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
