"""100% fictional entity registry, currency helpers, and real-brand / PII guards."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.domain.context import Brand, Contact, Creator, Platform, PlatformAudience


@dataclass(frozen=True)
class CreatorSeed:
    id: str
    name: str
    niche: str
    platform: Platform
    handle: str
    followers: int
    rate_floor_cents: int
    stated_preferences: dict[str, str | int | float | bool | None]


@dataclass(frozen=True)
class BrandSeed:
    id: str
    name: str
    category: str
    domain: str
    contact_name: str
    contact_role: str
    contact_slug: str
    secondary_name: str | None = None
    secondary_role: str | None = None
    secondary_slug: str | None = None


def fmt_usd(cents: int) -> str:
    """Format integer cents into canonical display USD without spurious decimals."""
    dollars, rem = divmod(cents, 100)
    if rem == 0:
        return f"${dollars:,}"
    return f"${dollars:,}.{rem:02d}"


def build_creator(seed: CreatorSeed) -> Creator:
    return Creator(
        id=seed.id,
        name=seed.name,
        niche=seed.niche,
        audience=[
            PlatformAudience(
                platform=seed.platform,
                handle=seed.handle,
                followers=seed.followers,
            )
        ],
        rate_floor_cents=seed.rate_floor_cents,
        stated_preferences=dict(seed.stated_preferences),
    )


def build_brand(seed: BrandSeed) -> Brand:
    assert seed.domain.endswith(".example"), f"Non-reserved domain: {seed.domain}"
    contacts = [
        Contact(
            name=seed.contact_name,
            email=f"{seed.contact_slug}@{seed.domain}",
            role=seed.contact_role,
        )
    ]
    if seed.secondary_name and seed.secondary_slug:
        contacts.append(
            Contact(
                name=seed.secondary_name,
                email=f"{seed.secondary_slug}@{seed.domain}",
                role=seed.secondary_role,
            )
        )
    return Brand(
        id=seed.id,
        name=seed.name,
        category=seed.category,
        contacts=contacts,
    )


# Dedicated fictional rival names for exclusivity-conflict storylines.
FICTIONAL_RIVALS: tuple[str, ...] = (
    "Northpeak Gear",
    "Ridgeway Running",
    "Cobalt Hydration",
    "Bayside Skincare",
    "Kettlerock Coffee",
    "Timberline Nutrition",
    "Suncrest Wellness",
    "Cinder Studio",
)

# Dedicated fictional showcase cast (disjoint from dev pool).
SHOWCASE_CREATORS: dict[str, CreatorSeed] = {
    "nadia": CreatorSeed(
        id="creator_show_nadia",
        name="Nadia Okafor",
        niche="wellness",
        platform=Platform.INSTAGRAM,
        handle="@nadiaeveryday",
        followers=148000,
        rate_floor_cents=280000,
        stated_preferences={"requires_paid_media_compensation": True, "max_usage_days": 180},
    ),
    "maya": CreatorSeed(
        id="creator_show_maya",
        name="Maya Chen",
        niche="fitness",
        platform=Platform.INSTAGRAM,
        handle="@mayamoves",
        followers=182000,
        rate_floor_cents=400000,
        stated_preferences={"max_exclusivity_days": 30, "requires_paid_media_compensation": True},
    ),
    "tessa": CreatorSeed(
        id="creator_show_tessa",
        name="Tessa Morales",
        niche="running",
        platform=Platform.INSTAGRAM,
        handle="@tessastrides",
        followers=225000,
        rate_floor_cents=400000,
        stated_preferences={
            "max_exclusivity_days": 30,
            "perpetual_uplift_cents": 210000,
            "requires_paid_media_compensation": True,
        },
    ),
    "lina": CreatorSeed(
        id="creator_show_lina",
        name="Lina Zhou",
        niche="home_design",
        platform=Platform.TIKTOK,
        handle="@linainterior",
        followers=164000,
        rate_floor_cents=320000,
        stated_preferences={"requires_paid_media_compensation": True, "prefers_async_email": True},
    ),
    "aiden": CreatorSeed(
        id="creator_show_aiden",
        name="Aiden Morales",
        niche="culinary",
        platform=Platform.TIKTOK,
        handle="@aidencooks",
        followers=119000,
        rate_floor_cents=240000,
        stated_preferences={"requires_paid_media_compensation": True},
    ),
    "julian": CreatorSeed(
        id="creator_show_julian",
        name="Julian Ortiz",
        niche="supplements_fitness",
        platform=Platform.YOUTUBE,
        handle="@julianlifts",
        followers=290000,
        rate_floor_cents=380000,
        stated_preferences={
            "requires_paid_media_compensation": True,
            "disclosure_policy": "ftc_mandatory",
        },
    ),
}

SHOWCASE_BRANDS: dict[str, BrandSeed] = {
    "luma": BrandSeed(
        id="brand_show_luma",
        name="Luma Botanics",
        category="wellness_beverage",
        domain="lumabotanics.example",
        contact_name="Chris Patel",
        contact_role="partnerships",
        contact_slug="chris",
    ),
    "solara": BrandSeed(
        id="brand_show_solara",
        name="Solara Athletics",
        category="activewear",
        domain="solara.example",
        contact_name="Jordan Reyes",
        contact_role="partnerships",
        contact_slug="jordan",
    ),
    "stridewell": BrandSeed(
        id="brand_show_stridewell",
        name="Stridewell Apparel",
        category="activewear",
        domain="stridewell.example",
        contact_name="Alex Rivera",
        contact_role="brand_marketing",
        contact_slug="alex",
        secondary_name="Morgan Shaw",
        secondary_role="brand_finance",
        secondary_slug="finance",
    ),
    "bramble": BrandSeed(
        id="brand_show_bramble",
        name="Bramble Home",
        category="home_goods",
        domain="bramblehome.example",
        contact_name="Greg Moss",
        contact_role="partnerships",
        contact_slug="greg",
    ),
    "harbor": BrandSeed(
        id="brand_show_harbor",
        name="Harbor Goods",
        category="kitchenware",
        domain="harborgoods.example",
        contact_name="Dana Ruiz",
        contact_role="brand_marketing",
        contact_slug="dana",
    ),
    "copperline": BrandSeed(
        id="brand_show_copperline",
        name="Copperline Labs",
        category="sports_nutrition",
        domain="copperlinelabs.example",
        contact_name="Derek Shaw",
        contact_role="growth_marketing",
        contact_slug="derek",
    ),
}

# Fictional development creator pool (disjoint from showcase cast).
DEV_CREATORS: tuple[CreatorSeed, ...] = (
    CreatorSeed("creator_dev_01", "Devon Brooks", "tech", Platform.YOUTUBE, "@devonbuilds", 210000, 500000, {"max_exclusivity_days": 30, "requires_paid_media_compensation": True}),
    CreatorSeed("creator_dev_02", "Priya Nair", "skincare", Platform.TIKTOK, "@priyaglows", 136000, 250000, {"max_exclusivity_days": 30, "avoid_broad_skincare_lock": True}),
    CreatorSeed("creator_dev_03", "Elena Vance", "home_decor", Platform.INSTAGRAM, "@elenaspaces", 195000, 350000, {"requires_paid_media_compensation": True, "max_usage_days": 90}),
    CreatorSeed("creator_dev_04", "Marcus Cole", "strength", Platform.INSTAGRAM, "@marcusiron", 174000, 300000, {"disclosure_policy": "ftc_mandatory", "requires_paid_media_compensation": True}),
    CreatorSeed("creator_dev_05", "Sofia Alvarez", "beauty", Platform.TIKTOK, "@sofiastudio", 158000, 320000, {"requires_paid_media_compensation": True}),
    CreatorSeed("creator_dev_06", "Tariq Hassan", "travel", Platform.YOUTUBE, "@tariqroams", 260000, 500000, {"single_integration_floor_cents": 320000, "requires_paid_media_compensation": True}),
    CreatorSeed("creator_dev_07", "Chloe Park", "coffee_lifestyle", Platform.INSTAGRAM, "@chloepours", 112000, 240000, {"min_turnaround_hours": 48, "requires_paid_media_compensation": True}),
    CreatorSeed("creator_dev_08", "Sienna Grant", "outdoors", Platform.INSTAGRAM, "@siennatrails", 188000, 360000, {"max_exclusivity_days": 45, "requires_paid_media_compensation": True}),
    CreatorSeed("creator_dev_09", "Omar Haddad", "productivity", Platform.YOUTUBE, "@omarflows", 142000, 300000, {"requires_paid_media_compensation": True}),
    CreatorSeed("creator_dev_10", "Jade Foster", "cycling", Platform.INSTAGRAM, "@jaderides", 167000, 340000, {"max_exclusivity_days": 30, "requires_paid_media_compensation": True}),
    CreatorSeed("creator_dev_11", "Kevin Tran", "desk_setup", Platform.TIKTOK, "@kevintalkstech", 315000, 650000, {"entity_type": "LLC", "requires_po_before_shoot": True}),
    CreatorSeed("creator_dev_12", "Zoe Mercer", "baking", Platform.INSTAGRAM, "@zoebakes", 129000, 280000, {"preferred_net_days": 30, "requires_paid_media_compensation": True}),
    CreatorSeed("creator_dev_13", "Amara Diallo", "wellness", Platform.INSTAGRAM, "@amarabalance", 204000, 350000, {"brand_safety_strict": True, "requires_paid_media_compensation": True}),
    CreatorSeed("creator_dev_14", "Noah Bennett", "audio_gear", Platform.YOUTUBE, "@noahsoundlab", 280000, 800000, {"no_ai_likeness_training": True, "retain_copyright": True}),
    CreatorSeed("creator_dev_15", "Camille Laurent", "fashion", Platform.INSTAGRAM, "@camilleedits", 242000, 450000, {"max_exclusivity_days": 30, "no_raw_footage_free": True}),
    CreatorSeed("creator_dev_16", "Mateo Silva", "gaming", Platform.YOUTUBE, "@mateoplays", 390000, 550000, {"requires_paid_media_compensation": True}),
    CreatorSeed("creator_dev_17", "Hannah Kim", "parenting", Platform.TIKTOK, "@hannahdaily", 175000, 290000, {"max_revisions": 2, "disclosure_policy": "ftc_mandatory"}),
    CreatorSeed("creator_dev_18", "Samira Patel", "finance_edu", Platform.LINKEDIN, "@samiraclearmoney", 118000, 420000, {"disclosure_policy": "ftc_and_asa", "requires_paid_media_compensation": True}),
    CreatorSeed("creator_dev_19", "Owen Gallagher", "camping", Platform.YOUTUBE, "@owensummits", 198000, 380000, {"max_exclusivity_days": 30, "prefers_async_email": True}),
    CreatorSeed("creator_dev_20", "Keiko Watanabe", "stationery", Platform.INSTAGRAM, "@keikodraws", 145000, 260000, {"requires_paid_media_compensation": True, "no_ai_likeness_training": True}),
    CreatorSeed("creator_dev_21", "Lucas Meyer", "meal_prep", Platform.TIKTOK, "@lucaspreps", 221000, 310000, {"requires_paid_media_compensation": True}),
    CreatorSeed("creator_dev_22", "Rachel Boateng", "pilates", Platform.INSTAGRAM, "@rachelcore", 153000, 330000, {"max_exclusivity_days": 30, "no_account_whitelisting": True}),
    CreatorSeed("creator_dev_23", "Eliot Navarro", "photography", Platform.YOUTUBE, "@eliotframes", 268000, 480000, {"retain_copyright": True, "no_raw_footage_free": True}),
    CreatorSeed("creator_dev_24", "Mina Rahman", "haircare", Platform.TIKTOK, "@minastrands", 191000, 270000, {"disclosure_policy": "uk_asa_mandatory", "requires_paid_media_compensation": True}),
)

# Fictional development brand pool (disjoint from showcase cast, .example domains only).
DEV_BRANDS: tuple[BrandSeed, ...] = (
    BrandSeed("brand_dev_01", "Keystone Audio", "audio_accessories", "keystoneaudio.example", "Tessa Lin", "marketing_manager", "tessa", "Victor Cho", "brand_legal", "legal"),
    BrandSeed("brand_dev_02", "Verbena Skincare", "skincare", "verbenaskin.example", "Hannah Cho", "partnerships", "hannah"),
    BrandSeed("brand_dev_03", "Alder & Oak", "home_goods", "alderoak.example", "Mark Bell", "brand_manager", "mark", "Claire Deng", "brand_legal", "legal"),
    BrandSeed("brand_dev_04", "VerveFuel Labs", "supplements", "vervefuel.example", "Nolan Perez", "growth_lead", "nolan"),
    BrandSeed("brand_dev_05", "Mireille Beauty", "cosmetics", "mireillebeauty.example", "Claire Wu", "influencer_lead", "claire"),
    BrandSeed("brand_dev_06", "Compass Luggage", "travel_gear", "compassluggage.example", "Rachel Kim", "brand_partnerships", "rachel"),
    BrandSeed("brand_dev_07", "Ember Roast Coffee", "beverage", "emberroast.example", "Ben Ortiz", "campaign_manager", "ben"),
    BrandSeed("brand_dev_08", "Crestline Outdoors", "outdoor_apparel", "crestline.example", "Leo Martin", "brand_legal", "legal"),
    BrandSeed("brand_dev_09", "Kestrel Tech", "consumer_tech", "kestreltech.example", "Nina Kapoor", "brand_director", "nina"),
    BrandSeed("brand_dev_10", "Cinder Fitness", "fitness_apparel", "cinderfit.example", "Owen Price", "partnerships", "owen"),
    BrandSeed("brand_dev_11", "Northstar Consumer", "electronics", "northstarconsumer.example", "Mia Grant", "marketing_lead", "mia", "AP Portal", "accounts_payable", "ap"),
    BrandSeed("brand_dev_12", "Terracotta Roasters", "coffee", "terracotta.example", "Tyler Vance", "former_partnerships", "tyler", "Renee Sato", "partnerships", "renee"),
    BrandSeed("brand_dev_13", "DewDrop Labs", "skincare", "dewdrop.example", "Kate Evans", "partnerships", "kate"),
    BrandSeed("brand_dev_14", "Stratos Retail", "apparel_retail", "stratosretail.example", "Evan Holt", "brand_legal", "legal"),
    BrandSeed("brand_dev_15", "Solstice Beverage", "functional_drink", "solsticebev.example", "Maya Patel", "partnerships", "maya"),
    BrandSeed("brand_dev_16", "Juniper Kitchen", "cookware", "juniperkitchen.example", "Samir Rao", "campaign_lead", "samir"),
    BrandSeed("brand_dev_17", "Peakline Apparel", "athleisure", "peakline.example", "Taylor Brooks", "brand_manager", "taylor"),
    BrandSeed("brand_dev_18", "Breezeway Sleep", "mattress_home", "breezeway.example", "Gina Rossi", "marketing_lead", "gina", "AP Desk", "accounts_payable", "ap"),
    BrandSeed("brand_dev_19", "Linden Stationery", "paper_goods", "lindenpaper.example", "Arthur Ng", "brand_manager", "arthur"),
    BrandSeed("brand_dev_20", "Quarry Outdoor", "camping_gear", "quarryoutdoor.example", "Paula Mendez", "partnerships", "paula"),
    BrandSeed("brand_dev_21", "Marigold Pantry", "grocery_snacks", "marigoldpantry.example", "Daniel Park", "brand_lead", "daniel"),
    BrandSeed("brand_dev_22", "Velvetline Hair", "haircare", "velvetline.example", "Imogen Clark", "uk_marketing", "imogen"),
    BrandSeed("brand_dev_23", "Clearpath Books", "fintech_education", "clearpath.example", "Sonia Bell", "compliance_lead", "compliance"),
    BrandSeed("brand_dev_24", "Aurelia Homeware", "decor", "aureliahome.example", "Jonah Wright", "partnerships", "jonah"),
    BrandSeed("brand_dev_25", "Meridian Optics", "camera_gear", "meridianoptics.example", "Caleb Stone", "creator_relations", "caleb"),
    BrandSeed("brand_dev_26", "Cloudburst Gear", "rainwear", "cloudburst.example", "Priya Das", "marketing_manager", "priya"),
    BrandSeed("brand_dev_27", "Driftwood Audio", "headphones", "driftwoodaudio.example", "Liam Foley", "agency_liaison", "liam"),
    BrandSeed("brand_dev_28", "Fernwood Pet", "pet_nutrition", "fernwoodpet.example", "Elena Cruz", "partnerships", "elena"),
)

# Case-insensitive consumer brands and trademarks prohibited anywhere in synthetic data.
REAL_BRAND_DENYLIST: tuple[str, ...] = (
    "Nike",
    "Gymshark",
    "Celsius",
    "SKIMS",
    "GNC",
    "Cal AI",
    "5-Hour Energy",
    "Darc Sport",
    "BetterMe",
    "Teveo",
    "Eato",
    "Alpha Lion",
    "AYBL",
    "Adidas",
    "Lululemon",
    "Alo Yoga",
    "Sephora",
    "Ulta",
    "Glossier",
    "Amazon",
    "Apple",
    "Google",
    "Coca-Cola",
    "Pepsi",
    "Red Bull",
    "Stanley",
    "Yeti",
    "Samsung",
    "Sony",
    "Netflix",
    "Spotify",
    "Disney",
    "Tesla",
    "Uber",
    "Airbnb",
    "DoorDash",
    "Starbucks",
    "Walmart",
    "Costco",
    "Patagonia",
    "The North Face",
    "Arc'teryx",
    "Hoka",
    "New Balance",
    "Puma",
    "Reebok",
    "Under Armour",
    "Fabletics",
    "Rare Beauty",
    "Fenty",
    "Drunk Elephant",
    "Tatcha",
    "CeraVe",
    "Olaplex",
    "Sol de Janeiro",
    "Liquid IV",
    "LMNT",
    "AG1",
    "Athletic Greens",
    "WHOOP",
    "Oura",
    "Peloton",
    "Nespresso",
    "Blue Bottle",
    "Dyson",
    "Bose",
    "Canon",
    "Nikon",
    "Microsoft",
    "OpenAI",
    "Anthropic",
    "Stripe",
    "PayPal",
    "Shopify",
)

# Common English words that are also major brand names: match case-sensitively in prose,
# and case-insensitively inside brand/entity name fields.
CASE_SENSITIVE_PROSE_BRANDS: tuple[str, ...] = ("Target", "Beats")

REAL_BRAND_PATTERN = re.compile(
    r"\b(?:" + "|".join(re.escape(name) for name in REAL_BRAND_DENYLIST) + r")\b",
    re.IGNORECASE,
)
CASE_SENSITIVE_BRAND_PATTERN = re.compile(
    r"\b(?:" + "|".join(re.escape(name) for name in CASE_SENSITIVE_PROSE_BRANDS) + r")\b"
)
ENTITY_REAL_BRAND_PATTERN = re.compile(
    r"\b(?:" + "|".join(re.escape(name) for name in REAL_BRAND_DENYLIST + CASE_SENSITIVE_PROSE_BRANDS) + r")\b",
    re.IGNORECASE,
)

# Strict RFC 2606 email matching; all email addresses must end with .example
EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")

# PII / credential patterns prohibited inside synthetic scenarios.
PII_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("us_phone", re.compile(r"\b(?:\+1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b")),
    ("api_key_sk", re.compile(r"\bsk-[A-Za-z0-9_-]{12,}\b")),
    ("github_pat", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("aws_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("credit_card", re.compile(r"\b(?:\d{4}[-\s]){3}\d{4}\b")),
)
