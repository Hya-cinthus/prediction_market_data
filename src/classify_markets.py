"""
Keyword-based category classifier for Polymarket markets.

Classifies markets with NULL primary_topic based on question text patterns.
Applied in order of specificity — first match wins.
"""
import logging
import sqlite3
import unicodedata
from typing import Optional

from src.db import get_conn

logger = logging.getLogger(__name__)

# (category, list of keyword phrases — any match wins; case-insensitive)
# Ordered from most specific to most general
_RULES: list[tuple[str, list[str]]] = [
    ("Crypto", [
        "bitcoin", "ethereum", "btc", "eth", "solana", "crypto",
        "blockchain", "binance", "coinbase", "defi", "altcoin",
        "dogecoin", "doge", "ripple", "xrp", "litecoin", "bnb",
        "stablecoin", "polygon", "avalanche", "chainlink", "uniswap",
        "nft", "web3", "decentralized",
        # Token launches, airdrops, crypto projects
        "airdrop", " token ", "token launch", "fdv", "market cap (fdv)",
        "polymarket", "monad ", "lighter ", "hyperliquid", "sui ", "aptos",
        "arbitrum", "optimism", "base ", "starknet", "zksync",
        "memecoin", "meme coin", "pump.fun", "dao ", "yield farming",
        "liquidity pool", "dex ", "cex ", "perpetuals", "perp ",
        "public sale", "committed to the", "perform an airdrop",
        "kaito", "berachain", "scroll ", "linea ", "blast ",
        "initia", "story protocol", "sonic ", "movement ", "fuel ",
        "layer 2", "layer2", "l2 ", "celestia", "eigenlayer",
        "restaking", "liquid staking", "lido ", "rocketpool",
        "pendle", "curve ", "aave ", "compound ", "maker ", "synthetix",
        "gmx ", "drift ", "jupiter ", "raydium", "serum", "orca ",
        "magic eden", "tensor", "blur ", "opensea",
        "tron", "cardano", "ada ", "polkadot", "dot ", "cosmos",
        "near ", "flow ", "immutable", "ronin ", "axie",
        "stable launch", "launch a token", "perform an airdrop",
        "crypto exchange", "crypto market", "crypto fund",
        "usdc", "usdt", "tether ", "stablecoin flip",
        "satoshi nakamoto", "adam back", "hal finney",
        "zcash", " zec ", "monero", " xmr ", "filecoin",
        "$djt", "djt token", "djt real",
        "gbtc ", "ibit ", "fbtc ", "spot bitcoin etf",
        "crypto structure", "crypto reserve", "bitcoin reserve",
        "sats ", "satoshis",
        "all time high", "all-time high",
        "$arb", "$sol", "$eth", "$btc", "$xrp", "$ada",
        "$avax", "$link", "$uni", "$aave", "$dot",
        "above $1 one week after launch",
        # Specific crypto projects/companies
        "microstrategy", "strategy (mstr)", "mstr ",
        "zachxbt", "zach xbt",
        "dogwifhat", "wif ", "bonk ", "pengu ", "hobbes coin",
        "will hobbes", "mnav reach",
        "dogwifhat on the sphere",
        "trump coin", "trump token", "$trump", "melania coin",
        "bitcoin strategic reserve", "us bitcoin",
        "strategic bitcoin reserve",
        # Crypto tokens: reach $Xb / listing on exchanges
        "reach $1b first", "reach $500m first",
        "be listed first on", "be listed on robinhood",
        "$mew", "shark cat", "keycat", "catcoins",
        "$eigen", "eigen transferable",
        "zama auction",
        # HYPE = Hyperliquid token
        "hype up or down",
        # CZ = Changpeng Zhao, Binance CEO
        "will cz post", "will cz tweet", "cz post ",
        "changpeng zhao",
        # Crypto token market cap ranges (common Polymarket format)
        "$safe ", "safe market cap", "safe token",
        "$maru", "$plasma", "$trump", "$virtual",
        "pre-deposit vault", "vault filled in",
        "uponly podcast",
        # Crypto-adjacent influencers / house events
        "house poker night", "biggest winner of the house",
        "biggest loser of the house",
        # Crypto exchange health/insolvency
        "bybit insolvent", "bybit solvent",
        "exchange insolvent", "exchange bankrupt",
        # Crypto community / crypto influencer matchups
        "og shoots", "mungo vs", "grimace vs", "doubleyou",
        "ansem vs", "will cz ", "cz sentenced",
        # Crypto founder / satoshi speculation
        "satoshi nakamoto is", "confirm he is satoshi",
        "jack dorsey is satoshi", "satoshi identity",
        # SBF / FTX follow-on
        "sbf launch", "will sbf", "sam bankman-fried",
        # Caroline Ellison / FTX sentencing
        "caroline ellison", "ellison not sentenced",
        # USD0++ stablecoin
        "usd0++", "usd0 stabilize",
        # Pepe ETF
        "pepe etf",
        # Crypto bull run markets
        "bull run: september", "bull run: october", "bull run: november",
        "bull run: december", "bull run: january", "bull run: february",
        # Native Markets token
        "native markets win", "usdh ticker",
        # Roaring Kitty (with space - Keith Gill / GameStop)
        "roaring kitty",
        # GameStop / meme stocks
        "$gme", "gamestop", "gme shares",
        "robinhood allow buying of $gme", "buying of $gme",
        # Chainlink (LINK token)
        "will link be above", "link be above $", "link above $",
        # Up Only podcast (different spacing from "uponly")
        "up only podcast",
        # Bitcoin opcodes
        "op_ctv", "op_cat", "bitcoin opcode",
        # NFT collections
        "milady flip", "milady vs", "bayc ", "bored ape",
        "siqi chen", "$zero losses",
        # BitBoy / crypto influencers
        "bitboy convicted", "bitboy",
        # Roaring Kitty / Keith Gill (space variant)
        "roaring kitty tweets", "roaring kitty",
        # Interpol / CZ Binance
        "interpol issue a red notice for cz", "red notice for cz",
        # Celsius founder (crypto bankruptcy)
        "celsius founder", "celsius network",
        # EIP-4844 (Ethereum upgrade)
        "eip-4844",
        # Hayden Davis (crypto)
        "hayden davis in jail",
        # Adam Neumann / WeWork
        "adam neumann",
        # World Network / Worldcoin
        "humans verified on world network", "world network",
        # Bybit withdrawals / insolvency
        "bybit withdrawals", "bybit halt",
        # USD0 depeg / stablecoin events
        "usd0 depeg", "usde depeg", "usde be below",
        # YFI / Yearn Finance
        "yfi total supply", "yearn finance", " yfi ",
        # Ledger hardware wallet exploits
        "ledger leak", "ledger exploit", "ledger hack",
        # Ethena (ENA token)
        "will ena hit", "ena hit $", "ena above $",
        # MEXC / OX.FUN exchange insolvency
        "mexc become insolvent", "mexc insolvent", "ox.fun insolvent",
        # Poloniex hack / hacker
        "poloniex hacker", "poloniex hack", "poloniex return",
        # Euler Finance hack
        "euler hack", "euler finance", "euler victims",
        # Craig Wright / Satoshi
        "craig wright proven", "craig wright is satoshi", "craig wright",
        # Mark Cuban crypto
        "mark cuban launch a coin", "cuban launch a coin",
        # Ansem (crypto influencer / criminal)
        "ansem criminal", "ansem vs", "ansem charged",
        # ARB / Arbitrum token price
        "arb above $", "arb below $",
        # Bitcoin reserves / strategy
        "mstr above", "microstrategy above",
        # Crypto exchange insolvency generics
        "exchange halt", "halt withdrawals",
        # Binance SAFU events
        "safu fund",
        # GHO (Aave stablecoin)
        "gho depeg",
        # Huobi insolvency
        "huobi insolvent", "huobi become insolvent",
        # GCR (crypto influencer)
        "will gcr tweet", "gcr tweet again",
        # Hayden Davis (crypto)
        "hayden davis confirmed behind",
        # Do Kwon (Terra/Luna founder) sentencing
        "do kwon be sentenced", "do kwon sentenced",
        # WLD token (Worldcoin)
        "will wld hit", "wld hit $",
        # UNI token (Uniswap)
        "will uni reach",
        # Milady outperform BAYC
        "milady outperform bayc",
        # USDS / PYUSD depeg
        "usds depeg", "pyusd depeg",
        # JTO token
        "$jto above",
        # Huobi
        "huobi insolvent", "huobi become insolvent",
        # CZ tweet (4 in CZ's next tweet)
        "4 in cz's next tweet",
        # Curve founder liquidated
        "curve's founder get liquidated", "curve founder get liquidated",
        # Another coin listed on Robinhood
        "another coin be the next listed on robinhood",
        "will another coin be the next listed",
        # Saudi Arabia oil production
        "saudi arabia boost oil production",
        # Poloniex / crypto hacks
        # already have "poloniex hacker"
        # Another crypto specific patterns
        "sol hits $200", "will sol hit",
        # USR depeg
        "usr depeg",
        # PSYOP token market cap
        "psyop market cap", "$psyop",
        # Sam Trabucco (FTX co-CEO)
        "sam trabucco criminal charges", "sam trabucco",
        # ENA hit $2 (Ethena)
        "will ena hit $",
        # Jaan Tallinn / SBF bail
        "jaan tallinn bail out sbf", "jaan tallinn",
        "kevin o'leary bail out sbf", "did kevin o'leary bail",
        "dustin moskovitz bail out sbf",
        "justin sun bail out sbf",
        # David Portnoy coin
        "david portnoy launch a coin",
        # Hyperunit (crypto startup backed by Paradigm)
        "hyperunit backed by paradigm", "hyperunit",
        # Gen Z Quant (crypto meme-coin kid)
        "gen z quant",
        # Do Kwon extradition
        "do kwon extradited", "do kwon be extradited",
        # Portnoy crypto
        "portnoy launch $greed", "$greed3",
        # SPX6900 (meme coin)
        "spx6900",
        # Fartcoin
        "fartcoin",
        # Nexo
        "nexo become insolvent", "nexo insolvent",
        # KuCoin insolvent
        "kucoin insolvent",
        # Grayscale vs SEC (crypto)
        "grayscale win v. sec",
        # RWA (Real World Assets)
        "rwa hit", "rwas hit",
        # $FRIEND listing
        "$friend major exchange", "friend major exchange",
        # PSYOP / crypto token
        "$psyop market cap", "psyop market cap",
        # USD1 stablecoin
        "usd1 depeg",
        # pumpdotfun
        "pumpdotfun",
        # Another coin listed on Robinhood (variant)
        "another coin be the next coin listed on robinhood",
        # Retardio (memecoin)
        "retardio listed", "retardio major exchange", "retardio", "adin ross put on the retardio",
        "phantom post \"retardio\"", "phantom post",
        # WLFI (World Liberty Financial)
        "wlfi above $0.", "wlfi above",
        # Portal price (Portal token / crypto)
        "portal price above", "portal price beneath", "portal price between",
        "portal price",
        # Coins launched in 2026
        "coins launched in 2026 end the year in the top",
        "a coin launched in 2026 end the year in the top",
        "will a coin launched in 2026", "will over",
        # L1 fundraise (Layer 1 blockchain)
        "another l1 fundraise announced",
        "l1 fundraise",
        # TON back online (Telegram crypto)
        "ton back online",
        # GALA hacker
        "gala hacker returns", "gala hacker",
        # KyberSwap hacker
        "kyberswap hacker", "will the kyberswap hacker",
        "kyberswap exploiter",
        # SLERF criminal charges (crypto)
        "slerf criminal charges",
        # fomo.family acquisition
        "fomo.family be acquired",
        # United Stables
        "united stables hit $3b",
        # Case price (crypto token)
        "case be above $",
        # Another Bonkler (NFT)
        "another bonkler be minted",
        # Nakamigos / Valhalla NFT
        "nakamigos or valhalla",
        # MATIC price
        "will the price of $matic", "price of $matic",
        # remilio flip MAYC (NFT)
        "remilio flip mayc",
        # Coingecko
        "coingecko be acquired",
        # WLFI (World Liberty Financial - Trump crypto)
        "wlfi above $0.20",
        # @Cobratate burn his $TOPG
        "will @cobratate burn his",
        # SBF tweet
        "first letter in sbf's next tweet",
        # Fantasy Top Hero arrest
        "fantasy top hero arrested",
        # SLERF
        "slerf criminal charges",
        # David Portnoy girlfriend
        "david portnoy's next gf be over",
        # Centel (crypto exchange?)
        "centel back by friday",
        # Genesis bankruptcy
        "will genesis announce it is filing for bankruptcy",
        "genesis announce it is filing for bankruptcy",
        # Stable ICO
        "stable announce an ico",
    ]),
    ("Sports-NFL", [
        "super bowl", "nfl", "quarterback", " touchdown", "chiefs",
        "eagles", "patriots", "cowboys", "packers", "49ers", "ravens",
        "bills", "broncos", "dolphins", "jets", "giants", "bears",
        "raiders", "chargers", "seahawks", "rams ", "titans", "saints",
        "falcons", "panthers", "vikings", "lions ", "buccaneers",
        "steelers", "bengals", "browns", "texans", "colts", "jaguars",
        "commanders", "fantasy flex player", "fantasy football", "top fantasy",
        # College football team names (common matchup format)
        "commodores", "cornhuskers", "longhorns", "clemson", "ole miss",
        "gonzaga", "ncaaf", "aggies", "cougars vs", "sooners",
        "alabama vs", "vs. alabama", "oklahoma vs", "vs. oklahoma",
        "oregon vs", "vs. oregon", "georgia vs", "vs. georgia",
        "ohio state vs", "vs. ohio state",
        "texas a&m", "ucf vs", "vs. ucf", "florida vs", "vs. florida",
        "utah state vs", "washington state vs",
        "central michigan", "buffalo vs", "michigan vs", "vs. michigan",
        "new mexico vs", "missouri vs", "vanderbilt vs",
        "southern miss", "texas state vs", "vs. texas state",
        "california vs", "vs. california", "vs. hawaii", "hawaii vs",
        "tennessee volunteers", "georgia tech vs", "vs. duke", "duke vs",
        "louisville vs", "vs. louisville",
        "florida international", "old dominion vs", "usc vs", "vs. usc",
        "delaware fightin", "western kentucky vs", "virginia tech vs",
        "louisiana-lafayette", "tcu horned frogs",
        # More college football teams (missing ones)
        "wyoming vs", "vs. wyoming", "fresno state",
        "arizona state vs", "vs. arizona state",
        "arizona vs", "vs. arizona", "smu ", "smu vs", "vs. smu",
        "the rams", "los angeles rams",
        "auburn vs", "vs. auburn", "wake forest vs", "vs. wake forest",
        "mississippi state", "arkansas vs", "vs. arkansas",
        "east carolina", "pittsburgh vs", "vs. pittsburgh",
        "tulsa vs", "vs. tulsa", "james madison vs",
        "marshall vs", "vs. marshall", "notre dame vs", "vs. notre dame",
        "penn state vs", "vs. penn state", "byu vs", "vs. byu",
        "lsu vs", "vs. lsu", "houston vs", "vs. houston",
        "utah vs", "vs. utah",
        "iowa state vs", "vs. iowa state",
        "san jose state", "san diego state",
        "florida atlantic", "appalachian state",
        "college football playoff",
        "will indiana make", "will iowa state",
        "utep vs", "kennesaw state",
        "missouri state vs", "new mexico state",
        "arkansas state vs", "south alabama vs",
        "florida state vs", "vs. florida state",
        # NFL Draft
        "nfl draft", "draft pick", "go undrafted", "be drafted in",
        "shedeur sanders", "travis hunter", "cam ward",
        "will be selected", "selected in the",
        # NFL player props
        "rushing/receiving td", "passing yards", "rushing yards",
        "receiving yards", "fantasy points in week",
        # Heisman Trophy
        "heisman trophy", "win the heisman",
        # College football generic
        "college football:",
        # NFL player retirements / news
        "aaron rodgers retire", "aaron rodgers play",
        "odell beckham", "odell beckham jr",
        # College football specific matchup formats
        "georgia beat alabama", "will georgia beat", "beat alabama",
        "undefeated 15-0", "undefeated 14-0", "undefeated 13-0",
        # Kevin Stefanski / Mike Tomlin (NFL coaches)
        "kevin stefanski", "mike tomlin",
        # Scorigami (unique NFL score)
        "scorigami",
        # Joe Burrow (NFL QB)
        "joe burrow",
        # Delta flight crash
        "crashed delta flight", "delta flight crash",
        # College football (team-level without vs.)
        "oklahoma state beat", "will oklahoma state",
        "ohio state win by", "will ohio state win",
        "lsu beat florida", "will lsu beat",
        "alabama beat tennessee", "will alabama beat",
        "will texas beat", "will oregon beat",
        # NFL player arrests / suspensions
        "stefon diggs arrested", "stefon diggs suspended", "stefon diggs",
        "deshaun watson suspended",
        # NFL player retirements
        "travis kelce retire", "will travis kelce",
        "tua tagovailoa retire", "tua retire",
        # NFL player trades
        "brandon aiyuk be traded", "davante adams be traded",
        "deebo samuel be traded", "deebo samuel not traded",
        # NFL head coach firings
        "mike mcdaniel be fired", "will mike mcdaniel",
        "pete carroll be fired", "will pete carroll",
        "jim harbaugh be fired", "will jim harbaugh",
        "john harbaugh be fired", "will john harbaugh",
        "mike kafka be fired", "will mike kafka",
        "sean payton be fired", "will sean payton", "next coach fired",
        "nick sirianni be fired", "will nick sirianni",
        "mike mccoy be fired", "will mike mccoy",
        # Belichick coaching career
        "belichick next unc", "will belichick",
        "kenny dillingham",
        # College football matchups (Iowa/Ohio State style)
        "iowa beat iowa state", "iowa beat iowa",
        "will iowa beat", "will south carolina beat missouri",
        "will nebraska beat colorado", "will nebraska beat illinois",
        "will ohio st. beat", "will byu beat",
        "will tennessee beat oklahoma", "will usc beat michigan",
        "will colorado beat utah", "will michigan beat",
        # NFL player rushers
        "saquon barkley rush", "will saquon",
        # NFL props
        "big game - winning conference",
        # Saquon Barkley (without qualifier)
        "saquon",
        # More college football matchups
        "will miami beat virginia tech", "miami beat virginia tech",
        "will ohio state beat penn state", "ohio state beat penn state",
        "will lsu win by", "lsu win by",
        "will notre dame beat indiana", "notre dame beat indiana by",
        "will ohio state beat tennessee", "ohio state beat tennessee",
        "will penn st. beat illinois",
        "will uconn beats purdue",
        "will unlv beat syracuse", "unlv beat syracuse",
        "will kansas st. beat colorado",
        # Kalen DeBoer
        "kalen deboer",
        # Tyreek Hill
        "tyreek hill sue the cops",
        # 2026 Big Game (Super Bowl viewership)
        "will the 2026 big game be the most viewed",
        "2026 big game be the most viewed",
        # Jordan Love IR
        "jordan love placed on ir", "will jordan love be placed",
        # Total Over/Under sports (generic football/sports)
        "total over/under 48.5",
        # Georgia win (college football context)
        "will georgia win?",
        # Philip Rivers (former NFL QB)
        "will philip rivers play",
        # Christian McCaffrey (RB)
        "will christian mccaffrey play",
        # CeeDee Lamb
        "will ceedee lamb be traded", "ceedee lamb",
        # Ashton Jeanty draft
        "will ashton jeanty get drafted",
        "ashton jeanty get drafted",
        # More college matchups
        "will ohio state beat notre dame", "ohio state beat notre dame",
        "will usc beat maryland", "usc beat maryland",
        "will miami beat california", "miami beat california",
        "will utah beat arizona state", "utah beat arizona state",
        "will utah beat arizona", "utah beat arizona",
        "will indiana beat washington", "indiana beat washington",
        "will ucf beat colorado", "ucf beat colorado",
        "will army beat air force", "army beat air force by",
        "will army beat", "will air force beat",
        "will duke beat florida state", "duke beat florida state",
        "will washington beat washington state",
        "will baylor beat byu", "baylor beat byu",
        "will northwestern beat duke", "northwestern beat duke",
        "will texas tech beat iowa state",
        "will tennessee beat florida", "tennessee beat florida",
        "will boise state beat unlv",
        "cfp favorites parlay",
        "will kyle whittingham",
        # Jordan Love (already in Geopolitics? No - should be NFL)
        "jordan love placed on ir", "jordan love",
        # Michigan Football head coach candidates (many markets!)
        "university of michigan football team", "permanent head coach of the university of michigan",
        # Ja'Marr Chase
        "ja'marr chase play", "ja marr chase",
        # Michigan + Minnesota combine (CFB)
        "michigan and minnesota combine",
        # Breece Hall
        "breece hall",
        # AJ Brown trade
        "aj brown be traded", "a.j. brown be traded",
        # Manny Diaz (Michigan Football)
        "manny diaz be the next permanent", "manny diaz",
        # Lance Leipold
        "lance leipold be the next permanent",
        # Jon Gruden
        "jon gruden be the next permanent",
        # Brian Daboll
        "brian daboll be the next permanent",
        # Marcus Freeman
        "marcus freeman be the next permanent",
        # Jesse Minter
        "jesse minter be the next permanent",
        # Joe Brady
        "joe brady be the next permanent",
        # Fred Fleitz (NSA nominee)
        # Actually, Fred Fleitz is Politics-US, not Sports. But adding here would be wrong.
        # Maryland vs Northwestern (CFB or CBB?)
        "will maryland beat northwestern", "maryland beat northwestern",
        # Dave Canales (Panthers coach)
        "dave canales get fired", "dave canales",
        # AJ Brown
        "aj brown be traded", "a.j. brown be traded",
        # Brian Daboll (Giants coach)
        "brian daboll get fired", "brian daboll",
        # Drew Allar (QB draft)
        "drew allar declare for the draft", "drew allar",
        # Alvin Kamara trade
        "alvin kamara be traded", "alvin kamara",
        # UCF beat BYU
        "will ucf beat byu", "ucf beat byu",
        # Penn State beat Wisconsin
        "will penn state beat wisconsin", "penn state beat wisconsin",
        # College football conference titles (football context)
        "win the 2026 big 12", "win the 2026 big ten", "win the 2026 sec",
        "win the 2026 acc",
        "win the 2025 big 12", "win the 2025 big ten", "win the 2025 sec",
        "win the 2025 acc",
        # Bowl games (college football)
        "reliaquest bowl", "sun bowl", "citrus bowl", "music city bowl",
        "texas bowl", "fiesta bowl", "peach bowl", "cotton bowl",
        "rose bowl", "orange bowl", "sugar bowl", "alamo bowl",
        "liberty bowl", "pinstripe bowl", "gasparilla bowl",
        "la bowl", "holiday bowl", "las vegas bowl",
        "armed forces bowl", "bahamas bowl", "camellia bowl",
        # "Combine for X or more points" (exclusively college football format on Polymarket)
        "combine for",
        # More college football matchups
        "will iowa st. beat west virginia", "iowa st. beat west virginia",
        "will alabama beat south carolina", "alabama beat south carolina",
        "will alabama beat vanderbilt", "alabama beat vanderbilt",
        "will texas tech beat arizona", "texas tech beat arizona",
        "will arizona beat west virginia", "arizona beat west virginia",
        "will arizona state beat kansas", "arizona state beat kansas",
        "will kansas state beat houston", "kansas state beat houston",
        "will kansas state beat west virginia", "kansas state beat west virginia",
        "will georgia beat alabama", "georgia beat alabama",
        "will tennessee beat georgia", "tennessee beat georgia",
        "will uconn beat purdue", "uconn beat purdue",
        "will louisville beat washington", "louisville beat washington",
        "will pitt beat toledo", "pitt beat toledo",
        "will nc state beat ecu", "nc state beat ecu",
        "will georgia tech beat nc state", "georgia tech beat nc state",
        "will georgia tech beat vanderbilt", "georgia tech beat vanderbilt",
        "will sc beat illinois", "south carolina beat illinois",
        "will clemson beat", "clemson beat",
        "will nc state beat", "nc state beat",
        # QBs drafted (NFL Draft)
        "qbs drafted in 1st round", "qbs drafted in the 1st",
        "4 qbs drafted", "5 qbs drafted", "6+ qbs drafted",
        # More college football matchups (remaining NULL markets)
        "will ohio state beat iowa", "ohio state beat iowa",
        "will ohio state beat nebraska", "ohio state beat nebraska",
        "will ohio state beat northwestern", "ohio state beat northwestern",
        "will ohio state beat oregon", "ohio state beat oregon",
        "will illinois beat purdue", "illinois beat purdue",
        "will baylor beat tcu", "baylor beat tcu",
        "will missouri beat auburn", "missouri beat auburn",
        "will missouri beat iowa", "missouri beat iowa",
        "will missouri beat umass", "missouri beat umass",
        "will nebraska beat boston college", "nebraska beat boston college",
        "will arizona st. beat texas st.", "arizona st. beat texas st.",
        "will arizona beat colorado", "arizona beat colorado",
        "will pittsburgh beat syracuse", "pittsburgh beat syracuse",
        "will usc beat utah state", "usc beat utah state",
        "will usc beat minnesota", "usc beat minnesota",
        "will usc beat washington", "usc beat washington",
        "will usc beat wisconsin", "usc beat wisconsin",
        "will virginia tech beat boston college", "virginia tech beat boston college",
        "will washington st. beat fresno st.", "washington st. beat fresno st.",
        "will louisville beat boston college", "louisville beat boston college",
        "will indiana beat northwestern", "indiana beat northwestern",
        "will navy beat air force", "navy beat air force",
        "will jmu beat western kentucky", "jmu beat western kentucky",
        "will boise st. beat hawaii", "boise st. beat hawaii",
        "will tcubeatTexas tech", "will tcu beat texas tech", "tcu beat texas tech",
        # NFL/college football - score-only markets (margin of victory)
        "win by 2 or more points", "win by 3 or more points",
        "win by 4 or more points", "win by 6 or more points",
        "win by 7 or more points", "win by 8 or more points",
        "win by 9 or more points", "win by 10 or more points",
        "win by 12 or more points", "win by 14 or more points",
        "win by 19 or more points", "win by 21 or more points",
        "win by 22 or more points", "win by 26 or more points",
        "win by 28 or more points", "win by 29 or more points",
        # Draft picks
        "will jaxson dart get drafted", "jaxson dart get drafted",
        "will jaxson dart play week", "jaxson dart play week",
        "will jaxson dart start before week",
        "will j.j. mccarthy be a top 5 pick",
        "will shilo sanders get drafted", "shilo sanders get drafted",
        "will shilo sanders play in week",
        "will isaiah bond get drafted", "isaiah bond get drafted",
        "will jeremiyah love go top 10",
        "will jalen carter be traded", "jalen carter be traded",
        "will kyren lacy get drafted", "kyren lacy get drafted",
        # NFL player TD props
        "will derrick henry score the first td", "derrick henry score the first td",
        "will patrick mahomes score the first td",
        "will carson steele score the first td",
        "will isaiah likely score the first td",
        "will isiah pacheco score the first td",
        "will juju smith-schuster score the first td",
        "will justice hill score the first td",
        "will mark andrews score the first td",
        "will mecole hardman score the first td",
        "will nelson agholor score the first td",
        "will rashee rice score the first td",
        "will rashod bateman score the first td",
        "will skyy moore score the first td",
        "will xavier worthy score the first td",
        "will zay flowers score the first td",
        "will amon ra st brown score a td",
        # NFL passing/receiving props
        "will patrick mahomes throw for over",
        "will tua tagovailoa throw an interception",
        "will kirk cousins throw an interception",
        "will goff or love throw the first interception",
        # NFL trade/status markets
        "will quinnen williams not be traded", "quinnen williams not be traded",
        "will quinnen williams be traded to another team",
        "will davante adams or josh jacobs be traded",
        "will cooper kupp be traded", "cooper kupp be traded",
        "will mike evans be traded", "mike evans be traded",
        "will de'von achane be traded", "de'von achane be traded",
        "will travis etienne be traded",
        "will trey hendrickson be traded", "trey hendrickson be traded",
        "will george pickens be traded",
        "will brian thomas jr. be traded",
        "will alec pierce be traded",
        "will joe milton traded",
        "will joe milton not be traded",
        "will another team sign kirk cousins",
        "will chris olave be traded",
        "will jaylen waddle be traded",
        # College football - conference finish
        "will colorado beat byu", "colorado beat byu",
        "will kentucky win by", "kentucky win by",
        "will kansas win by", "kansas win by",
        "will texas win by", "texas win by",
        "will tennessee win by", "tennessee win by",
        "will iowa win by", "iowa win by",
        "will unlv beat cal", "unlv beat cal",
        "will northwestern win by",
        "will oklahoma beat auburn", "oklahoma beat auburn",
        # College football - team-only results
        "will miami beat duke", "miami beat duke",
        "will miami beat florida state",
        "will miami beat iowa state",
        # NFL coaching
        "will belichick out by end of 2025 college football",
        "bill belichick and jordon hudson breakup",
        "bill belichick engaged",
        "belichick out by end of 2025",
        # NFL conference draft picks
        "will the acc have the most first round",
        "will the big 12 have the most first round",
        "will the big ten have the most first round",
        "will the sec have the most first round",
        "will another conference have the most first round",
        "have the most first round players drafted",
        # Week X NFL questions
        "will jonathan taylor to play this week",
        "jonathan taylor to play this week",
        "will isaac guerendo play week",
        "will jaxson dart play week 1",
        "will every team score a td on thanksgiving",
        "will there be a score in the last 2 minutes",
        "which team will be penalized for more yards",
        "which team will enter the opposing team's red zone first",
        "will either team kick a 55+ yard field goal",
        # QB Scramble Parlay / specific NFL prop combos
        "qb scramble parlay", "wildcard weekend favorites parlay",
        "red parlay",
        # NFL/College football - 3 or fewer QBs
        "3 or fewer qbs drafted", "a top 5 pick be traded",
        "will a top 5 pick be traded",
        # Jordan Love / Aaron Rodgers
        "will a rookie qb win during wildcard",
        # NFL Score totals (not soccer)
        "44 or more combined points",
        # NFL / College football coaches fired
        "be the first coach fired", "be the second coach fired",
        "another coach be the first coach fired",
        "dennis allen", "doug pederson", "zac taylor",
        "matt lafleur", "jonathan gannon", "brian callahan",
        "mike macdonald", "raheem morris", "robert saleh",
        "jerrod mayo", "antonio pierce",
        "mike mccarthy be the first coach",
        # NFL player trades / moves
        "quinn ewers declare for the draft", "quinn ewers",
        "cooper kupp get traded", "cooper kupp not be traded",
        "jaylen waddle not be traded", "jaylen waddle",
        "joe milton traded", "joe milton",
        "trey hendrickson not be traded", "trey hendrickson",
        "brian thomas jr. not be traded", "brian thomas jr",
        "chris olave not be traded", "chris olave",
        "ashton jeanty",
        "caleb williams be drafted by another team",
        "will another team draft j.j. mccarthy",
        "will another team draft ashton jeanty",
        "will another team draft jaxson dart",
        "2+ dl's drafted in the first 5 picks",
        # College football specific matchups
        "will minnesota beat illinois", "minnesota beat illinois",
        "will arizona beat texas tech", "arizona beat texas tech",
        "will colorado beat cincinnati", "colorado beat cincinnati",
        "will penn state beat boise state", "penn state beat boise state",
        "will bowling green beat arkansas state",
        "will texas tech beat arkansas", "texas tech beat arkansas",
        "will syracuse beat washington state", "syracuse beat washington state",
        # Kyle Murray, Tua Tagovailoa trades
        "will kyler murray be traded", "kyler murray be traded",
        "tua tagovailoa traded by next season",
        # Kevin O'Connell (Vikings HC)
        "kevin o'connell",
        # NFL Draft - Ward, Hunter, Abdul Carter
        "ward, hunter, and abdul carter", "abdul carter",
    ]),
    ("Sports-NBA", [
        "nba", "nba finals", "celtics", "lakers", "warriors", "heat ",
        "bulls ", "knicks", "nets", "76ers", "suns", "nuggets",
        "bucks", "maverick", "clippers", "blazers", "jazz ", "rockets",
        "thunder", "pelicans", "wizards", "magic ", "hornets", "hawks",
        "grizzlies", "spurs ", "kings ", "cavaliers", "raptors", " pacers",
        "pistons", "timberwolves", "trailblazers", "basketball champion",
        " heat vs", "vs. pacers", "miami vs. indiana", "indiana vs. miami",
        "caitlin clark", "wnba", "angel reese", "basketball",
        "lebron", "steph curry", "stephen curry", "giannis", "luka doncic",
        "jayson tatum", "nikola jokic", "joel embiid", "kevin durant",
        "fantasy basketball",
        # WNBA team matchups
        "sky vs", "aces vs", "fever vs",
        "dream vs", "sun vs", "wings vs", "sparks vs",
        "mystics vs", "lynx vs", "storm vs",
        "mercury vs",
        "vs. aces", "vs. fever", "vs. sun", "vs. dream",
        "vs. wings", "vs. sparks", "vs. mystics", "vs. lynx",
        "vs. sky", "vs. storm", "vs. mercury",
        # NBA player names
        "ja morant", "morant ", "anthony davis", "zion ",
        "devin booker", "lamelo ", "donovan mitchell",
        "bam adebayo", "tyrese haliburton", "darius garland",
        "trae young", "zach lavine", "pascal siakam",
        # Player prop formats
        ": assists o/u", ": points o/u", ": rebounds o/u",
        ": steals o/u", ": blocks o/u", "player props",
        # College basketball
        "ncaa", "march madness", "final four", "ncaa tournament",
        "horned frogs", "blue devils", "tar heels", "wildcats", "jayhawks",
        "hoosiers", "boilermakers", "buckeyes", "wolverines", "spartans",
        "duke blue devils", "tcu horned frogs",
        # More college basketball team names
        "red storm vs", "bonnies vs", "duquesne", "iona gaels",
        "akron vs", "ohio vs", "kent state", "miami (oh)",
        "navy vs", "army vs",
        "tulane vs", "louisiana tech",
        "troy vs", "jacksonville state",
        "rutgers", "terrapins", "iowa vs", "tennessee vs",
        "illinois vs", "north carolina vs", "syracuse vs",
        "iowa state cyclones", "michigan state vs",
        "st. bonaventure", "st. john's",
        "nicholls", "privateers vs",
        # General basketball props
        "assists over", ": assists over", "points over", ": rebounds over",
        "assists o/u", "points o/u",
        "ucla vs", "vs. ucla",
        # More college basketball team names (for unclassified matchups)
        "northeastern huskies", "hofstra pride", "hofstra vs",
        "coastal carolina", "chanticleers",
        "connecticut huskies vs", "connecticut vs. providence",
        "drexel dragons", "stony brook", "seawolves",
        "william & mary", "james madison", "george mason",
        "towson tigers", "towson vs", "drexel vs",
        "wright state", "youngstown st", "youngstown state",
        "bellarmine", "austin peay", "governors vs",
        "florida gulf coast", "fgcu", "northern colorado",
        "southern utah vs", "cal poly vs",
        "long island university",
        "queens vs", "umes vs", "njit vs",
        "winthrop vs", "presbyterian vs",
        "wofford vs", "samford vs", "mercer vs",
        "north florida", "unc asheville",
        "high point vs", "radford vs",
        # More short-format college basketball (no university prefix)
        "virginia vs. missouri", "virginia vs. ",
        "boise state vs", "colorado state vs",
        "bowling vs", "umass vs", "unlv runnin",
        "connecticut vs. army",
        "memphis vs. rice", "memphis vs. south",
        "texas vs. kentucky", "texas vs. ",
        "davidson vs", "colgate vs", "bucknell vs",
        "lehigh vs", "holy cross vs",
        # More college basketball team names (Patriot League, CAA, etc.)
        "holy cross crusaders", "crusaders vs.",
        "binghamton bearcats", "albany great danes",
        "njit highlanders", "bryant bulldogs",
        "lafayette leopards", "illinois state redbirds",
        "indiana state sycamores", "southern illinois salukis",
        "army black knights",
        "bucknell bison",
        "north dakota state bison",
        "denver pioneers",
        "west virginia mountaineers",
        "samford bulldogs", "furman paladins", "furman vs",
        "yale bulldogs", "cornell big red", "cornell vs",
        "patriot league",
        # WCC / Big South college basketball
        "loyola chicago ramblers", "loyola chicago vs",
        "canisius golden griffins", "canisius vs",
        "mount st. mary's mountaineers", "mount st. mary's vs",
        "uc riverside highlanders", "uc riverside vs",
        "marist red foxes", "marist vs",
        "san francisco dons", "san francisco vs",
        "san diego toreros", "san diego vs",
        "california-san diego tritons",
        # Pacific coast league (conference)
        "cal state fullerton", "cal state northridge",
        "long beach state",
        # NBA player trades
        "keon ellis", "be traded this season",
        # NBA player trades / signings
        "jimmy butler get traded", "will jimmy butler",
        "will bronny james", "bronny james be drafted",
        "josh giddey contract", "will josh giddey",
        # March Madness
        "will a #1 seed lose in the sweet 16",
        "will kansas beat unlv",
        "will uconn beat", "uconn beats purdue",
        # Kyrie Irving
        "kyrie irving opt in", "kyrie irving",
        # Shai Gilgeous-Alexander (SGA)
        "sga ", "shai gilgeous-alexander", "gilgeous-alexander",
        # Simone Biles
        "simone biles",
        # Ace Bailey (NBA trade)
        "ace bailey traded", "ace bailey",
        # SGA and other player-specific markets
        "porzingis return",
        # More college basketball
        "will kansas state beat kansas", "kansas state beat kansas",
        "will utah beat tcu", "utah beat tcu",
        "will penn state beat purdue", "penn state beat purdue",
        "will oklahoma beat auburn", "oklahoma beat auburn",
        "will unlv beat oregon state", "unlv beat oregon state",
        "will kansas st. beat arizona",
        # Nick Walker / Mr. Olympia (bodybuilding)
        "nick walker win mr. olympia", "nick walker win mr olympia",
        "mr. olympia", "mr olympia",
        # Victor Wembanyama (NBA superstar)
        "wembanyama", "victor wembanyama",
        # More college basketball matchups
        "will duke beat florida state", "duke beat florida state",
        "will northwestern beat duke", "northwestern beat duke",
        "will baylor beat byu",
        "will usc beat maryland",
        "will miami beat california",
        "will indiana beat washington",
        "will ucf beat colorado",
        # March Madness rounds
        "sweet sixteen", "sweet 16?", "advance to the sweet",
        "the elite eight", "advance to the elite eight", "elite eight?",
        "advance to the final four",
        # College basketball vs formats
        "will utah beat arizona state",
        "will texas tech beat iowa state",
        # Bronny by activity (not just name)
        "bronny score", "bronny james score",
        # More college basketball
        "will tcu beat houston", "tcu beat houston",
        "will duke beat unc", "duke beat unc",
        "will indiana beat nebraska", "indiana beat nebraska",
        "will penn st. beat usc", "penn st. beat usc",
        "will louisville beat smu", "louisville beat smu",
        "will ohio state and oregon combine", "ohio state and oregon combine",
        # EuroLeague / EuroBasket (European basketball)
        "euroleague", "eurobasket", "eurobasket mvp",
        "tech mahindra global chess league",
        # Big East title (basketball conference)
        "win the 2026 big east", "win the 2025 big east",
        "win the 2025-2026 big east", "win the 2025-26 big east",
        # ESPYS award for best athlete
        "espys award for best athlete",
        # Auburn women's basketball
        "auburn (women's) win the",
        # More college basketball matchups
        "will arizona beat houston", "arizona beat houston",
        "will florida beat auburn", "florida beat auburn",
        "will south carolina beat", "south carolina beat uconn",
        "will florida win by", "florida win by",
        "will cooper flagg score", "cooper flagg score",
        "will johni broome score", "johni broome score",
        "will walter clayton score", "walter clayton score",
        "will duke win by", "duke win by",
        # Haliburton / Pacers prop
        "pacers win and haliburton",
        # NBA Conference Finals MVP markets (high volume)
        "western conference finals mvp", "eastern conference finals mvp",
        "conference finals mvp",
        "win western conference finals mvp", "win eastern conference finals mvp",
        # NBA player trade/move markets (remaining)
        "will cam thomas join a new team", "cam thomas join a new team",
        "will chris paul join a new team", "chris paul join a new team",
        "will damian lillard traded", "damian lillard traded",
        "will domantas sabonis join", "domantas sabonis join",
        "will julius randle join a new team", "julius randle join a new team",
        "will dennis schroder get traded",
        "will kris middleton get traded",
        "will bradley beal get traded",
        "will mitchell robinson get traded",
        "will lonzo ball get traded", "lonzo ball get traded",
        "will jaylen brown join a new team",
        "will demar derozan join a new team",
        "will chris paul not sign", "chris paul not sign",
        "will any other team be jaylen brown's next team",
        # NBA player props
        "will luka get a triple double", "luka get a triple double",
        "will luka record a triple double",
        "will draymond green be suspended", "draymond green be suspended",
        "will draymond get a technical",
        "will mike breen say", "mike breen say \"bang\"",
        "will bronny make a 3 in his next game",
        # NBA specific
        "will terry rozier suspended",
        # Major League Pickleball
        "major league pickleball", "pickleball finals",
        "pickleball team make the", "pickleball team win the",
        "brooklyn pickleball", "columbus sliders", "dallas flash",
        "los angeles mad drops", "miami pickleball club",
        "new jersey 5s", "orlando squeeze", "st. louis shock",
        "texas ranchers", "utah black diamonds",
        # College basketball matchups (remaining)
        "will uconn win by 6+ points",
        "will florida win by 2+ points",
        "will duke win by 6+ points",
        "will arizona beat houston", "arizona beat houston",
        "will florida win by", "will baylor beat tcu",
        # NBA player moves
        "lonzo ball stay with the chicago bulls",
        "will tony snell be signed",
        "will chris paul sign with or be traded to the sacramento kings",
        "will de'aaron fox get traded", "de'aaron fox get traded",
        "de'aaron fox stay with the sacramento kings",
        "de'aaron fox get traded to the san antonio spurs",
        "de'aaron fox get traded to another team",
        # College basketball player transfers
        "will pj haggerty transfer to nc state",
        "will walter clayton jr. score",
        # Terry Rozier suspension
        "terry rozier suspended before",
        # UConn v Purdue over/under
        "uconn v. purdue: over/under", "uconn v. purdue",
        # Week 2 UNC QB
        "week 2 unc qb",
    ]),
    ("Sports-Baseball", [
        "mlb", "world series", "yankees", "red sox", "dodgers",
        "giants ", "cubs ", "mets ", "astros", "braves", "cardinals",
        "phillies", "padres", "diamondbacks", "baseball",
        "mariners", "blue jays", "orioles", "rays ", "white sox",
        "tigers ", "twins ", "royals ", "guardians", "rangers ",
        "athletics ", "a's ", "angels ", "rockies", "pirates",
        "brewers", "reds ", "marlins",
        "nationals ", "nationals vs", "washington nationals",
        "lsu baseball", "sec baseball",
        # Juan Soto / specific player signings
        "juan soto sign", "will juan soto",
        "new york mets?", "new york mets.",
        "sign with the mets",
        # Inning / first pitch scoring markets
        "run scored in the first inning",
        "at least 1 run scored in the first",
        "zero total goals be scored in regulation",
        # Baseball awards
        "cy young", "mvp award", "rookie of the year",
        "home run king", "batting average",
        # Shohei Ohtani
        "shohei ohtani", "ohtani",
        # Hank Aaron Award
        "hank aaron award",
        # Cleveland Indians rename
        "cleveland change name to", "cleveland change name",
    ]),
    ("Sports-Soccer", [
        "premier league", "champions league", "la liga", "bundesliga",
        "serie a", "world cup", "euro 2024", "euro 2025", "euro 2026",
        "fifa", "man city", "man united", "manchester", "chelsea",
        "liverpool", "arsenal", "real madrid", "barcelona", "juventus",
        "psg ", "paris saint-germain", "soccer", "football club", "fc ", "uefa",
        "atletico madrid", "atletico de madrid", "club atletico",
        "inter milan", "ac milan", "napoli", "as roma", "will roma", " roma ", "lazio",
        "borussia", "dortmund", "bayern", "rb leipzig", "frankfurt",
        "sevilla", "villarreal", "porto", "benfica", "ajax",
        "celtic", "rangers ", "tottenham", "everton", "west ham",
        "aston villa", "newcastle", "brighton",
        "copa america", "conmebol", "mls ", "liga mx",
        "europa league", "conference league",
        "will porto", "will benfica", "will real madrid",
        "will barcelona", "will atletico",
        "olympiakos", "olympique lyonnais", "olympique de marseille",
        "getafe cf", "getafe ", "celta de vigo", "rc celta",
        "athletic club win", "will athletic club",
        "win on 2026-", "win on 2025-",
        "nottingham forest", " epl ", "epl in", "epl point",
        "o/u 2.5 games",
        # Common soccer betting market formats
        "end in a draw", "both teams to score",
        "concacaf", "africa cup", "afcon", "copa del rey",
        "ligue 1", "ligue1", "eredivisie", "primeira liga",
        "scottish premiership", "turkish super lig", "superliga",
        ": goals o/u", "goals o/u",
        # More club/country names
        "galatasaray", "besiktas", "fenerbahce", "sporting cp",
        "panathinaikos", "fcsb", "bodo/glimt", "bodo glimt",
        "cagliari", "hertha bsc", "fiorentina", "atalanta",
        "rayo vallecano", "real betis", "ca osasuna", "real oviedo",
        "parma calcio", "udinese",
        # Player names
        "haaland", "erling haaland", "julian alvarez", "vinicius",
        "mbappé", "mbappe", "salah ", "de bruyne", "bellingham",
        "rodri ", "pedri ", "gavi ",
        "nicolas jackson", "luis diaz", "crystal palace",
        "feyenoord", "lille ", "ferencvaros", "panathinaikos",
        "ballon d'or", "ballon d or", "ballon dor",
        "golden boot", "golden glove",
        # Transfer market patterns
        "sign with a new club", "sign a new club",
        "transfer window",
        # Anytime goalscorer (common soccer betting market)
        "anytime goalscorer", "anytime scorer",
        "first goalscorer", "last goalscorer",
        "top goalscorer in the epl", "top goalscorer in la liga",
        # Specific leagues / tournaments
        "mls:", "laliga", "serie b",
        "women's super league", "nwsl",
        "scoreline", "final score:", "correct score",
        "carabao cup", "fa cup", "league cup",
        "exact score:",
        # Relegation (unique to soccer)
        "be relegated", "will be relegated", "face relegation",
        "relegated this season", "relegated from",
        "finish bottom", "finish last",
        # National team match patterns (will X beat Y)
        "will england beat", "will france beat", "will germany beat",
        "will spain beat", "will italy beat", "will portugal beat",
        "will brazil beat", "will argentina beat", "will mexico beat",
        "will usa beat", "will colombia beat", "will uruguay beat",
        "will chile beat", "will ecuador beat", "will peru beat",
        "will venezuela beat", "will bolivia beat", "will paraguay beat",
        "will croatia beat", "will netherlands beat", "will belgium beat",
        "will sweden beat", "will denmark beat", "will norway beat",
        "will poland beat", "will czech beat", "will austria beat",
        "will switzerland beat", "will turkey beat", "will greece beat",
        "will serbia beat", "will ukraine beat", "will scotland beat",
        "will wales beat", "will ireland beat", "will hungary beat",
        "will slovakia beat", "will albania beat", "will romania beat",
        "will russia beat", "will finland beat", "will finland win",
        "will portugal win",
        # International vs formats
        "england vs.", "france vs.", "germany vs.", "spain vs.",
        "italy vs.", "portugal vs.", "brazil vs.", "argentina vs.",
        "mexico vs.", "colombia vs.", "croatia vs.", "netherlands vs.",
        "sweden vs.", "denmark vs.", "poland vs.", "turkey vs.",
        "switzerland vs.", "austria vs.", "serbia vs.",
        # Leagues Cup / MLS Cup
        "leagues cup", "mls cup", "concacaf champions",
        "will inter miami", "will la galaxy", "will atlanta united",
        "will nycfc", "will sounders", "will portland",
        # More clubs
        "heidenheim", "vfb stuttgart", "pumas unam", "chivas ",
        "tigres uanl", "club america", "monterrey", "america beat",
        "viktoria plzen", "anderlecht", "copenhagen",
        # More UCL/Europa clubs
        "red star belgrade", "dynamo kyiv", "dinamo zagreb",
        "bologna", "real sociedad", "young boys",
        "hoffenheim", "monaco beat", "beat monaco",
        "southampton beat", "southampton vs",
        "sassuolo", "como 1907",
        # English Premier League relegation/survival teams
        "bournemouth", "brentford", "ipswich town",
        "luton town", "sheffield united",
        "leicester city beat", "wolves beat",
        # South American clubs in Club World Cup / international
        "fluminense", "boca juniors", "ulsan hyundai",
        "rb salzburg", "pachuca",
        # Middle East clubs
        "al hilal", "al nassr", "al ahly", "wydad",
        # Eastern European clubs
        "qarabag", "qarabağ",
        # FIFA Club World Cup
        "club world cup", "fifa cwc",
        # 2024 Euros / Euro championship
        "win the 2024 euros", "win the euros", "will win the euros",
        "win euro 2024", "euros final", "euro final",
        # UEFA EURO format (Round of 16 matchups)
        "men's round of 16 -", "round of 16 -",
        "men's quarterfinal -", "men's semifinal -", "men's final -",
        "women's round of 16 -",
        # Additional specific match patterns (Czechia, Denmark etc.)
        "czechia vs.", "vs. czechia", "will czechia",
        "will denmark beat", "denmark vs.",
        # EPL clubs not yet listed
        "fulham", "brentford vs", "wolves vs",
        # Under-21 national team matches
        "u21 beat", "u21 vs",
        "germany u21", "france u21", "england u21",
        # Additional national team match patterns
        "will belgium win", "will austria win",
        "will dominican republic beat",
        # National team tournament "will X win?" (EURO / World Cup context)
        "will germany win?", "will france win?",
        "will england win?", "will spain win?",
        "will brazil win?", "will italy win?",
        "will argentina win?",
        # Brazilian clubs in international tournaments
        "flamengo", "botafogo", "fluminense beat", "flamengo beat",
        "botafogo beat", "palmeiras",
        # LAFC (LA Football Club in Club World Cup)
        "lafc", "seattle sounders",
        # UCL goal scorer (Desire Doue)
        "desire doue", "doue be the",
        # Top UCL scorer markets
        "top ucl goal scorer", "ucl goal scorer",
        # Club World Cup teams (Urawa Red Diamonds, River Plate, etc.)
        "river plate beat urawa", "urawa red diamonds", "river plate beat",
        "beat urawa",
        "bayer leverkusen beat stade", "stade brestois",
        "olympiacos beat twente", "az alkmaar beat",
        "if elfsborg",
        # El Salvador
        "will el salvador beat",
        # Senegal
        "will senegal beat",
        # Neymar
        "will neymar leave", "neymar leave al-hilal",
        # Turkey (Euros)
        "will turkey win?",
        # Croatia
        "will croatia win",
        # Denmark (soccer specific)
        "will denmark win?",
        # Albania
        "will albania win",
        # Lionel Messi retirement
        "messi announce his retirement",
        "lionel messi announce his retirement",
        # Germany win Group A (Euros group stage)
        "will germany win group a", "germany win group",
        # Republic of Ireland
        "will republic of ireland win",
        # Kazakhstan / Slovenia (UEFA Nations League)
        "will kazakhstan beat slovenia", "will slovenia beat kazakhstan",
        # Guatemala / Guadeloupe (CONCACAF)
        "will guatemala beat guadeloupe",
        # Bayer Leverkusen undefeated
        "bayer leverkusen go undefeated",
        # Club Brugge
        "will club brugge beat sturm graz",
        # Iceland vs Wales
        "will iceland beat wales", "iceland beat wales",
        # Ludogorets
        "will ludogorets beat", "will slavia prague beat ludogorets",
        "slavia prague beat",
        # England beat Greece (Nations League)
        "will the england beat greece", "england beat greece",
        # USA qualify from Group B (World Cup)
        "usa qualify from group", "will usa qualify from group",
        # Messi (standalone / score)
        "will messi score", "messi score", "messi",
        # Neymar (standalone)
        "neymar",
        # Harry Kane
        "will harry kane score", "harry kane score", "harry kane",
        # Marseille / French Ligue 1
        "marseille beat", "will marseille beat",
        "will france win group", "france win group d",
        # Iceland soccer matchups
        "iceland beat montenegro", "will iceland beat montenegro",
        "iceland beat turkey", "will iceland beat turkey",
        # Lithuania / Cyprus
        "lithuania beat cyprus", "will lithuania beat cyprus",
        # Curacao soccer
        "curacao beat el salvador", "curacao beat canada", "will curacao beat",
        # One total goal in regulation
        "one total goal be scored in regulation",
        # Serbia win (sports context)
        "will serbia win",
        # England win group
        "england win group c", "england win group",
        # Slovakia win (standalone)
        "will slovakia win",
        # Stuttgart Europa League
        "stuttgart beat sparta", "will stuttgart beat",
        # Lyon Europa Conference
        "lyon beat ludogorets", "will lyon beat",
        # Lamine Yamal (Barcelona)
        "lamine yamal",
        # Thomas Tuchel as England manager
        "thomas tuchel be england", "tuchel be england",
        # Saudi Arabia soccer
        "saudi arabia beat trinidad",
        # Slavia Praha (Czech club)
        "slavia praha beat", "will slavia praha beat",
        # Malmo FF (Swedish club)
        "malmo beat rangers", "will malmo beat",
        "slavia praha beat malmo", "malmo ff",
        # Honduras vs El Salvador
        "honduras beat el salvador", "will honduras beat el salvador",
        # Union St-Gilloise
        "union st.-gilloise beat braga", "will union st.-gilloise beat",
        # Eduardo Coudet / River Plate manager
        "eduardo coudet", "coudet be the next permanent manager",
        # Spain win in 90 min
        "spain win in 90", "will spain win in 90",
        # Three total goals in regulation
        "three total goals be scored in regulation",
        "will three total goals be scored",
        # Bayer Leverkusen vs Sparta Praha
        "bayer leverkusen beat sparta",
        # Marseille UCL phase
        "marseille finish first in ucl",
        # PSV beat Girona
        "psv beat girona", "will psv beat",
        # Turkiye win group
        "will turkiye win group", "turkiye win group f",
        # Montenegro beat Iceland
        "montenegro beat iceland", "will montenegro beat",
        # Costa Rica vs Dominican Republic
        "costa rica beat dominican republic", "will costa rica beat",
        # Chicago Fire MLS
        "chicago fire beat d.c. united", "chicago fire",
        # Rodrygo transfer
        "rodrygo transfer to psg", "rodrygo",
        # Crespo / River Plate manager
        "hernán crespo be the next", "hernan crespo",
        # England win in 90 min
        "england win in 90", "will england win in 90",
        # Italy win group
        "italy win group b", "will italy win group",
        # PAOK / RFS
        "paok beat rfs", "will paok beat",
        # Jamaica beat Guadeloupe
        "jamaica beat guadeloupe", "will jamaica beat",
        # Six total goals in regulation
        "six total goals be scored in regulation",
        # Hungary win
        "will hungary win",
        # Denmark win group
        "denmark win group c", "will denmark win group",
        # Republic of Ireland beat Finland
        "republic of ireland beat finland",
        # Panama beat Guatemala
        "panama beat guatemala", "will panama beat",
        # Spain win in extra time
        "spain win in extra time", "will spain win in extra time",
        # Twente vs Olympiacos
        "twente beat olympiacos", "will twente beat",
        # Honduras vs Canada
        "honduras beat canada", "will honduras beat canada",
        # Berhalter sacked (US Soccer coach)
        "berhalter sacked", "will berhalter be sacked",
        # England win the match (generic)
        "will england win the match",
        # Sparta Praha beat Bayer Leverkusen
        "sparta praha beat bayer leverkusen", "will sparta beat bayer",
        # More soccer matchups
        "will ecuador win", "will guadeloupe beat",
        "will braga beat", "will midtjylland beat", "will cyprus beat",
        "will slovakia win group", "will spain win group", "will spain win 2-1",
        "england win in extra time",
        "sturm graz beat girona", "girona beat sturm graz",
        "will sturm graz beat", "will girona beat",
        "athletic bilbao beat ludogorets", "will athletic bilbao beat",
        "moldova beat italy", "will moldova beat",
        "suriname beat dominican republic", "will suriname beat",
        "will panama beat guadeloupe",
        "jurgen klopp be england's next manager", "jurgen klopp be englands next manager",
        "will jurgen klopp be england",
        "pochettino be england's next manager", "mauricio pochettino",
        "will mauricio pochettino be england",
        "will uzbekistan beat", "will georgia beat", "will hungary beat",
        "will portugal win", "will austria win group",
        # BBC Sports Personality of the Year (soccer)
        "alessia russo be named the 2025 bbc sports", "kim little be named the 2025 bbc",
        "ellie kildunne be named the 2025 bbc",
        # Score line predictions (soccer-specific hyphenated format)
        "win 1-0", "win 2-0", "win 2-1", "win 3-0", "win 3-1", "win 3-2",
        "win 4-0", "win 4-1", "win 4-2", "win 4-3",
        "win on penalties",
        "end 0-0", "end 1-1", "end 2-2", "end 3-3", "end 4-4",
        # Qualify from group (World Cup / Euros / Copa America)
        "qualify from group",
        # UCL league phase
        "ucl league phase", "finish first in ucl",
        # PFA Player of the Year
        "pfa player of the year",
        # More MLS clubs
        "cf montréal", "cf montreal", "houston dynamo", "colorado rapids",
        "orlando city", "real salt lake", "vancouver whitecaps",
        "new england revolution", "nashville sc", "philadelphia union",
        "st. louis city sc", "columbus crew beat", "columbus crew",
        "will d.c. united beat",
        # Süper Lig clubs
        "sivasspor win", "trabzonspor win", "kasimpasa win", "fatih karagumruk",
        "basaksehir win", "genclerbirligi win", "goztepe win", "antalyaspor win",
        "gaziantep win",
        # More clubs/matches
        "wrexham be promoted", "will wrexham",
        "will nice beat", "nice beat rangers",
        "will nantes beat",
        "will angers beat",
        "will brest beat",
        "will al-ittihad beat", "will al-nassr beat",
        "al-nassr beat al-ittihad", "al-ittihad beat al-nassr",
        "cristiano ronaldo play for", "cristiano ronaldo announce his retirement",
        # Soccer draw prediction (used exclusively in soccer on Polymarket)
        "this match be a draw",
        # Soccer goal count patterns
        "two total goals be scored in regulation",
        "four total goals be scored in regulation",
        "five total goals be scored in regulation",
        "seven total goals be scored in regulation",
        "eight or more total goals be scored in regulation",
        # Soccer player names (PFA/ESPYS context)
        "bukayo saka", "fabian ruiz score", "nico williams score",
        "dani olmo score", "alvaro morata score", "ollie watkins score",
        "phil foden score", "martin zubimendi", "tijjani reijnders",
        "cole palmer win the 2026", "morgan rogers win the 2026",
        "jeremy doku win the 2026", "declan rice win the 2026",
        "william saliba win the 2026", "moises caicedo win",
        "rubiales remain spanish fa",
        # Serie A/B teams not yet listed
        "pisa sc", "us cremonese", "us lecce", "krc genk",
        "bayer 04 leverkusen",
        # UCL specific clubs
        "olympiacos beat braga", "olympiacos beat lyon", "olympiacos beat malmo",
        "olympiacos finish first", "olympiacos piraeus",
        "maccabi tlv beat", "maccabi tel aviv",
        "union saint-gilloise beat", "union saint-gilloise finish",
        "slovan bratislava beat", "slovan bratislava finish",
        "will slovan bratislava",
        "rfs beat maccabi", "rfs beat paok",
        # Spain liga
        "will real valladolid beat", "will espanyol beat", "will valencia beat",
        "inter beat milan", "will inter beat milan",
        # Wrexham / promotion
        "be promoted to the epl", "promoted to the championship",
        # More national team match lines
        "will england qualify", "will germany qualify", "will spain qualify",
        "win group a", "win group b", "win group c", "win group d",
        "win group e", "win group f", "win group g", "win group h",
        # Standalone "Will X win?" for national teams not yet covered
        "will mexico win", "will colombia win", "will bolivia win",
        "will costa rica win", "will panama win", "will peru win",
        "will jamaica win", "will trinidad win", "will chile win",
        "will uruguay win", "will scotland win", "will poland win",
        "will paraguay win", "will usa win",
        "will saudi arabia win", "will andorra beat",
        "will bosnia beat san marino", "will san marino beat",
        "will guatemala beat", "will honduras beat curacao",
        "will trinidad beat saudi arabia",
        "willl chile beat brazil",
        # England manager candidates
        "england's next manager", "be england's next manager",
        "will eddie howe be england", "will frank lampard be england",
        "will graham potter be england", "will lee carsley be england",
        "will another person be england's next manager",
        # River Plate manager candidates
        "permanent manager of river plate", "next permanent manager of river plate",
        "ariel holan be the next permanent manager",
        "gabriel milito be the next permanent manager",
        "jorge sampaoli be the next permanent manager",
        "marcelo escudero be the next permanent manager",
        "pablo aimar be the next permanent manager",
        "ramon diaz be the next permanent manager",
        # UCL first round pool (soccer)
        "first round pool d:", "first round pool a:", "first round pool b:",
        "first round pool c:", "final stage:",
        # More soccer matchups still missing
        "will losc beat marseille", "losc beat marseille",
        "will union st-gilloise beat twente", "union st-gilloise beat twente",
        "will union st-gilloise beat nice", "union st-gilloise beat nice",
        "leeds united beat southampton", "leicester beat southampton",
        "will leeds united beat", "will leicester beat",
        "germany win vs. scotland", "will germany win vs",
        "england and spain draw",
        # Keuken Kampioen (Dutch second division)
        "keuken kampioen", "willem ii vs. telstar",
        # National team matchups (additional)
        "will saudi arabia beat usa", "saudi arabia beat usa",
        "will usa beat jamaica", "usa beat jamaica",
        "will bosnia and herzegovina beat germany", "bosnia and herzegovina beat germany",
        "will trinidad and tobago beat usa", "trinidad and tobago beat usa",
        "will malta beat lithuania", "malta beat lithuania",
        "will lithuania beat malta", "lithuania beat malta",
        # Frank Lampard
        "frank lampard join coventry", "frank lampard",
        # UCL: Sparta Praha / Stuttgart
        "sparta praha beat stuttgart", "will sparta praha beat stuttgart",
        # FK Bodø/Glimt
        "fk bodo/glimt", "fk bodø/glimt", "bodo/glimt",
        # Asia Cup soccer
        "will united arab emirates win the 2025 asia cup",
        # Carolina / Denver sports league soccer
        "carolina chaos", "denver outlaws", "new york atlas",
        "california palms", "maryland charm", "boston guard",
        "california redwoods",
        # First goal scorer (soccer)
        "will another player score the first goal",
        "another player score the first goal",
    ]),
    ("Sports-Golf", [
        "pga tour", "masters ", "us open golf", "golf", "pga championship",
        "ryder cup", "the open championship", "presidents cup",
        "liv golf", "dp world tour",
        # Golf tournament names
        "arnold palmer invitational", "phoenix open", "genesis open",
        "players championship", "memorial tournament", "travelers championship",
        "british open", "open championship",
        "tour championship",
        "lpga", "womens open", "solheim cup",
        "baycurrent classic", "wm phoenix open",
        # Golfer names (top players)
        "scottie scheffler", "scheffler", "rory mcilroy", "mcilroy",
        "jon rahm", "jordan spieth", "dustin johnson",
        "xander schauffele", "schauffele", "patrick cantlay",
        "collin morikawa", "morikawa", "viktor hovland",
        "brooks koepka", "koepka", "bryson dechambeau", "dechambeau",
        "max homa", "tony finau", "matt fitzpatrick",
        "wyndham clark", "min woo lee", "jason day",
        "will zalatoris", "tommy fleetwood",
        # PGA tournaments by name (common Polymarket titles)
        "cognizant classic", "puerto rico open",
        "afrasia bank mauritius", "dp afrasia",
        "waste management phoenix", "farmers insurance",
        "at&t pebble beach", "genesis scottish open",
        "the sentry", "sony open", "american express",
        "the honda classic", "valspar championship",
        "valero texas open", "zurich classic",
        "wells fargo championship", "rbc heritage",
        "truist championship", "charles schwab challenge",
        "the memorial", "the scottish open",
        "bmw championship", "fedex cup",
        "john deere classic", "genesis invitational",
        "wyndham championship", "fortinet championship",
        # DP World Tour (abbreviated as DPW)
        "dpw tour",
        # Internet Invitational (celebrity golf)
        "internet invitational",
        # RBC Canadian Open
        "rbc canadian open",
        # Rocket Classic
        "rocket classic",
        # Swiss Open (golf? no - tennis. but leaving here as alternate)
        # Ladbrokes Townsville Cup (horse racing covered in Sports generic)
        "sanderson farms", "shriners children",
        "butterfield bermuda", "world wide technology",
        "rsm classic", "hero world challenge",
        # More LPGA
        "chevron championship", "kpmg women's pga",
        "the ascendant",
        # Myrtle Beach Classic (PGA Tour event)
        "myrtle beach classic",
        # Aaron Judge awards/props
        "aaron judge win triple crown", "aaron judge break hr record",
        "aaron judge hit a home run", "aaron judge win the 2026",
        # Bobby Witt Jr., Gunnar Henderson etc
        "bobby witt jr. win", "gunnar henderson win",
        "nick kurtz win the 2026", "cal raleigh win the 2026",
        "ketel marte win the 2025", "ketel marte win the 2026",
        "mookie betts win the 2025", "mookie betts win the 2026",
        "pete alonso win the 2025",
        "bryce harper win the 2026", "yordan alvarez win the 2026",
        "vladimir guerrero jr. win", "fernando tatis jr. win",
    ]),
    ("Sports-Tennis", [
        "wimbledon", "us open tennis", "french open", "australian open",
        "atp", "wta", "tennis", "grand slam",
        "sabalenka", "kyrgios", "djokovic", "medvedev", "alcaraz",
        "sinner ", "swiatek", "rybakina",
        # O/U sets patterns (very common tennis format on Polymarket)
        "total sets o/u", "sets o/u", "set o/u ", "set handicap",
        "match o/u", ": total sets",
        "set 1 games o/u", "set 2 games o/u", "set 3 games o/u",
        "set 1 winner:", "set 2 winner:", "set 3 winner:",
        ": set 1", ": set 2",
        # More ATP/WTA player names
        "zverev", "dimitrov", "bublik ", "auger-aliassime", "shelton ",
        "norrie ", "musetti", "lehecka", "korda ", "fritz ",
        "ruud ", "rublev", "tiafoe", "de minaur", "minaur",
        "tsitsipas", "berrettini", "khachanov", "hurkacz",
        "gauff ", "pegula ", "keys ", "navarro ", "andreescu",
        "ostapenko", "badosa", "garcia ", "vondrousova",
        "anisimova", "kessler", "tauson", "samsonova",
        # Tournament names
        "open de moselle", "mexican open", "dallas open", "rio open",
        "china open", "pan pacific open", "ningbo open", "transylvania open",
        "japan women's open", "asb classic", "swiss indoors",
        "mubadala abu dhabi", "terra wortmann",
        # More ATP/WTA tournament names that appear in Polymarket market titles
        "qatar open", "miami open:", "madrid open", "rome open",
        "indian wells", "canadian open:", "cincinnati open",
        "shanghai masters", "paris masters", "vienna open",
        "stockholm open", "tokyo open", "korea open",
        "eastbourne international", "birmingham classic",
        "nottingham open", "bad homburg", "berlin open",
        "palermo international", "strasbourg", "rabat open",
        "hamburg open", "washington open", "dc open",
        "los cabos open", "umag open", "bastad open",
        "nordea open", "generali open", "kitzbuhel",
        "winston-salem open", "cleveland championships",
        "san diego open", "guangzhou open", "wuhan open",
        "zhengzhou open", "tianjin open", "linz open",
        "transylvania open", "guadalajara open",
        "bnp paribas open:", "bnp paribas nordic open:",
        "qatar total open:", "qatar total open",
        "les sables d'olonne:", "open sud de france:",
        "delray beach open:", "delray beach:",
        "merida open akron:", "open akron:",
        "qualification:", "qualifying:", ", qualification:",
        "mensik", "machac ", "fils ", "mpetshi",
        "choinski", "basilashvili", "popyrin ",
        "majchrzak", "halys ", "virtanen",
        "walton vs", "bergs vs",
        # Challenger-level tournament city names (ATP/WTA challengers)
        "erste bank open", "rotterdam open", "kigali:",
        "pune:", "alicante:", "zadar:", "antalya:",
        "lille:", "giessen:", "salzburg:", "santa cruz:",
        "bogota:", "ortisei:", "linz:", "parma:",
        "bratislava:", "brest:", "cassis:", "foix:",
        "challenger:" , "itf:",
        # More ATP/WTA tournament names
        "adelaide international", "hobart international",
        "sydney international", "brisbane international",
        "auckland open", "tenerife ladies open",
        "hua hin open", "transylvania open:", "linz open:",
        # Boss Open / Hamburg Open
        "boss open:", "boss open", "vs. fritz",
        # Fucsovics
        "fucsovics",
        # Zverev, Sinner at year end
        "vs. sinner",
        # Eastbourne / grass court events
        "lexus eastbourne open", "eastbourne open:",
        # Swiss Open (tennis)
        "swiss open",
        # European Open (tennis)
        "european open",
        # More ATP/WTA tournaments missing from above
        "hangzhou open", "chengdu open",
        "monte-carlo masters", "internazionali bnl",
        "internazionali bnl d'italia",
        # Laver Cup (team tennis event)
        "laver cup",
        # Alejandro Davidovich Fokina / other players not yet listed
        "davidovich fokina", "alejandro tabilo",
        "aleksandr vukic", "alejandro shevchenko",
        "rinky hijikata", "nishesh basavareddy",
        "jan-lennard struff", "learner tien",
        "deniss shapovalov", "brandon nakashima",
        "matteo arnaldi", "fabian marozsan",
        "camilo ugo carabelli", "dino prizmic",
        "yi zhou win the 2025", "yibing wu win the 2025",
        "tomas martin etcheverry", "zhizhen zhang win",
        "juncheng shang win", "giulio zeppieri",
        "luca nardi win", "valentin royer win",
        "luciano darderi win", "lorenz musetti",
        "justin engel win", "damir dzumhur",
        "corentin moutet win", "jacob fearnley",
        "arthur rinderknech win", "benjamin bonzi",
        "lorenz sonego", "lorenzo sonego",
        "davis riley win",
    ]),
    ("Sports-Racing", ["f1 ", "formula 1", "formula one", "nascar", "indycar", "grand prix", "george russell", "max verstappen", "lewis hamilton", "charles leclerc", "lando norris", "drivers champion", "constructor", "motorsport", "indy 500", "rosenqvist", "larson", "buescher", "gibbs", "blaney ",
        # F1 pole position markets (very common on Polymarket)
        "gp pole", "gp qualifying", "gp sprint",
        # F1 driver names
        "carlos sainz", "fernando alonso", "oscar piastri",
        "pierre gasly", "esteban ocon", "valtteri bottas",
        "kevin magnussen", "nico hulkenberg", "nico hülkenberg",
        "lance stroll", "alexander albon", "yuki tsunoda",
        "isack hadjar", "andrea antonelli", "gabriel bortoleto",
        "jack doohan", "oliver bearman", "franco colapinto",
        "sergio perez", "sergio pérez", "perez win",
        # NASCAR specific drivers
        "austin cindric", "kyle busch", "joey logano",
        "martin truex", "christopher bell", "ty gibbs",
        "denny hamlin", "brad keselowski",
        # MotoGP
        "motogp",
        # NASCAR race names
        "great american getaway 400",
        # Major NASCAR events not yet listed
        "coca-cola 600", "cracker barrel 400",
        # Horse racing events
        "prince of wales stakes", "queen anne stakes",
        "tab everest", "the tab everest",
        "prince of wales", "queen anne",
        "2025 prince of wales", "2025 queen anne",
        "2025 tab everest",
        # Cycling (Giro d'Italia)
        "giro d'italia", "giro d italia",
        # F1 / Racing awards
        "action of the year",
        "kimi antonelli win the 2026", "liam lawson win the 2026",
        "arvid lindblad win the 2026",
        # NASCAR drivers not yet listed
        "alex bowman win the 2025", "austin dillon win the 2025",
        "bubba wallace win the 2025", "chase briscoe win the 2025",
        "chase elliott win the 2025", "cole custer win the 2025",
        "cole hocevar win", "corey heim win the 2025",
        "conner zilisch win", "daniel suarez win the 2025",
        "josh berry win the 2025", "michael mcdowell win the 2025",
        "noah gragson win the 2025", "ricky stenhouse jr. win",
        "riley herbst win the 2025", "ross chastain win the 2025",
        "ryan blaney win the 2025", "shane van gisbergen win",
        "tyler reddick win the 2025", "william byron win the 2025",
        "ty dillon win the 2025",
    ]),
    ("Sports-Hockey", [
        "nhl", "stanley cup", "hockey",
        "devils vs", "vs. capitals", "capitals vs", "maple leafs",
        "red wings", "canadiens", " penguins", "bruins vs",
        "oilers vs", "avalanche vs", "predators vs", "vs. predators",
        "stars vs", "vs. stars", "wild vs", "vs. wild",
        "flyers vs", "vs. flyers",
        # More NHL team vs. patterns
        "kraken vs", "vs. kraken", "ducks vs", "vs. ducks",
        "flames vs", "vs. flames", "blues vs", "vs. blues",
        "canucks vs", "vs. canucks", "islanders vs", "vs. islanders",
        "sabres vs", "vs. sabres", "lightning vs", "vs. lightning",
        "blue jackets vs", "vs. blue jackets", "senators vs", "vs. senators",
        "hurricanes vs", "vs. hurricanes", "golden knights",
        # KHL (Russian league) and other European hockey leagues
        "khl:", "sibir novosibirsk", "neftekhimik",
        "shl:", "del:", "liiga:", "nla:", "cehl:",
        "liiga", "shl ", "ice hockey",
        "svenska hockeyligan",
        "sharks vs", "vs. sharks",
        "president's trophy", "presidents' trophy",
        # AHL (American Hockey League)
        "ahl:", "manitoba moose", "laval rocket", "charlotte checkers",
        "hartford wolf pack", "bridgeport islanders",
        # NHL awards
        "conn smythe", "jack adams", "vezina trophy", "norris trophy",
        # IIHF World Championship format (Men's/Women's group stages and knockouts)
        "men's quarterfinals -", "men's semifinals -",
        "men's group a -", "men's group b -", "men's group c -", "men's group d -",
        "women's quarterfinals -", "women's semifinals -", "women's final -",
        "first round pool a:", "first round pool b:", "first round pool c:",
        "preliminary round pool",
        "iihf", "world hockey championship",
        # Player names (NHL)
        "alex ovechkin", "ovechkin", "scoring record",
        "mcdavid", "matthew tkachuk", "auston matthews",
        "crosby", "malkin ",
        # Washington Capitals (conference title)
        "washington capitals be eastern conference", "washington capitals",
        # NHL playoff series markets (Oilers vs Stars, etc.)
        "oilers beat the stars", "stars beat the oilers",
        "the oilers beat the stars", "the stars beat the oilers",
        "will the oilers beat", "will the stars beat",
        "oilers win the series", "stars win the series",
        # NHL player prop goals
        "aleksander barkov score a goal",
        "carter verhaeghe score a goal",
        "brad marchand score a goal",
        "sam bennett score a goal",
        "sam reinhart score a goal",
        "leon draisaitl score a goal",
        "evan bouchard score a goal",
        "corey perry score a goal",
        "kyle connor score",
        # NHL team conference/division wins
        "will the boston bruins be eastern", "will the boston bruins win the eastern",
        "will the columbus blue jackets be eastern", "will the columbus blue jackets win the eastern",
        "will the tampa bay lightning be eastern",
        "will the anaheim ducks win the western",
        "will the arizona coyotes win the western",
        "will the calgary flames win the western",
        "will the calgary flames win the pacific",
        "will the dallas stars win the western",
        "will the edmonton oilers win the western",
        "will the nashville predators win the western",
        "will the nashville predators win the central",
        "will the philadelphia flyers win the metropolitan",
        "will the san jose sharks win the western",
        "will the san jose sharks win the pacific",
        "will the seattle kraken win the pacific",
        "will the st. louis blues win the central",
        "will the utah mammoth win the western",
        "will the vancouver canucks win the western",
        "will the vancouver canucks win the pacific",
        "rimouski océanic win the 2025 memorial cup",
        # AHL / Memorial Cup
        "memorial cup",
        # Colorado Avalanche vs Vancouver Canucks
        "colorado beat vancouver", "will colorado beat vancouver",
        "vancouver beat colorado", "will vancouver beat colorado",
    ]),
    ("Sports-MMA", [
        "ufc ", "ufc:", "ufc fight night", "noche ufc",
        "mma ", "boxing", "fight ", "knockout",
        "jake paul", "mike tyson", "anthony joshua", "tyson fury",
        "canelo", "deontay wilder", "ryan garcia", "gervonta",
        "conor mcgregor", "khabib", "jon jones", "alex pereira",
        "boxing match", "title fight", "heavyweight", "flyweight",
        "featherweight", "welterweight", "middleweight", "lightweight",
        "bout ", "undercard", "ppv",
        "andrew tate", "chase demoor",
        "rushing yards o/u", "receiving yards o/u", "passing yards o/u",
        "rushing yards over", "receiving yards over",
        "aspinall", "gane ", "ankalaev", "poirier", "volkanovski",
        "izzy ", "adesanya", "ngannou", "ciryl gane",
        "sabalenka vs kyrgios", "battle of the sexes",
        "usyk", "fury vs", "vs. fury",
        # O/U rounds patterns (MMA/boxing specific)
        "o/u 1.5 rounds", "o/u 2.5 rounds", "o/u 3.5 rounds",
        "o/u 0.5 rounds", "rounds o/u", "round o/u",
        # More fighter names
        "dern ", "jandiroba", "fiorot ", "jasudavicius",
        "rakic ", "murzakanov", "almeida vs", "aswell",
        "rodriguez vs", "osbourne ", "johnson vs",
        "imavov", "strickland", "du plessis", "abus",
        "rakhmonov", "chimaev", "whittaker",
        # More UFC fighter names
        "dvalishvili", "o'malley", "sean o'malley",
        "pantoja", "moreno ", "figueredo",
        "holloway", "topuria", "poatan",
        "jiri prochazka", "prochazka", "blachowicz",
        "yan ", "cejudo", "dillashaw",
        "miocic", "oliveira vs", "gamrot", "volkov vs",
        "nurmagomedov", "umar nurmagomedov",
        "gilbert burns", "burns vs", "luque",
        "by ko or tko", "by ko/tko", "by tko", "by submission",
        "by decision", "by unanimous decision",
        # More MMA fighter names
        "salikhov", "malott ", "frevola", "delija",
        "carnelossi", "della maddalena", "blanchfield",
        "ponzinibbio", "tsarukyan", "makhachev",
        "shevchenko vs", "vieira vs. dumont", "vieira vs dumont",
        "walker vs. mayes", "burns vs.", "allen vs. de ridder",
        # Bare name vs. name fight matchups (UFC/MMA common format)
        "bonfim vs.", "bonfim vs", "vs. bonfim",
        "jailton vs", "jailton almeida",
        "magomed ankalaev", "pereira vs",
        "williams vs. gustafsson", "williams vs gustafsson",
        "williams vs. medic", "williams vs medic",
        "gustafsson", "marcus edwards",
        # Paul vs Joshua boxing match
        "paul vs joshua", "paul vs. joshua",
        "knockdowns during paul", "paul and joshua",
        # Ring of Fire / boxing/MMA event
        "ring of fire",
        # Madani / boxing-style competition
        "madani never leads", "madani in any round",
        # Madani round-by-round (MMA/boxing)
        "madani first lead in the",
        "will madani first lead",
        # Zuck KO Musk (celebrity cage match)
        "zuck ko musk", "musk ko zuck",
        # Maddalena (Roberto della Maddalena MMA fighter)
        "maddalena parlay", "maddalena wins by ko",
        # Grant vs Taveras (boxing)
        "grant vs. taveras", "grant vs taveras", "grant vs.taveras",
        # Rampage at Hustler Casino
        "rampage win at hustler casino",
        # Ansem fight (crypto personality / MMA)
        "ansem win his fight",
        # Tails Never Fails Parlay (MMA?)
        "tails never fails parlay",
        # Either fighter knocked down in Round 1
        "either fighter be knocked down",
        # Rafael Fiziev
        "rafael fiziev win by ko", "rafael fiziev",
        # Julio Cesar Chavez Jr.
        "julio cesar chavez jr",
        # Paddy Pimblett (UFC fighter health)
        "paddy pimblett",
        # Over/Under rounds (boxing/MMA)
        "over 9.5 rounds",
        # Official weigh-in brawl
        "on-stage brawl during the official weigh-in",
        "brawl during the official weigh-in",
        # Trevvy KO
        "trevvy ko",
        # Dillon Danis
        "dillon danis",
        # Boxing promotions
        "parensedmanos:", "parensedmanos",
        "gabino silva vs william banks",
    ]),
    ("Sports-Cricket", [
        "cricket", "ipl ", " bbl ", " cpl ", "big bash",
        "ranji trophy", "ranji ", "duleep trophy",
        "t20i", " odi ", " test match", "test series",
        "sa20:", "ilt20:", "wpl:", "bbl:", "csa t20",
        "team top batter", "top batter", "man of the match cricket",
        "wicket", "innings", "over/under runs",
        "run chase", "powerplay runs",
        "dhoni", "kohli ", "rohit sharma", "virat", "bumrah",
        "stokes ", "root ", "anderson ", "broad ",
        "warner ", "smith ", "starc ", "cummins ",
        "babar azam", "shaheen", "rizzwan",
        "de villiers", "faf du plessis", "rabada ",
        "ishan kishan", "suryakumar",
        # PSL and other sub-continental T20 leagues
        "pakistan super league", "psl:", "psl ",
        "lanka premier league", "bangladesh premier league",
        "legends league cricket", "major league cricket",
        "toss match winner", "toss winner",
        # Cricket match formats
        "most sixes", "most fours", "most boundaries",
        "match goes to day", "match in day",
        # T20 cups by country/tournament name
        "national t20 cup:", "t20 thailand open:", "t20 series new zealand",
        "t20 series australia", "t20 series england", "t20 series india",
        "t20 series pakistan", "t20 series west indies",
        "t20 world cup", "women's t20", "men's t20",
        # ICC Champions Trophy
        "icc champions trophy", "champions trophy final",
        # Domestic cricket teams (Australia / New Zealand / England)
        "new south wales blues", "victoria men", "southern redbacks",
        "western australia men", "western australia win",
        "south australia redbacks", "south australia men",
        "auckland aces", "central districts stags", "central stags",
        "wellington firebirds", "otago volts", "northern brave",
        # The Hundred (England cricket tournament)
        "the hundred men's", "oval invincibles", "southern brave",
        "welsh fire", "northern superchargers", "birmingham phoenix",
        "london spirit", "manchester originals", "trent rockets",
        # Asia Cup cricket
        "will oman win the 2025 asia cup", "will hong kong win the 2025 asia cup",
        "will uae win the 2025 asia cup",
        # International Math Olympiad
        # (not cricket but similar isolated market type — Science)
    ]),
    ("Sports-Tennis", [
        # Table tennis - listed as sub-category for similarity
        "table tennis", "wtt -", "wtt:", "world table tennis",
        "ttfl:", "butterfly ", "pingpong",
        # ITTF/WTT
        "ittf", "wtt contender", "wtt star",
        "men's singles:", "women's singles:",
    ]),
    ("Sports", [
        "olympics", "olympic", "championship", "world cup",
        "playoffs", "tournament", "league title",
        "wimbledon", "tour de france", "commonwealth games",
        # Horse racing
        "gold cup", "ascot", "cheltenham festival", "grand national",
        "epsom derby", "kentucky derby", "preakness",
        "belmont stakes", "royal ascot", "horse racing",
        "horse race", "racecourse",
        "world athletics", "world swimming", "world gymnastics",
        "super bowl", "pro bowl",
        "spread: ", "moneyline:", "over/under:", ": o/u ",
        "no data reported",
        # Cricket (generic sports bucket)
        "t20 series:", "test series:", "odi series:", "cricket series",
        "t20 world cup", "ipl:", "royal challengers", "mumbai indians",
        "chennai super kings", "kolkata knight", "delhi capitals",
        "punjab kings", "sunrisers hyderabad", "lucknow super",
        "bpl:", "cpl:", "big bash",
        # Wrestling
        "wwe ", "wwe raw", "wrestlemania", "summerslam",
        # Generic sports props
        "game handicap:", "map handicap:", "total kills over",
        # Swimming / Athletics (Olympics)
        "50m freestyle", "100m freestyle", "200m freestyle",
        "men's freestyle", "women's freestyle",
        "winter olympics", "summer olympics",
        "100m hurdles", "400m hurdles", "marathon",
        "win gold in", "win a gold",
        # Olympics medal count (country-level)
        "win the most medals", "win the most gold medals",
        "win most medals", "most gold medals",
        "2026 winter olympics", "2028 summer olympics",
        "2024 paris olympics", "paris 2024 olympics",
        "2024 paralympics", "paralympic",
        # National Anthem (Super Bowl / sports events)
        "national anthem o/u", "national anthem over/under",
        "national anthem", "sing the national anthem",
        # Rugby
        "rugby", "all blacks", "six nations",
        # Generic country sports "will X win?" (cricket, generic tournaments)
        "will india win", "will south africa win",
        "will australia win", "will new zealand win",
        "will pakistan win", "will sri lanka win",
        "will bangladesh win", "will west indies win",
        # Lindsey Vonn / winter sports
        "lindsey vonn to medal", "lindsey vonn",
        # Winter Games 2026 medal count
        "winter games 2026", "usa or norway earn more medals",
        # Honus Wagner baseball card (collectibles)
        "honus wagner card", "honus wagner",
        # Saquon Special parlay (NFL)
        "saquon special parlay",
        # Jersey Jerry (YouTube sports challenge)
        "jersey jerry", "immaculate inning",
        # Doug Polk poker challenge
        "doug polk", "every starting hand",
        # Sports prediction market regulation
        "sports prediction markets be banned",
        "sports event contracts", "self-certify sports", "self certify sports",
        "railbird self-certify", "forecastex self-certify",
        "small exchange self-certify",
        "cme self certify", "cme list sports",
        # Katie Ledecky (swimming)
        "katie ledecky win gold", "will katie ledecky", "katie ledecky wins",
        "katie ledecky",
        # Horse racing events (Melbourne Cup, Townsville)
        "melbourne cup", "lexus melbourne cup",
        "ladbrokes townsville", "townsville cup",
        # Bondi Parlay (MMA/boxing parlay)
        "bondi parlay",
        # France or UK gold medals (Olympics)
        "france or uk wins more gold medals",
        # CFB matchups (college football / basketball)
        "will notre dame beat", "notre dame beat georgia tech",
        "will tennessee beat", "tennessee and florida combine",
        "will washington beat michigan", "will washington beat",
        "will kentucky beat",
        "will indiana beat michigan state",
        # Washington Redskins name change
        "washington change name to redskins", "will washington change name",
        # 3 or fewer QBs drafted
        "fewer qbs drafted in 1st round", "3 or fewer qbs drafted",
        "will any free agent qb get more money than myles garrett", "myles garrett",
        # College matchups (football/basketball)
        "will unc beat uconn", "unc beat uconn",
        "will pittsburgh beat california", "pittsburgh beat california",
        "will hawaii beat nevada", "hawaii beat nevada",
        "will boise st. beat washington st.",
        "will miami beat louisville",
        "will kansas st. beat oklahoma st.",
        "matt eberflus be the first coach fired", "matt eberflus",
        # 1st pick in Pro Football draft
        "1st pick in the 2026 pro football draft",
        # Simone Biles
        "simone biles",
        # Washington Redskins name change
        "washington change name to redskins", "will washington change name",
        # New Jersey Devils (NHL)
        "new jersey devils be eastern conference", "new jersey devils",
        # Luke Littler (darts)
        "luke littler",
        # 76 hot dog record
        "76 hot dog record", "the 76 hot dog",
        # No Cut October
        "no cut october",
    ]),
    ("Politics-US", [
        "trump", "biden", "harris", "obama", "pelosi", "schumer",
        "mcconnell", "aoc ", "desantis", "haley", "pence", "rfk",
        "us presidential election", "senate race", "house race",
        "democrat", "republican", "gop ", "democrat",
        "congress", "us senate", "house of representatives",
        "electoral college", "popular vote", "us election",
        "2024 election", "2026 election", "2028 election",
        "white house", "president of the united states",
        "us president", "american president",
        "government shutdown", "debt ceiling", "us government",
        "supreme court", "scotus", "us constitution",
        # 2024 election related
        "closest state", "tipping point state", "swing state",
        "balance of power", "electoral vote", "tipping point",
        "inaugurated", "inauguration",
        "anti-cartel", "us strike ", "us attack",
        "maga", "jd vance", "vivek", "ron desantis", "nikki haley",
        "gavin newsom", "pete buttigieg", "kamala",
        "epstein", "jfk file", "jfk assassination", "assassination file",
        "jfk ", "lisa cook", "nick shirley", "state of the union",
        "insider trading", "axiom ", "tulsi gabbard",
        "zohran mamdani", "curtis sliwa", "abc debate",
        "weed reschedul", "marijuana reschedul", "cannabis reschedul",
        "gaetz", "attorney general", "john barrasso", "steve daines",
        "another debate", "will there be another",
        "matt gaetz", "kash patel", "ilhan omar", "eric adams",
        "mikie sherrill", "tim walz", "rick scott",
        "caitlin clark",
        # US policy / government
        "us funding", "continuing resolution", "budget deal",
        "government funding", "us debt", "federal budget",
        "executive order", "cabinet secretary", "fbi director",
        "cia director", "doge ", "department of government",
        "border wall", "immigration bill", "deportation",
        "us tariff", "tariffs on",
        # US government shutdown
        "shutdown", "cr passage", "shut down",
        # US cabinet/political appointments
        "joni ernst", "elise stefanik", "lori chavez", "michael anton",
        "robert o'brien", "james comey", "luigi mangione",
        "menendez brother", "skye valadez",
        "potus tweet", "potus post", "potus sign",
        # US Congress/funding
        "house and senate pass", "congress pass", "senate pass",
        "will the house pass", "pass funding bill",
        "appropriations", "spending bill",
        # US sports/politics crossover figures
        "ramaswamy", "vivek ramaswamy",
        # More US political figures
        "karoline leavitt", "claudine gay",
        "virginia governor", "new jersey governor",
        "trump tweet", "trump post",
        "will trump sign", "will biden sign",
        "will the senate confirm", "will the house vote",
        "confirmation hearing",
        "andrew cuomo", "cuomo ",
        "abc whistleblower", "will the abc", "ftx ",
        "weed rescheduled", "rescheduled in 2024",
        # More US political figures/events
        "john thune", "senate majority leader",
        "senate minority leader", "dnc chair", "rnc chair",
        "phil murphy", "laphonza butler", "michael blake",
        "abigail spanberger", "hakeem jeffries",
        "john cornyn", "chris wright confirmed",
        "doug burgum confirmed", "abc news anchor",
        "luigi mangione", "new arrests in",
        "will anyone be charged over",
        "shut down", "government shutdown",
        "secretary of energy", "secretary of interior",
        "secretary of state confirmed", "cabinet confirmation",
        "supreme court justice", "chief justice",
        "new arrests", "charged over",
        "daycare fraud", "karoline leavitt",
        # Rally speech patterns (JD Vance, Trump rally word prediction)
        "j.d. vance say", "vance say ",
        "will anyone say", "say \"border\"", "say \"nafta\"",
        "during michigan rally", "during ohio rally",
        "during the rally", "at the rally",
        # More US political figures
        "bernie sanders", "mamdani say",
        "will ice detain", "will ted cruz",
        "will the us government", "will the u.s. government",
        # Press secretary speech markets
        "will kjp say", "will leavitt say",
        "during next press briefing", "during press briefing",
        "during the next press briefing",
        # NYC politics
        "will nyc mayor", "nyc mayor post",
        "eric adams post", "eric adams say",
        # California Senate / state elections
        "california senate primary", "ca senate primary",
        "adam schiff", "steve garvey",
        "california governor", "new york governor",
        # US figures federally charged / arrested
        "federally charged", "federally indicted", "federally arrested",
        "charged with treason", "charged by december", "charged by june",
        "charged by july", "charged by october", "charged by march",
        "will [a-z]+ be charged", "be criminally charged",
        "border patrol shooter",
        # US federal judiciary
        "federal judge impeached", "federal judge ruled", "u.s. district judge",
        "federal court ruled",
        # US government operations
        "number of federal employees",
        "federal employees decrease", "federal workers",
        # Specific US political events
        "insurrection act", "dnc open convention",
        "iowa caucus", "new hampshire primary",
        "enhanced aca", "aca premium",
        "affordable care act",
        "daniel penny", "will penny be",
        "will mark robinson",
        "will trump invoke", "will biden invoke",
        "will the insurrection",
        # Congressional legislation
        "reconciliation bill", "clarity act",
        "will congress pass", "will the house and senate",
        "be passed by july", "be passed by june",
        "be signed into law", "signed into law",
        "reconciliation pass", "budget reconciliation",
        # US election-specific patterns
        "win az-07", "win az-0", "win fl-", "win mn-", "win tx-",
        "flip in 2024", "flip the state", "will fl flip",
        "win by less than 10%", "win by more than 10%",
        "win by between", "win by less than",
        # More US political figures
        "randy fine", "susan crawford", "george bush speak",
        "george w. bush speak", "will jeb bush",
        "jan 6", "january 6",
        "fbi agent be charged", "fbi agent charged",
        # NYC/local politics
        "margin of victory: mamdani", "mamdani vs prop",
        "nyc ballot", "nyc voter",
        # Health regulation / bans
        "america ban zyn", "ban zyn", "zyn ban", "zyn nicotine",
        "will zyn",
        # NYC rent / housing
        "mamdani freeze", "freeze nyc rents", "freeze rents",
        # Trump cabinet confirmation (by name)
        "mehmet oz confirmed", "oz confirmed as medicare",
        "oz as cms administrator",
        # Secret Service / director
        "director of secret service", "secret service director",
        # ICE / immigration enforcement
        "ice shooter", "ice detain", "ice arrest",
        # Drone mysteries (US domestic)
        "new jersey drones", "nj drones",
        # McDonald's reward
        "mcdonald's worker", "mcdonalds worker reward",
        # Senate control
        "which party will control the senate",
        "control the senate", "control the house",
        "which party will control",
        # Speaker of the House
        "mike johnson out as speaker", "next us speaker",
        "us speaker", "speaker be elected",
        "out as speaker",
        # DNC events
        "mass arrests at dnc", "arrests at dnc",
        # Border encounters
        "120k border", "border encounters in",
        "border patrol encounters",
        # Mamdani NYC mayor
        "mamdani opens", "city-owned grocery",
        # Dan Bongino
        "dan bongino",
        # Homeland Security funding
        "department of homeland security receive",
        # Karen Read trial
        "karen read",
        # Comey
        "comey jailed", "comey arrested",
        # Air Force One (Politics-US angle)
        "new air force one in",
        # Gambling deductions
        "gambling loss deductions",
        # Ghislaine / FBI (US context)
        "will ghislaine", "ghislaine",
        # New arrests
        "new arrests in the",
        # US gas (Economy angle already added)
        # The Squad primaries
        "members of the squad", "the squad lose",
        # Walz (VP candidate)
        "walz ", "walz and vance", "walz debate",
        # Hillary Clinton
        "hillary clinton",
        # Jim Jordan speaker race
        "jim jordan", "jim jordan be the next",
        # Harvey Weinstein
        "harvey weinstein",
        # Mahmoud Khalil (Columbia activist)
        "mahmoud khalil",
        # Indoor dining / NYC COVID
        "indoor dining", "indoor dining be prohibited",
        # Georgia runoff
        "georgia runoff",
        # Nancy Guthrie / crime
        "nancy guthrie",
        # SAVE Act
        "save act",
        # Walz/Vance debate (explicit)
        "vance debate on oct", "walz-vance debate",
        # Bill Clinton charged
        "bill clinton charged",
        # Jim Jordan
        "next speaker", "speaker in one ballot",
        # US jobs report (slight variant)
        "will us add more than", "us add more than",
        # Hillary Clinton
        "hillary clinton",
        # Anthropic CEO (US tech/political context)
        "anthropic ceo arrested",
        # Dave Portnoy (Barstool) - pizza reviews
        "portnoy give", "portnoy review",
        # New Orleans jail escapees
        "new orleans escapees",
        # FBI most wanted
        "fbi top ten most wanted", "fbi top 10 most wanted",
        "most wanted fugitive", "fbi most wanted",
        # 538 / FiveThirtyEight politics prediction
        "538 favorite", "fivethirtyeight",
        # Black Woman statue in Times Square
        "black woman statue",
        # Bill Clinton jail
        "bill clinton in jail", "bill clinton charged",
        # Pam Bondi / Bongino / Patel political appointments
        "bondi, bongino", "bongino or patel", "pam bondi",
        # Ye (Kanye West) banned on X
        "ye banned on x",
        # Kristi Noem
        "kristi noem",
        # Van Epps / Catherine Connolly local election
        "van epps win", "connolly win by",
        # Laura Loomer
        "laura loomer",
        # Brooke Rollins
        "brooke rollins confirmed",
        # Kalshi prediction market approval
        "kalshi get approval",
        # Stew Peters
        "stew peters",
        # PepMangione (Luigi Mangione fan account - entertainment?)
        "pepmangione",
        # Zvbear (crypto trader / charged)
        "zvbear",
        # Stephen Miller
        "stephen miller",
        # Karine Jean-Pierre
        "karine jean-pierre", "jean-pierre out",
        # Press Secretary patterns
        "out as press secretary",
        # Russell Vought (OMB Director)
        "russell vought",
        # Feds raid (US legal/political)
        "feds raid",
        # Sean Duffy (Transportation Secretary)
        "sean duffy confirmed",
        # Mike Johnson Speaker patterns (additional)
        "russell vought confirmed",
        # Director of FBI / various agency director
        "director of fbi", "director of the fbi",
        "director of the secret service",
        "director of cia",
        # Will anyone dissent (Fed decision)
        "will no one dissent", "anyone dissent",
        "progressive cities parlay",
        # Buffett + Elon (shareholders meeting)
        "buffett say",
        # Debate viewership
        "will the debate have", "the debate have",
        # John Ratcliffe CIA
        "john ratcliffe", "ratcliffe confirmed as director",
        "director of the cia",
        # Judge Boasberg
        "judge boasberg",
        # ICE unmask
        "ice forced to unmask",
        # US armed forces strikes
        "announced new u.s. armed forces strikes", "strikes against drug boats",
        # Alaska last state called
        "alaska be the last state to be called",
        # IRS taxes
        "irs collect more taxes",
        # Summer tourism
        "us summer tourism", "u.s. summer tourism",
        # Bikinis on X
        "bikinis back on x",
        # Clavicular
        "clavicular charged",
        # FaZe Clan reorganization
        "faze members form",
        # Tyler Robinson (rap beef)
        "tyler robinson charged", "kirk shooting",
        # Port strike
        "east coast port strike", "port strike",
        # Baby name rankings
        "olivia rank #1 among", "liam rank #1 among",
        "rank #1 among girl names", "rank #1 among boy names",
        "rank number 1 among",
        # Associated Press election call
        "associated press declares winner",
        # Abortion on ballot
        "abortion on the 2024 ballot", "abortion on the ballot",
        "abortion on ballot",
        # Wisconsin judge conviction (immigration)
        "wisconsin judge convicted",
        # El Salvador transfers
        "transferred to el salvador", "u.s. citizens transferred",
        "incarcerated u.s. citizens transferred",
        # US jobs (alternate phrasing)
        "will the us loose jobs", "will the us lose jobs",
        "us loose jobs", "us lose jobs",
        "100-150k jobs", "jobs be added in",
        # Abortion Arizona
        "abortion in arizona",
        # US Guadalajara consulate
        "guadalajara consulate",
        # US evacuates consulate
        "evacuates guadalajara",
        # RFK running mate announcements
        "announce aaron rodgers as running mate",
        "announce jesse ventura as running mate",
        "robert f. kennedy jr. announce",
        "kennedy jr. announce someone else",
        # Head of FEMA fired
        "head of fema be fired", "will head of fema",
        # No one drop out first (primary race)
        "will no one drop out first", "no one drop out first",
        # UNRWA funding
        "will us resume unrwa", "us resume unrwa funding",
        # Migrant encounters at border
        "more migrant encounters at border", "migrant encounters at border",
        # Mills flip Platner / Maine Senate primary
        "mills flip platner", "flip platner for maine",
        # Texas House HB 4
        "will the texas house pass hb", "texas house pass hb 4",
        # Kevin McCarthy speaker
        "kevin mccarthy remain speaker",
        # Karen Bass arrest
        "karen bass arrested",
        # Drone detection legislation
        "drone detection legislation",
        # Bill Clinton at DNC
        "will bill clinton speak at the dnc", "will bill clinton attend",
        "bill clinton speak at the dnc",
        # Michael Flynn NSA
        "michael flynn be next national security", "michael flynn next national security",
        # Mark Cuban (political events)
        "mark cuban speak at the dnc", "mark cuban join the america party",
        # Maine AP call
        "will maine be the last state to be called",
        # Jonathan Johnson win
        "jonathan johnson win", "will jonathan johnson",
        # Texas redistricting
        "texas enact a redistricting", "will texas enact a redistricting",
        # Kari Lake Arizona Senate Primary
        "kari lake wins arizona",
        # Chicago Mayor margin
        "chicago mayor margin of victory",
        # Columbia protesters expelled
        "columbia protesters expelled",
        # George W. Bush / Dick Cheney funeral
        "george w. bush attend dick cheney", "will george w. bush attend",
        "dick cheney's funeral", "bill clinton attend dick cheney",
        # George Santos OnlyFans
        "george santos start an onlyfans",
        # Sally Kornbluth MIT president
        "sally kornbluth", "mit president by end",
        # Will Barron speak at RNC
        "will barron speak at the rnc",
        # Kalen DeBoer (Michigan Football coach)
        "kalen deboer be the next", "kenny dillingham",
        # US SSN hack confirmation
        "will the us confirm ssn hack", "us confirm ssn hack",
        # Birthright citizenship ban
        "birthright citizenship ban", "end birthright citizenship",
        # Cabinet confirmations (various)
        "lee zeldin confirmed", "zeldin confirmed as administrator",
        "lee zeldin as", "zeldin as epa",
        "howard lutnick out", "lutnick out as secretary",
        "ej antoni confirmed", "ej antoni as bls",
        "doug collins confirmed", "collins confirmed as secretary of veterans",
        "scott turner confirmed", "scott turner as hud",
        "marco rubio confirmed as secretary", "rubio confirmed as secretary of state",
        "markwayne mullin confirmed", "mullin confirmed as dhs",
        # Rojas abortion case (Texas)
        "rojas guilty in texas", "texas illegal abortion",
        # Mahmoud Reza Banki (CEO of X candidate)
        "mahmoud reza banki",
        # Liz Magill / UPenn
        "liz magill", "upenn president",
        # SVB / bank failures
        "svb depositors", "uninsured svb depositors",
        "silicon valley bank",
        # Bob Menendez
        "bob menendez resign", "menendez resign",
        # Mayorkas impeachment
        "mayorkas impeached",
        # Clarence Thomas
        "clarence thomas impeached",
        # Fetterman
        "fetterman out",
        # Kathy Hochul endorses Mamdani
        "kathy hochul endorse mamdani", "hochul endorse mamdani",
        # Harvard international students
        "harvard international students ban",
        # National Guard Aurora
        "national guard deployed to aurora",
        "national guard to aurora",
        # Minnesota politician fraud
        "any minnesota politician be charged",
        # Nebraska winner-take-all
        "nebraska switch to winner-take-all",
        # Constitutional Convention
        "states call a constitutional convention",
        "constitutional convention before",
        # George Santos
        "george santos start an onlyfans", "george santos onlyfans",
        # Arizona abortion ban
        "arizona abortion ban be repealed",
        # Florida marijuana legalization
        "florida legalize weed", "florida marijuana",
        # Social security checks delay
        "social security checks delayed",
        # BLS payroll data reporting
        "bls stop reporting payroll", "will bls stop",
        # Federal Judge / Operation Metro Surge
        "operation metro surge",
        # Andrew Yang
        "andrew yang join", "andrew yang and",
        # Debate viewership (specific patterns not caught)
        "vp debate have 65m", "vp debate have less than 40m",
        "vp debate have more than",
        # Drag queen at DNC
        "drag queen at dnc",
        # Benh / TN-07
        "will behn win", "behn win tn",
        # DNC speakers
        "charli xcx speak at the dnc", "george clooney speak at the dnc",
        "sean o'brien speak at the dnc",
        # Port of Baltimore
        "port of baltimore reopen",
        # Havana syndrome
        "havana syndrome",
        # AP election call
        "ap calls nyc mayoral primary",
        "ap calls nyc mayoral",
        # Mamdani NYC mayor
        "mamdani make nyc buses free", "mamdani pass the 2% millionaire",
        "mamdani millionaire tax",
        # Mamdani
        "will mamdani",
        # Ciucu (Romania) - actually should be Politics-International
        # but Ciucu = Nicusor Dan rival in Romania
        # Paul Finebaum
        "paul finebaum", "finebaum announces",
        # US fertility rate
        "u.s. fertility rate", "us fertility rate",
        # George Santos
        "george santos",
        # Menswear Guy
        "menswear guy deported",
        # Curtis Sliwa / NYC politics already there via "curtis sliwa"
        # Greta Thunberg US angles
        "will greta thunberg",
        # Musk richest man
        "musk remains richest man",
        # Newsom (without "gavin")
        "newsom appoint", "will newsom",
        # Fani Willis
        "fani willis",
        # Fauci jail / criminal charges
        "fauci jail", "fauci criminal charges",
        # CHIPS Act
        "chips act repealed", "will chips act",
        # Michael Bloomberg NYC mayor
        "michael bloomberg announce", "bloomberg announce nyc mayoral",
        "mike bloomberg endorse",
        # Letitia James charged
        "letitia james be charged", "will letitia james",
        # Rafah border crossing
        "rafah border crossing", "will rafah border",
        # Cory Booker filibuster
        "cory booker break the record", "will cory booker",
        # Bill Clinton say Monica
        "bill clinton say \"monica\"", "clinton say \"lewinsky\"",
        "will bill clinton say",
        # Cornyn flip Paxton (Texas Senate)
        "cornyn flip paxton",
        # Last state called AP (generic)
        "last state to be called by the ap",
        "another state be the last",
        # Debate finish time
        "will the debate finish",
        # DC metro inauguration
        "rides on the dc metro on jan 20", "dc metro on jan 20",
        # Less than 400k rides
        "less than 400k rides",
        # William Clinton at DNC
        "will bill clinton say",
        # Samuel Alito retirement
        "samuel alito announce his retirement", "samuel alito",
        "will samuel alito",
        # Bloomberg endorses Cuomo
        "mike bloomberg endorse cuomo",
        # Baluta (Romania)
        # → Politics-International already handles Romania elections
        # Brian Kelly / Michigan Football
        "brian kelly be the next permanent head coach",
        # Chris Kleiman / Michigan Football
        "chris kleiman be the next permanent head coach",
        # AP calls Pennsylvania
        "ap calls pennsylvania",
        # Lamar Jackson
        "lamar jackson run for a td", "lamar jackson",
        # SAVE America Act
        "save america act becomes law",
        # Nick Fuentes
        "nick fuentes",
        # DK Metcalf trade
        "d.k. metcalf be traded", "dk metcalf be traded",
        # Jordan Love (already added)
        # Jedd Fisch / Michigan Football
        "jedd fisch be the next permanent head coach",
        # 2025-26 College Football champion
        "2025-26 college football champion", "2026 college football champion",
        "college football champion come from the big",
        "college football champion come from the acc",
        # Missouri abortion measure
        "missouri's abortion protection measure", "abortion protection measure",
        # Curfew (Minneapolis already added)
        # EJ Antoni (BLS commissioner)
        "ej antoni",
        # Tyler Robinson (music legal case)
        "tyler robinson released",
        # New Orleans prison escape
        "new orleans escape mastermind", "4 inmates be captured",
        "last man standing", "all inmates captured",
        # Brown + MIT shooter same person (criminal case)
        "brown and mit shooters", "mit shooters confirmed",
        # RFK Jr. running mate
        "announce aaron rodgers as running mate",
        "announce jesse ventura as running mate",
        "kennedy jr. announce someone else as running mate",
        "robert f. kennedy jr. announce",
        # Sean O'Brien (with space after apostrophe)
        "sean o' brien speak at the dnc",
        # Arizona AP call
        "will arizona be the last state to be called",
        "arizona be the last state to be called",
        # New Hampshire primary
        "will nh be the first primary",
        "nh be the first primary",
        # Bryson hole in 1 challenge
        "bryson complete the hole in 1",
        "bryson hole in 1",
        # Kyle Whittingham
        "kyle whittingham",
        # Protestor invades stage at DNC
        "protestor invades stage at dnc", "invades stage at the dnc",
        # Mariann Budde (DC Bishop)
        "mariann budde",
        # Deport migrants to El Salvador
        "will the u.s. deport illegal migrants to el salvador",
        "deport illegal migrants to el salvador",
        # Staten Island election
        "win staten island",
        # Army vs Air Force
        "will army beat air force",
        # No release by March 1 (likely about someone not released from prison)
        "no release by march",
        # John Bolton in jail
        "john bolton in jail",
        # Steve Bannon jail
        "steve bannon jail", "steve bannon",
        # Virginia House of Delegates
        "virginia house of delegates",
        # Sanction UK
        "will the us sanction uk",
        # Minnesota shooting suspect
        "vance boelter", "shooting suspect captured",
        "vance boelter captured",
        # Washington vs Washington State
        "washington beat washington state",
        # 9/11 inside job
        "9/11 an inside job",
        # NYC congestion pricing
        "nyc congestion pricing",
        # Forbes 30 Under 30
        "forbes 30 under 30",
        # WGA strike
        "will the wga strike end", "wga strike end",
        # Comey
        "comey jailed", "comey arrested",
        # Andy Kim NJ Senate
        "andy kim win new jersey", "andy kim",
        # Shane Steichen fired
        "shane steichen get fired", "will shane steichen",
        # Sherrone Moore (Michigan football)
        "sherrone moore",
        # John Daghita arrested
        "john daghita",
        # NSA employees fired (sexting)
        "nsa employees fired", "work chat sexting",
        # New Year's Eve ball
        "new year's eve ball not drop", "new year's eve ball",
        # Shannon Sharpe ESPN
        "shannon sharpe fired", "shannon sharpe",
        # Head of FEMA
        "head of fema be fired",
        # No one drop out first (primary race 2024)
        "will no one drop out first",
        # Brad Lander arrested / released
        "brad lander released", "brad lander",
        # Federal Judge / Shelby Park
        "feds cut the razor wire in shelby park", "razor wire in shelby park",
        # Jonathan Jonhnson (typo in question)
        "will jonathan jonhnson win",
        # Barron (at DNC/RNC)
        "barron launch a coin",
        # IRL curfew (LA/Minneapolis)
        "curfew in minneapolis-saint paul",
        # Drone detection legislation
        "drone detection legislation",
        # Karen Bass arrest
        "karen bass arrested",
        # Kevin McCarthy speaker
        "kevin mccarthy remain speaker",
        # Texas redistricting
        "texas enact a redistricting law",
        # Big Game most viewed (Super Bowl)
        "the 2026 big game be",
        # US Intel stake (tech-economics)
        "u.s. take a stake in intel",
        # Columbia protesters expelled
        "columbia protesters expelled",
        # VP / presidential debate viewers
        "vp debate have 40", "vp debate have 45", "vp debate have 50",
        "live audience at walz", "live audience at walz/vance",
        # Columbia protest cleared
        "columbia protest cleared",
        # Baluta (Romania, but relevant to US election context? No → Politics-International)
        # AP calls Georgia/Michigan (election)
        "ap calls georgia", "ap calls michigan",
        # Newsom Dem pres nominee odds
        "newsom dem pres", "odds of newsom",
        # Scott Bessent
        "scott bessent",
        # NYC nurses strike
        "nyc nurses strike",
        # Rand Paul America Party
        "rand paul join the america party",
        # Matt Patricia / Michigan Football coaches
        "matt patricia be the next permanent head coach",
        "biff poggi be the next permanent head coach",
        "jeff brohm be the next permanent head coach",
        # Fighting Oligarchy rally / Bernie
        "fighting oligarchy rally", "bernie's appearance at the",
        # Keith Kellogg NSA
        "keith kellogg be next national security", "keith kellogg",
        # Witkoff
        "witkoff in qatar", "steve witkoff in",
        # Ocasio-Cortez endorse
        "ocasio-cortez endorse",
        # Boelter (just surname - Minnesota shooting suspect)
        "suspect boelter", "boelter still on the run",
        # Al Green censured (TX Congressman)
        "al green censured", "rep. al green",
        # House member censured
        "another house member censured", "house member censured",
        # Clarence Thomas
        "clarence thomas",
        # Martin Nowak out at Harvard
        "martin nowak out as harvard",
        # NYT banner headline (political news tracking)
        "nyt banner headline", "1 nyt banner headline", "2 nyt banner headlines",
        # Adelita Grijalva sworn in
        "adelita grijalva be sworn in", "adelita grijalva",
        # Bernie endorses Kshama Sawant
        "bernie endorse kshama sawant", "kshama sawant",
        # Dave Canales fired (NFL coach but Politics-US context)
        # actually Sports-NFL
        # Special counsel Clarence Thomas
        "special counsel investigates clarence",
        # Bernie say "Working Class"
        "will bernie say", "bernie say \"working class\"",
        # Weed rescheduled
        "weed be rescheduled", "will weed be rescheduled",
        # Lab-grown meat ban
        "bans lab-grown meat", "another state bans lab-grown",
        # Confederate Memorial at Arlington
        "confederate memorial at arlington",
        # Turkey Pardon
        "thanksgiving turkey pardon", "turkey audibly gobble",
        # Tim Pool subpoenaed
        "tim pool subpoenaed",
        # EPA most efficient
        "environmental protection agency be most efficient",
        "department of education be most efficient",
        "general services administration be most efficient",
        # New Popular Front (France)
        # → Politics-International, not US
        # VP debate viewers (more variants)
        "vp debate have 55", "vp debate have 60",
        # Gretchen Whitmer
        "gretchen whitmer say",
        # Larry David at DNC
        "larry david speak at the dnc",
        # Roy Cooper (NC Senate)
        "roy cooper announce nc senate", "roy cooper",
        # Fred Fleitz (NSA nominee)
        "fred fleitz",
        # Columbia resumes classes
        "columbia resumes in-person classes", "columbia resume in-person",
        # Dianne Feinstein resign
        "dianne feinstein resign", "feinstein resign",
        # Melania at UN
        "will melania say",
        # Shane Gillis SNL
        # (actually this is Entertainment, but covering here for Politics context)
        # Lauren Chen
        "lauren chen subpoenaed", "lauren chen",
        # Robin DiAngelo
        "robin diangelo",
        # Office of Personnel Management efficiency
        "office of personnel management be most efficient",
        "be most efficient on march 31",
        # Mark Robinson (NC Governor)
        "mark robinson sexual misconduct", "mark robinson nazi", "mark robinson",
        # CECOT / 60 Minutes story
        "cecot story",
        # Sheng Thao (Oakland mayor)
        "sheng thao indicted", "sheng thao",
        # UAW strike
        "uaw strike end", "will the uaw strike",
        # Chris Christie charged
        "chris christie charged",
        # Jewish tunnel in NYC
        "another jewish tunnel in nyc", "jewish tunnel in nyc",
        # 5 inmates captured
        "5 inmates be captured",
        # Harry Sisson (Biden supporter on X)
        "harry sisson apologize",
        # PredictIt new market
        "predictit create a new market",
        # Weed rescheduled (already added earlier)
        # AI said during Robinhood stream
        "ai\" be said during the robinhood stream",
        "ai be said during the robinhood",
        # ICE detainers (immigration enforcement market)
        "detainers lodged in next ice update",
        "detainers lodged in the next ice update",
        "or more detainers lodged",
        "detainers lodged",
        # Kathy Hochul State of the State
        "kathy hochul say",
        # Cramer at TBPN show
        "cramer say",
        # Bush at Cheney's memorial
        "will bush say",
        # Gillis at ESPYs (Entertainment/Politics crossover - note: also in Entertainment but adding here)
        "will gillis say",
        # California Prop 26 / Prop 27 (sports betting ballot props)
        "prop 26: will california legalize sports betting",
        "prop 27: will california legalize",
        "will california legalize sports betting on tribal lands",
        "will california legalize online sports betting",
        # Colorado sex work decriminalization
        "colorado bill to decriminalize sex work",
        # Florida redistricting
        "florida enact a redistricting law",
        # Virginia abortion
        "virginia abortion protection amendment",
        # Mamdani as NYC mayor
        "mamdani removes jessica tisch", "mamdani removes",
        "zohran mamdani",
        # Stacey Plaskett
        "stacey plaskett out as virgin islands",
        # Tony Gonzalez
        "tony gonzalez out as us rep",
        # Blue tsunami / blue wave
        "blue tsunami in 2026",
        # NYC snow/rain (Science-Climate? adding to Politics-US since these are NYC policy-adjacent)
        # DRAIN THE SWAMP ACT
        "drain the swamp act",
        # El Mencho (cartel leader → Geopolitics)
        # Aleksandar Vucic → Politics-International (already there)
        # Rumeysa Ozturk (Turkish student at Tufts deported)
        "rumeysa ozturk be deported", "rumeysa ozturk",
        # Deport migrants to Argentina
        "will the us deport illegal migrants to argentina",
        # 538 accuracy
        "538 call 43 states", "538 call 44 states", "538 call 45 states",
        "538 call 46 states", "538 call 47 states", "538 call 48 states",
        "538 call 49 states", "538 call all 50 states",
        "538 call fewer than 43",
        # NYC crime
        "nyc crime up this week",
        # NY income tax
        "nyc give migrant families $10,000",
        # NYC precipitation
        "nyc record precipitation on",
        # White Christmas
        "will detroit have a white christmas", "will philadelphia have a white christmas",
        "will st. louis have a white christmas", "will new york city have a white christmas",
        "will washington d.c. have a white christmas",
        # Prop 26/27 patterns
        "legalize sports betting on tribal",
        "legalize online sports betting",
        # Senate vacancy
        "senate vacancy in pennsylvania",
        # Robinhood stream (Polymarket-related shows)
        "during the robinhood stream", "during the robinhood",
        "said during the robinhood",
        # Wisconsin gender language
        "wisconsin switch state laws to gender neutral",
        # Harvard applicants
        "harvard get fewer applicants",
        # Columbia commencement
        "columbia be the next university to cancel commencement",
        "columbia may 15 graduation ceremony cancelled",
        "no commencement cancelations",
        "will the next university to cancel commencement",
        "will harvard be the next university to cancel",
        "will nyu be the next university to cancel",
        "will yale be the next university to cancel",
        "will ucla be the next university to cancel",
        "will wisconsin be the next university to cancel",
        # Giuliani
        "giuliani appear in court for arizona",
        # Menendez
        "menendez announce resignation",
        # Actblue
        "actblue raises over",
        # Katie Porter
        "katie porter drops out of the ca gov",
        # PredictIt trading
        "will predicti still allow trading",
        "will predictit still allow trading",
        "predictit still allow trading",
        # Bond lowered for teen stabbing
        "bond lowered for teen stabbing",
        # MIT faculty plagiarism
        "mit faculty lose their job",
        # Ohio OSB
        "ohio revoke any osb license",
        # Saylor
        "saylor say", "during his strategy world",
        # TBPN Cramer
        "during tbpn on december", "tbpn on december",
        # RNC primary debate word-counting
        "in the 3rd rnc primary debate", "in the 4th rnc primary debate",
        "in the 2nd rnc primary debate",
        # Fetterman and Oz debate
        "fetterman and oz debate",
        # Mike Lindell MN governor
        "mike lindell announce run for minnesota governor",
        "mike lindell",
        # Jamie Dimon president
        "jamie dimon announce he is running for president",
        "jamie dimon",
        # Cabinet / Secretary nominations
        "julie su", "sean patrick maloney", "andy levin",
        "next u.s. secretary of labor", "secretary of labor",
        # University presidents
        "martha pollack", "peter salovey", "neri oxman's mit degree",
        # Media / NPR
        "katherine maher",
        # Kevin McCarthy House
        "kevin mccarthy resign", "kevin mccarthy resignation",
        # Illinois governor / politicians
        "jb pritzker", "pritzker arrested",
        # National Security Advisor
        "ezra cohen", "national security advisor",
        # Endorsements
        "bernie endorse",
        # Miami mayoral
        "eileen higgins",
        # Trans bathroom bill
        "nancy mace's trans bathroom", "trans bathroom bill",
        # Larry Summers
        "larry summers in jail",
        # Travel bans
        "us travel ban for china",
        # Immigration enforcement
        "court temporarily allows texas to arrest migrants",
        "arrest migrants",
        # Indictments / charges
        "jackson hinkle",
        "joe kent charged",
        # California primary races
        "ca-17 primary", "ca-22 primary", "ca-30 primary",
        "replace feinstein",
        "lateefah simon", "barbara lee replace", "holly mitchell replace",
        "angela glover blackwell", "shirley weber replace",
        "courtney najera", "ritesh tandon", "ha phan advance",
        "ro khanna advance", "nicholas finan advance",
        "jasmeet bains", "rudy salas advance",
        # Congress bills becoming law
        "smithsonian women's history",
        "shower act become law",
        "self drive act become law",
        "ai-chip export licensing become law",
        "data center utility cost protection become law",
        "export-control chip security become law",
        # Clinton
        "bill clinton arrested", "bill clinton divorce",
        "bill clinton's remarks not air", "hillary's remarks not air",
        # Ken Paxton
        "ken paxton drop out",
        # New Orleans prison escape
        "new orleans inmate captured",
        "another new orleans inmate captured",
        "jermaine donald be captured", "antoine massey be captured",
        "lenton vanburen be captured", "corey boyd be captured",
        "derrick groves be captured", "leo tate be captured",
        "david huerta released from custody",
        "6 inmates be captured", "7 inmates be captured",
        "8 inmates be captured", "9 inmates be captured",
        "10 inmates be captured",
        # IL Dem House primaries
        "illinois dem house incumbent",
        "will any illinois dem",
        # Bernie special endorsements
        "bernie endorse alan grayson", "bernie endorse james talarico",
        "bernie endorse zach wahls",
        # DC Airport
        "dc airport ground stop",
        # Greg Bovino
        "greg bovino fired",
    ]),
    ("Politics-International", [
        "prime minister", "chancellor", "macron", "zelensky", "zelenskyy",
        "putin", "xi jinping", "modi", "merkel", "scholz", "sunak",
        "election", "referendum", "parliament", "vote", "candidate",
        "president of", "presidential", "political party",
        "conservative", "labour party", "liberal party",
        "french election", "german election", "uk election",
        "british election", "canadian election", "australian election",
        "japanese election", "indian election", "korean election",
        "brazilian election", "mexican election",
        # Government formation
        "form the next", "form a coalition", "form a government",
        "next government", "coalition government", "next coalition",
        "mayor of", "next mayor", "win by more than",
        # Party names
        "cdu/csu", "cdu ", "csu ", "spd ", "fdp ", "afd ",
        "greens coalition", "labor party", "labour party",
        "socialist party", "conservative party",
        # Leaders
        "albanese", "trudeau", "starmer", "tusk", "meloni",
        "erdogan", "lula", "milei", "bolsonaro", "yoon",
        "kim jong", "abe ", "kishida", "fumio", "kishida",
        "draghi", "le pen", "marine le pen", "mélenchon",
        "farage", "reform uk",
        # Country-specific elections/politics
        "bucharest", "romanian", "romania election",
        "french president", "german chancellor",
        "dutch prime minister", "swedish election",
        "polish election", "hungarian election",
        "taiwanese election", "south korean election",
        "georgian election", "moldovan election",
        "first leader out", "next leader out",
        "win the next election", "general election",
        "snap election", "early election",
        "will win the presidency",
        # German coalition parties
        "will the left be part of", "will the greens be part of",
        "will the fdp be part of", "will the afd be part of",
        "will the spd be part of", "will the cdu be part of",
        "be part of the next german government",
        "be part of the next government",
        "bundestag", "bsw ", "poilievre",
        "leader be out", "no leader be out",
        # Dutch coalition/government markets (high volume on Polymarket)
        "pvv ", "vvd ", " d66", "cda ", " gl/pvda", "pvda ", "ja21",
        "next dutch government", "dutch coalition", "dutch government",
        "nicusor dan", "dan win", "calin georgescu",
        "hungarian prime minister", "orban", "viktor orban",
        "giorgia meloni", "pedro sanchez", "sanchez resign",
        "mark rutte", "geert wilders",
        "to lam", "vietnamese communist party",
        "south korean president", "impeached in",
        "mark carney", "carney lose",
        "george simion", "karol nawrocki",
        "new pope", "pope ", "papacy", "next pope",
        "pietro parolin", "tagle ", "luis antonio",
        "us-china trade", "china trade deal", "trade deal before",
        "rafal trzaskowski", "trzaskowski", "seguro ",
        "will the us not strike", "strike another country",
        "keon-hee", "lee jae-myung", "jae-myung", "yoon suk",
        "rodrigo paz", "kast win",
        "bernard arnault", "arnault",
        "recognize palestine", "us recognize",
        # Greek presidential candidates (50 Polymarket markets)
        "next greek president", "greek president",
        "kostas tasoulas", "kostas kyriakou", "katerina sakellaropoulou",
        "kostas karamanlis", "panagiotis pikrammenos",
        "christos rammos", "lina mendoni",
        # Trade deals
        "trade deal with south korea", "trade deal with the eu",
        "trade deal with japan", "trade deal with vietnam",
        "trade deal with india", "trade deal with australia",
        "trade deal with china", "trade deal with the united kingdom",
        "trade deal with mexico", "trade deal with canada",
        "trade deal with argentina", "trade deal before",
        "imamoğlu", "imamoğlu released",
        "istanbul mayor",
        # Venezuela / Cuba / Latin America
        "cilia flores", "maduro ", "nicolas maduro", "venezuela ",
        "venezuelan president",
        "diaz-canel", "miguel diaz-canel", "cuba leader",
        "out as leader of cuba",
        # Colombia / Latin America
        "gustavo petro", "petro out",
        "duterte", "ferdinand marcos",
        "park sung-jae",
        # Embassies / diplomatic
        "us embassy in damascus", "embassy in damascus",
        "reopen by",
        # Argentina
        "will argentina dollarize", "argentina dollarize",
        # Korean politics
        "han duck-soo", "lee jun-seok", "jun-seok endorse",
        "yoon suk-yeol", "yoon suk yeol", "south korean",
        "republic of korea", "korean national assembly",
        "han duck", "duck-soo", "duck soo",
        # Indian elections/politics
        "nda win", "nda wins", "will bjp", "bjp win",
        "indian national congress", "rahul gandhi",
        "modi win", "narendra modi",
        # Australian elections / coalition government
        "liberal-national coalition", "liberal–national coalition",
        "australian labor", "australian liberal",
        "coalition win by", "coalition win less",
        "coalition win between", "no coalition",
        # Pakistan / India international tensions
        "india strike pakistan", "pakistan tri-series",
        "will india invade", "will pakistan",
        # International recognition
        "recognize somaliland", "another country recognize",
        "recognize as a state",
        # Deepfake legislation
        "ban sharing deepfake", "deepfake nude",
        "deepfake legislation",
        # French PM / coalition
        "bayrou", "bayrou out", "out as french pm",
        "francois bayrou",
        # Iran president
        "pezeshkian", "masoud pezeshkian",
        # Australian politics
        "peter dutton", "dutton lose", "dutton win",
        "teal candidates", "australian election",
        # South Korean politics (additional)
        "kweon seong-dong", "choo kyung-ho",
        "kim keon hee", "kim keon-hee",
        # Canadian Green Party / BC politics
        "green party win a seat in british columbia",
        # Nobel Peace Prize
        "nobel peace prize", "win the nobel peace",
        # Paetongtarn Shinawatra (Thailand PM)
        "paetongtarn shinawatra", "shinawatra out as pm",
        # Jorge "Tuto" Quiroga (Bolivia)
        "tuto quiroga", "quiroga win by",
        # Alexandre de Moraes (Brazil)
        "alexandre de moraes", "de moraes jail",
        "judge moraes arrested", "brazilian judge moraes",
        # Andrii Yermak (Ukraine)
        "andrii yermak", "yermak arrested",
        # Blue Bloc context already added
        # Pope election (next pope)
        "will the next pop be elected", "next pop be elected",
        "next pope be elected",
        # Martial law South Korea
        "martial law in south korea",
        # Lee Sang-min (South Korea)
        "lee sang-min",
        # Germany state of emergency
        "germany declare a state of emergency",
        # Lee Jong-seop (South Korea)
        "lee jong-seop",
        # Jorge Quiroga (Bolivia)
        "jorge quiroga", "tuto quiroga",
        # China-Japan diplomatic
        "china and japan sever", "japan sever diplomatic",
        "north and south korea engage", "north korea engage",
        # France visa
        "france loses visa-free",
        # Slovenia wins context (international competition)
        "will slovenia win",
        # US-Saudi security
        "us x saudi security agreement",
        # Blue Bloc (Danish politics)
        "blue bloc win", "blue bloc",
        # Lindsey Vonn / Winter Games
        "lindsey vonn",
        # Zapatero (Spain)
        "zapatero arrested", "rodriguez zapatero",
        # Sarkozy (France)
        "nicolas sarkozy", "sarkozy released",
        # Jagmeet Singh (Canada NDP)
        "jagmeet singh",
        # Hamad bin Isa (Bahrain)
        "hamad bin isa al khalifa",
        # Austrian politics
        "will austria win",
        # Swiss politics
        "will switzerland win",
        # Portugal elections
        "will portugal win",
        # Hwang Kyo-ahn (South Korea)
        "hwang kyo-ahn",
        # Jara (Chile)
        "will jara win", "jeannette jara", "jara and jose",
        "jose antonio kast", "kast advance to",
        # Irakli Kobakhidze (Georgia PM)
        "irakli kobakhidze", "kobakhidze out",
        # Cuba
        "cuban regime falls", "cuba regime",
        # Nicolas Maduro parallel (Edmundo González)
        "edmundo gonzalez",
        # Bulgarian government no-confidence
        "bulgarian government no-confidence",
        # Marwan Barghouti (Palestinian politician)
        "marwan barghouti released", "marwan barghouti",
        # Ciucu / Romanian politics
        "will ciucu win", "ciucu win by",
        # Unidad por Chile
        "unidad por chile", "unidad por",
        # Brazil STF / Alexandre de Moraes / politics
        "any brazil stf justice", "brazil stf justice",
        "stf justice removed",
        # Cho Tae-yong (South Korea)
        "cho tae-yong in jail",
        # Red Bloc (Denmark)
        "red bloc win by", "will the red bloc",
        # National Rally (France)
        "national rally win less than", "national rally win 175",
        "national rally win 200", "national rally win",
        # María Corina Machado (Venezuela)
        "maria corina machado arrested", "corina machado arrested",
        "maría corina machado",
        # South Korea capital move
        "south korea move its capital to sejong",
        "south korea move its capital",
        # BRICS new member
        "brics add a new member", "brics add new member",
        # Marco Rubio China visit (already in Geopolitics? Let's also add here)
        # will austria win -> Soccer not International (but we have it in both)
        # Izquierda Ecologista (Chile)
        "izquierda ecologista popular", "hold the most seats in the chamber",
        # Izquierda / Chilean coalition
        "chamber of deputies after",
        # Australian donation campaign (charity)
        "australian hero donation campaign",
        # Paul Finebaum Senate (Alabama)
        "paul finebaum announces alabama senate",
        # Salvadoran drug lord extradition
        # already in Geopolitics / Politics-US
        # John Rustad (BC Conservative party leader)
        "john rustad out as leader of the opposition", "john rustad",
        # Thomas Massie / America Party
        "thomas massie join the america party",
        # Rachel Reeves UK politics
        "rachel reeves leave", "rachel reeves",
        # Steve Witkoff NSA
        "will steve witkoff be next national security", "steve witkoff",
        # Newsom appoint black woman as Feinstein replacement
        # (Politics-US, already there via "gavin newsom" → caught? Let me check)
        # "will newsom appoint" → Newsom is in Politics-US
        # Brian Wilson / Fauci → Politics-US
        "will fauci wear a mask",
        # NDP member appointed to Canadian cabinet
        "ndp member appointed to the canadian cabinet",
        # Blue wave
        "blue wave in 2026",
        # Shehbaz Sharif (Pakistan PM)
        "shehbaz sharif out", "shehbaz sharif",
        # Evelyn Matthei (Chile)
        "evelyn matthei", "matthei and johannes kaiser",
        # Bulgarian no-confidence
        "bulgarian government no-confidence",
        # Red Bloc (Bulgaria/Romania)
        "red bloc win by",
        # National Rally (France)
        "national rally win",
        # Abdallah Ocalan (Kurdish leader)
        "abdallah ocalan", "ocalan be freed",
        # New French government
        "new french government formed", "french government formed",
        # Liberals lead by (Canada)
        "liberals lead by more than",
        # Oh Se-hoon
        "oh se-hoon in jail",
        # John Brennan arrested
        "john brennan arrested",
        # Jia Yueting
        "jia yueting enter mainland china", "jia yueting",
        # French debt downgrade (additional)
        "another france debt downgrade",
        # Baluta (Romania election)
        "baluta win by", "will baluta win",
        # Medina win by (Argentina/Chile politics)
        "will medina win by", "medina win by",
        # EDL declared terrorist (UK far-right group)
        "edl declared terrorist",
        # Rand Paul America Party
        "rand paul join the america party",
        # Liberals lead by (Canada elections) - more variants
        "liberals lead by 1", "liberals lead by 2", "liberals lead by 3",
        "liberals lead by 4", "liberals lead by 0",
        # Aleksandar Vucic (Serbia president)
        "aleksandar vucic out as serbian president",
        # Armenia Zangezur corridor
        "armenia agrees to establish zangezur",
        # Edi Rama (Albania PM) - also in Economics as fallback
        "edi rama out as albania pm",
        # Jang Dong-hyeok
        "jang dong-hyeok out as ppp leader",
        # Nechirvan Barzani (Kurdistan)
        "nechirvan barzani out as kurdistan",
        # Republika Srpska independence
        "republika srpska declares independence",
        # Daniel Noboa (Ecuador president)
        "daniel noboa win by", "will daniel noboa win",
        # Claudia Vanessa Dobles (Costa Rica)
        "claudia vanessa dobles camargo win", "claudia vanessa dobles",
        # José Miguel Aguilar Berrocal
        "aguilar berrocal win", "jose miguel aguilar berrocal",
        # Juan Carlos Hidalgo Bogantes
        "juan carlos hidalgo bogantes win",
        # Álvaro Roberto Ramos Chaves
        "alvaro roberto ramos chaves win",
        # Luisa González (Ecuador)
        "luisa gonzalez win by",
        # Yves François Blanchet (Bloc Québécois)
        "yves francois blanchet out as leader of bloc",
        # Zimbabwe
        "zimbabwe president mnangagwa out",
        # Péter Magyar sextape
        "péter magyar sextape",
        # Ángela Aguilar already in Entertainment
        # Carney visit Halifax
        "carney visit halifax",
        # Lucie Castets (French PM candidate)
        "lucie castets", "castets appointed as french pm",
        # Fidesz-KDNP (Hungary)
        "fidesz-kdnp", "fidesz",
        # Puigdemont (Catalonia)
        "puigdemont arrested", "carles puigdemont",
        # New Popular Front (France)
        "new popular front win",
        # Turkish 2nd round turnout
        "turkish 2nd round turnout",
        # Kshama Sawant (Seattle)
        # Note: "bernie endorse kshama sawant" is in Politics-US; this is local
        # Yuli Edelstein (Israel/Likud)
        "yuli edelstein leave likud",
        # Saudi Arabia sell oil in Yuan
        "saudi arabia agree to sell oil in yuan", "sell oil to china in yuan",
        # Georgescu (Romania)
        "georgescu released from custody",
        # Yulia Navalnaya
        "yulia navalnaya arrested",
        # SMER / Slovakia
        "smer win a plurality", "smer-sd",
        # Luís Marques Mendes (Portugal)
        "luís marques mendes", "luis marques mendes",
        # NDA (India)
        "will the nda lose",
        # Alberta separatism
        "will alberta join the us", "alberta join the us",
        # British Pound
        "will the british pound be below",
        # Peter Magyar
        "péter magyar sextape", "peter magyar sextape",
        # Another party win seats (parliamentary elections)
        "another party or independent win the most seats",
    ]),
    ("Esports", [
        " lol ", "lol:", "league of legends", "dota 2", "cs:go", "csgo",
        # In-game events (LoL, DotA)
        "any player rampage", "any player ultra kill", "any player double kill",
        "slay a dragon", "slays a dragon", "slay baron nashor", "baron nashor",
        "kill handicap", "most kills", "most towers",
        "valorant", "overwatch", "t1 ", "fnatic", "navi ", "cloud9",
        "faze clan", "team liquid", "esports", "worlds 2024", "worlds 2025",
        "worlds 2026", "gen.g", "kt rolster", "team vitality",
        "nip ", "heroic", "virtus.pro", "g2 ", "evil geniuses",
        "team spirit", "liquid ", "sentinels", "100 thieves",
        "counter-strike", "starcraft", "hearthstone", "rocket league",
        "pubg", "apex legends", "fortnite tournament",
        "lck ", "lcs ", "lpl ", "vct ", "blast premier",
        "iem ", "major championship", "esl pro",
        # Mobile/Other Esports
        "honor of kings", "hok:", " hok ",
        "rainbow six siege", "rainbow six:", "r6 siege",
        "mobile legends", "mlbb", "mpbl",
        "pubg mobile", "free fire", "garena",
        "wild rift", "teamfight tactics", "tft:",
        "cod mobile", "call of duty mobile",
        "deadlock:", "marvel rivals",
        # Gaming awards
        "steam awards", "game awards",
        "best game of", "best multiplayer", "better with friends",
        # Specific CS2 pro player names
        "zywoo", "s1mple", "kscerato", "donk ", "sh1ro ", "m0nesy",
        "molodoy", "vitality dominates",
        # Specific esports team names (CS2/DotA)
        "natus vincere", "navi vs", " navi to",
        "9ine to win", "gamerlegion", "team nemesis",
        "pgl astana", "pgl cluj", "pgl lausanne",
        "iem cologne", "iem katowice", "blast premier",
        "esb esports", "ewc cs2", "ewc dota",
        "hero jiujing", "betboom team",
        "gaimin gladiators", "team spirit vs",
        "aurora gaming", "nouns esports",
        # HLTV awards (CS2)
        "hltv top 20", "hltv award", "hltv igl", "hltv rookie",
        "hltv skin of the year", "hltv closer",
        # Chess
        "dommaraju gukesh", "world chess", "chess masters",
        "classical chess", "rapid chess", "blitz chess",
        "chess championship", "candidates tournament",
        "magnus carlsen", "carlsen vs", "fabiano caruana",
        "hikaru nakamura", "ding liren", "ian nepomniachtchi",
        "chess olympiad", "chess960",
        # In-game DotA 2 market formats
        "first blood in game", "beat roshan", "destroy barracks",
        "odd/even total", "map 1: odd", "map 2: odd", "map 3: odd",
        "map 1: both teams", "map 2: both teams", "map 3: both teams",
        "game 1: both teams", "game 2: both teams", "game 3: both teams",
        "game 1: ends in", "game 2: ends in", "game 3: ends in",
        "game 4: ends in", "game 5: ends in",
        "ends in daytime", "ends in nighttime",
        "game 1: any player", "game 2: any player", "game 3: any player",
        "series: most inhibitors", "series: most nashors", "series: most towers",
        "most inhibitors?", "most nashors?",
        "blast.tv",
        # CS2 market formats
        "total rounds over/under", "total rounds o/u",
        "rounds over/under", "map 1: total",
        # Generic esports round/map betting
        "any player in game", "hype up or down",
        # The MongolZ (CS2 team)
        "mongolz", "the mongolz",
        # Valve / CS2 map pool
        "valve add cache", "cache to the map pool", "add cache to",
        # FISSURE tournament
        "fissure playground",
        # LoL MSI (Mid-Season Invitational)
        "msi playoffs", "msi finals", "msi semifinal",
        "bilibili gaming", "anyone's legend",
        # Ex-FaZe members / FaZe reorganization
        "ex-faze members", "faze members form", "faze reformation",
        "faze clan members",
        # CS2 streamers
        "ohnepixel",
        # Another team win ESL Challenger Atlanta
        "will another team win esl", "another team win esl challenger",
        "esl challenger atlanta",
        # Will Hikaru or Hans (chess)
        "hikaru or hans", "hans win 3rd place",
        "scc 2024", "speed chess championship",
        # Vachier-Lagrave (chess)
        "maxime vachier-lagrave", "vachier-lagrave",
        # Valve CS2 operation (first operation)
        "first cs2 operation",
        # Match Point Finals (Dota 2 / esports tournament)
        "match point finals", "advance to the match point",
        # DreamLeague
        "dreamleague", "dream league",
        # Nodirbek Abdusattorov (chess)
        "nodirbek abdusattorov",
        # Grand Chess Tour
        "grand chess tour finals", "grand chess tour",
        # Jan-Krzysztof Duda (chess)
        "jan-krzysztof duda qualify",
        # FIDE World Chess Championship
        "fide wcc", "fide world chess",
        # VGC Master (Pokemon Video Game Championship)
        "vgc master", "2025 vgc",
        # Supernova 2026 (esports tournament)
        "supernova 2026", "kautkaili win supernova",
        # HLTV awards (more specific)
        "hltv team of the year", "hltv opener of the year",
        "hltv awper of the year", "hltv anchor of the year",
        "hltv coach of the year",
        # LoL MSI 2026 / CBLOL
        "qualify to msi", "msi 2026", "cblol cup",
        "win msi 2026", "a team from cblol",
        "a team from lcp", "a team from lec",
        # CDL (Call of Duty League)
        "optic texas major", "optic texas win",
        "dreamhack major", "cdl regular season",
        "los angeles thieves", "toronto koi", "miami heretics",
        "boston breach", "faze vegas",
        # CS2 tournaments
        "fl0m's mythical lan", "fl0m",
        "esl challenger katowice",
        # Valorant First Stand
        "first stand 2026", "win first stand",
        "bin win mvp at first stand", "canyon win mvp at first stand",
        "caps win mvp at first stand", "chovy win mvp at first stand",
        "diable win mvp at first stand", "duro win mvp at first stand",
        "kiin win mvp at first stand", "knight win mvp at first stand",
        "ruler win mvp at first stand", "diablo win mvp",
        "lyon win first stand", "win the first stand",
        "mvp at first stand",
        # Founding Fathers Lan (poker/gambling?)
        "founding fathers lan", "h3cz win the founding",
        "faze banks win the founding",
        # Chess tournaments
        "chessk id cup", "chesskid cup", "chessk id",
        "fide grand swiss", "sinquefield cup",
        "superbet chess classic", "superbet chess",
        "wesleylon so win", "wesley so win the 2023",
        "abdusattorov win the chessk", "caruana win the chessk",
        "hikaru win the chessk", "hikaru win the fide",
        "fabiano win the fide",
        "praggnanandhaa rameshbabu win",
        "2025 tech mahindra",
        "alpine sg pipers win", "american gambits win",
        "pbg alaskan knights win",
        # NLC (Nordic League of Legends)
        "nlc 2026", "forsen be the nlc",
        # Content creator esports
        "nocries signs for a pro", "arrowcs get exposed",
        "mattcs get exposed", "furi get exposed",
        "dimawallhacks get exposed", "duwapcs get exposed",
        "psp1g get exposed",
        # Trading competitions (crypto context)
        "pvp trading competition", "aster trading competition",
        "ansem invitational trading", "win the aster trading",
        "win the pvp trading",
        # BB Team / The International (Dota 2)
        "bb team win the international",
        # FaZe roster move
        "will faze make a roster move",
        # FalleN retirement (CS2)
        "will fallen retire",
        # Magnus vs Hans chess (Superbet Poland etc.)
        "will magnus play hans",
        "superbet poland: will magnus",
    ]),
    ("Geopolitics", [
        "russia", "ukraine", "nato", "taiwan", "china invade",
        "iran", "nuclear", "sanctions", "war ", "military", "troops",
        "conflict", "ceasefire", "peace deal", "treaty",
        "north korea", "middle east", "israel", "hamas", "hezbollah",
        "airstrikes", "weapons", "netanyahu", "maduro", "grenell",
        "venezuela", "khamenei", "ayatollah", "palestine",
        # Military operations
        "ground operation", "ground troops", "military operation",
        "strike on ", "strikes on", "strike against",
        "invade ", "invasion", "incursion", "offensive",
        "will strike", "will invade",
        "drone attack", "missile attack", "bombing",
        "regime change", "coup ", "overthrow",
        "submarine", "hormuz", "abraham accords",
        # Territorial/sovereignty
        "greenland", "panama canal", "taiwan strait",
        "south china sea", "crimea", "donbas", "kherson",
        "acquire ", "annex",
        # Regions/conflicts
        "somalia", "yemen", "syria", "iraq ", "afghanistan",
        "sudan", "ethiopia", "myanmar", "haiti",
        "thailand strikes", "india pakistan", "china taiwan",
        "golan heights", "west bank", "gaza",
        "houthi", "hezbollah", "isis ", "isil",
        # Key actors
        "zelensky", "zelenskyy", "kim jong", "ayatollah",
        "bin salman", "mbs ", "xi jinping",
        # Specific oil infrastructure
        "kharg island", "oil terminal be hit",
        # US strikes on specific countries
        "us strikes nigeria", "us strikes iran", "us strikes yemen",
        "us attacks", "american strikes",
        "will us bomb",
        # Finland / peace-related geopolitics
        "finland join nato", "sweden join nato",
        "board of peace",
        # US embassy evacuations
        "evacuates beirut", "evacuates baghdad", "evacuate the embassy",
        "evacuates the", "forces board", "board bella 1", "bella 1",
        # Saudi Arabia deal
        "saudi arabia security guarantee", "saudi security guarantee",
        "security guarantee by",
        # US-EU trade
        "us-eu trade agreement", "us-eu trade deal",
        # Xi visits
        "will xi visit", "xi visit the us", "xi visit the",
        # China-US export controls
        "rare earths export ban", "lift rare earths",
        "rare earth ban",
        # New Jersey drones
        "new jersey mystery drones", "mystery drones",
        # Louvre heist
        "louvre heist",
        # Spain power outage
        "spain power outage",
        # HTS (Hayat Tahrir al-Sham) terror designation
        "hts from terror", "remove hts", "hts terror list",
        # Nord Stream pipeline
        "nord stream pipeline",
        # US-Saudi security
        "us x saudi security",
        "saudi security agreement",
        # China-Japan
        "china and japan sever diplomatic",
        # North-South Korea talks
        "north and south korea", "n.s. korea",
        # EU dissolution
        "eu dissolves", "eu collapse",
        # Greta Thunberg
        "greta thunberg",
        # Martial law (South Korea context)
        "martial law in south korea",
        # Assad (Syria)
        "assad public appearance", "assad",
        # Andrii Yermak (Ukraine)
        "andrii yermak",
        # Prigozhin (Wagner Group)
        "prigozhin", "wagner take moscow",
        # Kadyrov (Chechen Republic)
        "kadyrov",
        # Zhang Youxia (China)
        "zhang youxia",
        # Baglihar Dam (India-Pakistan)
        "baglihar dam",
        # US ally nuke
        "us ally get a nuke", "ally get a nuke",
        # Thailand-Cambodia
        "thailand next strike cambodia", "thailand strike cambodia",
        # Jay-Z feds raid
        "feds raid jay-z",
        # PKK (Kurdistan)
        "pkk removed from", "pkk terror list",
        # Tel Aviv bus attack
        "tel aviv bus bomber", "tel aviv bombing",
        # US seizes oil tankers
        "u.s. forces seize another oil", "forces seize another oil tanker",
        "seize another oil tanker",
        # Cuba regime
        "cuban regime falls",
        # Bahrain king
        "hamad bin isa", "bahrain out as leader",
        # Muslim group / Moscow attack
        "muslim group responsible for moscow",
        # Tsunami (Geopolitics angle - Pacific rim tensions? Actually Science-Climate)
        # Keeping in Geopolitics since it appeared near security events
        "tsunami flooding in san francisco",
        # US-Guadalajara consulate
        "evacuates guadalajara consulate",
        # Withdrawal from EU
        "any country withdraws from eu", "withdraw from eu",
        "withdraws from the eu",
        # Japan PM apology
        "japanese pm apologize",
        # UK Cabinet minister
        "uk cabinet minister resigns",
        # Thailand temple
        "thailand capture preah vihear", "preah vihear temple",
        # US do-not-travel warning (Mexico)
        "do-not-travel warning for jalisco",
        "do-not-travel warning",
        # US embassy events
        "u.s. evacuates jerusalem", "evacuates jerusalem",
        "us evacuates jerusalem",
        # Iran evacuation of Tehran
        "evacuation of tehran", "evacuate tehran",
        # Mystery balloon / surveillance balloons
        "mystery balloon shot down", "new mystery balloon",
        # Egypt-Gaza border
        "egypt open its border for palestinian", "egypt border for palestinian",
        # Bab el-Mandeb Strait (Red Sea)
        "bab el-mandeb strait", "bab el-mandeb",
        # Suez Canal transits
        "container ship transits of suez canal", "suez canal transits",
        "suez canal in q",
        # Shelter-in-place in Mexico
        "shelter-in-place order lifted in jalisco",
        "shelter-in-place order",
        # Saudi Arabia + BRICS
        "saudi arabia accept invitation to join brics",
        # Marco Rubio China visit
        "marco rubio visit china",
        # IDF Chief
        "idf chief eyal zamir", "eyal zamir out",
        # RSF / Kadugli (Sudan)
        "rsf capture kadugli", "kadugli",
        # Mahmoud Abbas
        "mahmoud abbas out", "mahmoud abbas",
        # Joseph Kony
        "joseph kony found", "joseph kony",
        # Malawi VP plane
        "malawi vice president", "malawi vp",
        # US-Cuba economic deal
        "us x cuba economic", "cuba economic deal",
        # Evacuation of US cities
        "evacuates guadalajara", "la curfew enacted",
        # US global leader capture
        "us capture another world leader",
        # Ontario electricity surcharge
        "ontario resume electricity surcharge",
        "ontario electricity surcharge",
        # UNRWA
        "us resume unrwa", "resume unrwa funding",
        # Beirut airport
        "will beirut airport close", "beirut airport",
        # Chinese spy balloon
        "will the chinese spy balloon", "chinese spy balloon",
        # Another South American country bans X
        "another south american country bans x",
        "south american country bans x",
        # US confirms SSN hack
        "will the us confirm ssn hack",
        # State of Emergency in LA (wildfires)
        "state of emergency in la by", "state of emergency in los angeles",
        # Jordan Love IR
        "jordan love placed on ir",
        # US-China trade negotiations
        "will china confirm trade negotiations",
        "china confirm trade negotiations",
        # Maersk Red Sea
        "maersk resume shipping through red sea",
        "maersk resume shipping",
        # Suez Canal / Red Sea shipping (Houthi / Bab el-Mandeb)
        "1k+ container ship transits",
        # US withdraw from WTO
        "us announces withdrawal from wto",
        # American Airlines grounded
        "will american airlines be ungrounded",
        # Ukraine / Yermak (already have "andrii yermak")
        # Marwan Barghouti (already added)
        # Brad Lander (NYC politics - also covered in Politics-US)
        # Moscow attack false flag
        "moscow attack a false flag", "was moscow attack",
        # Khaled Mashal (Hamas leader)
        "khaled mashal public appearance", "khaled mashal",
        # Ecuadorian drug lord Fito
        "ecuadorian drug lord", "fito remain at large",
        # Myanmar / Thailand
        "state of siege declared in chile",
        # Assange
        "u.s. drop charges against assange", "drop charges against assange",
        "charges against assange",
        # Fauci charges
        "fauci criminal charges",
        # RSF / El Obeid (Sudan)
        "rsf capture el obeid", "the rsf capture el obeid",
        # Will Republic of Ireland win
        # Already have Soccer patterns for Ireland? Actually let me add this
        # Bally's New York casino
        # (Economics/Politics-US)
        # Julian Assange
        "julian assange extradited", "assange extradited to us",
        "u.s. drop charges against assange", "drop charges against assange",
        # Pakistan strikes Kabul
        "pakistan strikes kabul", "pakistan strike kabul",
        # RSF capture (Sudan)
        "rsf capture dilling", "will the rsf capture dilling",
        "rsf capture khartoum", "will the rsf capture khartoum",
        # France train attack
        "france train attack",
        # Nepalese government fall
        "nepalese government fall", "will the nepalese government",
        # Suez Canal close
        "will the suez canal close", "the suez canal close in",
        # Marwan Barghouti
        "marwan barghouti",
        # Rsf capture el fasher
        "rsf capture el fasher",
        # Nepal intervention
        "nepal intervention",
        # Country leave BRICS
        "will a country leave brics", "a country leave brics",
        # Transgender athlete (also Science/Politics-US but Geopolitics context)
        "transgender women athlete compete at the 2026 winter games",
        # Mexican cartel drone
        "mexican cartel drone", "us downs a mexican cartel",
        # Internet outages (June 12)
        "june 12 internet outages", "internet outages caused by a hack",
        # "Services Down Parlay" (tech outage)
        "services down parlay",
        # Space weather event
        "major space weather event",
        # Typhoons
        "named typhoons occur in the northwest pacific", "27 named typhoons",
        # Aurora (Dota 2 team) → also in Esports
        # Chase bank explosion
        "chase bank explosion",
        # Republika Srpska
        "republika srpska declares independence",
        # El Mencho (Jalisco cartel leader)
        "el mencho out as leader of jalisco",
        # Guzmán Salazar arrested (cartel)
        "iván archivaldo guzmán salazar be arrested",
        "jesús alfredo guzmán salazar be arrested",
        "juan reyes mejía gonzález be arrested",
        "ricardo ruiz velasco be arrested",
        # Hemedti (Sudan warlord)
        "hemedti out of power",
        # ICC arrest warrant for Sinwar
        "icc issues an arrest warrant for yahya sinwar",
        # Infowars
        "infowars shuttered",
        # Flying objects downed (spy balloon incidents)
        "flying object be downed by the u.s.", "another flying object be downed",
        # F-35 missing
        "the missing f-35 be found",
        # Mystery balloon
        "new mystery balloon", "will the new mystery balloon",
        # Taliban
        "taliban blackmail of d.c. shooter",
    ]),
    ("Economics-Fed", [
        "fed rate", "federal reserve", "fomc", "interest rate",
        "rate cut", "rate hike", "basis points", "bps",
        "inflation", "cpi ", "pce ", "fed funds",
        "powell", "yellen",
        # Additional Fed patterns
        "change rates", "rates to another level", "rate to another",
        "rate decision", "rate pause", "rate hold",
        "fed meeting", "fed hike", "fed cut",
        "monetary policy", "quantitative",
        "ecb rate", "boe rate", "bank of england",
        "european central bank", "bank of japan",
        "boj ", "ecb ", "fed end qt", "end qt", "quantitative tightening",
        "fed balance sheet", "fed chair", "fed governor",
        # US Treasury / yield
        "federal funds rate", "target federal funds rate",
        "upper bound of the target", "lower bound of the target",
        "10-year treasury", "10-year us treasury",
        "treasury yield", "treasury rate",
        # Fed dissent
        "people dissent", "dissent the", "dissent september",
        "dissent the september fed", "four or more people dissent",
        "no one dissent",
        # Stagflation
        "us stagflation", "stagflation in",
    ]),
    ("Economics", [
        "gdp", "recession", "unemployment", "jobs report", "nonfarm",
        "trade deficit", "trade war", "tariff", "stock market",
        "s&p 500", "s&p500", "nasdaq", "dow jones", "bull market",
        "bear market", "ipo ", "earnings", "revenue", "profit",
        "bond yield", "treasury", "dollar ", "euro ", "yen ",
        "forex", "exchange rate", "oil price", "crude oil", "gold price",
        # Corporate / market cap
        "largest company", "market cap on december", "market cap by",
        "largest by market cap", "top company",
        "company in the world",
        "aramco", "apple market cap", "microsoft market cap",
        "trillion dollar",
        "silver (si)", "gold (gc)", "gold hit ", "silver hit ",
        "commodities", "crude hit", "oil hit",
        "gold close at", "silver close at", "gold end of",
        # Stock/index daily direction markets (very common on Polymarket)
        "up or down on", "up or down this",
        "nikkei", "hang seng", "ftse ", "dax ", "russell 2000",
        "arnault", "richest person on",
        "eur/usd", "usd/jpy", "aud/usd", "gbp/usd", "usd/cny",
        "close at $", "close above $", "dip to $",
        "will palantir", "will opendoor", "will tesla close",
        "stock price", "share price",
        # Egg prices (common Polymarket topic)
        "egg prices", "price of eggs", "dozen eggs",
        "price of a dozen", "eggs be below", "eggs be between",
        # Gas prices
        "gas hit (high)", "gas hit (low)", "will gas hit",
        "gas prices", "price of gas", "gallon of gas",
        "will gasoline", "gas prices be", "gas price hit",
        "average us gas price", "average gas price",
        # Federal workforce and government operations
        "number of federal employees",
        "federal employees decrease",
        "federal workers", "doge cut",
        # Gold/commodities price targets
        "gold close above $", "gold hit $",
        "will gold", "will silver",
        "nyse ", "nyse marketwide", "circuit breaker",
        "copper (hg)", " copper hit",
        "will lumber", "will oil hit", "natural gas",
        # Transportation/statistics
        "tsa passengers", "tsa checkpoint",
        "home value in", "median home value", "home price in",
        "us bank failure", "bank failure",
        # Federal spending / debt / fiscal
        "federal spending", "government spending",
        "national debt surpass", "national debt exceed",
        "debt ceiling", "u.s. national debt",
        "federal budget", "deficit ", "fiscal year",
        # Miscellaneous economic markets
        "bitcoin strategic", "strategic reserve",
        "fear & greed", "fear and greed",
        "trade deal with", "u.s. agree to a trade deal",
        # Jobs/economic indicators
        "us adds between", "u.s. adds between",
        "will the us add", "will the u.s. add",
        "jobs added in", "jobs created in",
        "payrolls", "employment situation",
        "retail sales in", "consumer confidence",
        "manufacturing pmi", "services pmi",
        # Central bank decisions
        "will the bank of", "bank of england",
        "bank of mexico", "bank of new zealand", "bank of canada",
        "reserve bank of", "ecb rate", "boe rate",
        "central bank rate", "official cash rate",
        # Interest rate benchmarks
        "sofr ", "sofr hit", "federal funds rate",
        "will the fed ", "will the fed's",
        # Stock markets (specific companies)
        "alphabet (googl)", "will googl", "will alphabet",
        "will nvidia", "will apple hit", "will microsoft hit",
        "will amazon hit", "will meta hit",
        "magnificent 7", "mag 7", "magnificent seven",
        "52-week high", "52-week low",
        "will tesla be", "will tesla close",
        # Quarterly earnings beat/miss patterns (very common on Polymarket)
        "beat its quarterly eps", "beat its eps estimate",
        "quarterly eps estimate", "beat earnings",
        "miss earnings", "miss its eps",
        "eps estimate for", "eps beat",
        # Market cap rankings
        "largest company in the world", "largest in the world by market cap",
        "another company be the largest",
        # Crypto market cap
        "market cap be between", "market cap be above", "market cap be below",
        "market cap greater than", "market cap less than",
        # Crypto token prices (Polymarket has many of these)
        "reach $0.", "reach $1", "reach $2", "reach $3", "reach $4", "reach $5",
        "hit $0.", "will $", "token launch", "pre-deposit",
        # Corporate events
        "doordash report", "total orders in q",
        "revenue in q", "revenue for q", "revenue beat",
        # CEO changes (common prediction market format)
        "next ceo of apple", "next ceo of meta", "next ceo of google",
        "next ceo of microsoft", "next ceo of amazon",
        "next ceo of tesla", "next ceo of nvidia",
        "announced as next", "announced as ceo",
        "next blackrock ceo", "blackrock ceo",
        # Company events
        "fed abolished", "federal reserve abolished",
        "cloudflare incident",
        # Fed rate markets on Polymarket
        "fed derivative:", "25bp cut favored", "50bp cut favored",
        "no change favored", "rate derivative",
        # Argentina dollarization / economy
        "will argentina dollarize", "dollarize in 2024",
        "dollarization",
        # UK/global interest rate prediction
        "be part of the next german", "selic rate",
        "bank of brazil",
        # Company valuation rankings
        "will oracle be the most valuable", "oracle be the most valuable",
        "oracle be the second most",
        "will other be the most valuable", "other be the most valuable",
        "most valuable company on october", "most valuable company on november",
        "most valuable company on december",
        # Hooters bankruptcy
        "hooters file for bankruptcy", "hooters bankruptcy",
        # USD vs EUR
        "usd be worth more than eur", "will usd be worth",
        # Port strike economics
        "east coast port strike", "port strike in",
        # CEO announcements (generic)
        "will no ceo be announced",
        # Fanduel / prediction market competition
        "fanduel launches prediction",
        # Thanksgiving travel stats
        "people travel on thanksgiving than last",
        # US debt default
        "us defaults on debt", "defaults on debt",
        # Credit Suisse
        "credit suisse fail", "credit suisse", "credit suisse collapse",
        # WeWork / Adam Neumann
        "weWork", "wework", "buy back wework",
        # Powerball / lottery
        "powerball jackpot", "will the powerball",
        # Billionaire wealth tax
        "billionaire one-time wealth tax", "wealth tax on california",
        # TSA travelers
        "tsa travelers any day",
        # California lottery
        "nyc in december", "degrees in nyc",
        # Fed dissent
        "no one dissent",
        # Jobs (slight variant)
        "will us add more than", "us add more than",
        # House funding bill
        "house passes funding bill",
        "passes funding bill by",
        # SVB / Silicon Valley Bank
        "uninsured svb depositors", "svb depositors",
        # JPMorgan Chase failure
        "jpmorgan chase fail",
        # 30-year mortgage rate
        "30-year mortgage rate", "mortgage rate below",
        # Jones Act shipping
        "jones act domestic shipping",
        # Major US bank bailout
        "major u.s. bank bailout", "major us bank bailout",
        "bank bailout in",
        # US tourism decline
        "u.s. tourism decline", "us tourism decline",
        # Central Bank of Colombia
        "central bank of colombia",
        # Australian hero donation (charity economics)
        "australian hero donation",
        # EUR vs USD
        "eur be worth more than usd", "will eur be worth",
        # Bill Ackman (finance influencer)
        "will bill ackman", "bill ackman tweets another",
        "longest bill ackman tweet", "bill ackman tweet",
        "sock/ackman vs.", "hall of fame open",
        # PMF or Die (entrepreneurship show)
        "pmf or die build",
        # ENA token (Ethena) - already in Crypto
        # Honus Wagner baseball card
        "honus wagner card sale",
        # Credit Suisse / SVB follow-on
        "will any svb",
        # US fertility
        "u.s. fertility rate up", "us fertility rate up",
        # Ciucu (Romania) / local market - actually International
        # 30-year bond targets
        "30-year treasury", "30-year bond",
        # Meek Mill gets a16z funding
        "meek mill gets a16z", "meek mill a16z",
        # MSNBC show cancelled
        "another msnbc show cancelled", "msnbc show cancelled",
        # Julie Masino / Cracker Barrel CEO
        "julie masino out", "cracker barrel ceo",
        # Debate Bingo (special formats)
        "debate bingo",
        # IAN Miles Cheong
        "ian miles cheong be arrested",
        # US adds / loses jobs (more specific patterns)
        "us adds less than 100k jobs",
        "us adds more than 250k jobs",
        "us adds more than 200k jobs",
        "us adds ore than",
        "will the us gain less than",
        # SPX opening price
        "spx opening price", "will the spx",
        # Longshoremen port strike
        "longshoremen east coast strike", "longshoremen",
        # Ontario electricity to the US
        "will ontario cut off electricity to the us",
        "ontario cut off electricity",
        # France debt downgrade
        "another france debt downgrade", "france debt downgrade",
        # GSE-eligible mortgages
        "50-year gse-eligible mortgages", "gse-eligible mortgages",
        "50-year mortgage", "gse eligible",
        # US adds jobs (December variant)
        "will us add less than 100k jobs in december",
        "us gain less than 200k jobs in march",
        "us gain more than 353k jobs",
        # US Intel stake (Economics/Technology)
        "will the u.s. take a stake in intel", "take a stake in intel",
        "us take a stake in intel",
        # Fetterman (political-economic crossover)
        "fetterman out",
        # Bob Menendez conviction (Economics/Legal)
        "bob menendez convicted",
        # First Republic Bank failure
        "first republic bank fail", "first republic bank",
        # UBS failure
        "will ubs fail",
        # WTO withdrawal
        "us announces withdrawal from wto",
        # 30-year mortgage (additional variants)
        "30-year fixed-rate mortgage", "30-year fixed rate mortgage",
        "u.s. 30-year fixed-rate", "u.s. 30-year fixed",
        # Port of Baltimore
        "port of baltimore reopen",
        # Bally's NYC casino
        "bally's corporation receive a license", "bally's casino",
        "bally's new york casino",
        # Arctic sea ice
        "minimum arctic sea ice", "arctic sea ice extent",
        # GHO depeg (crypto stablecoin → already in Crypto? Add here too)
        # French debt downgrade
        "france debt downgrade",
        # US Wealth Fund (Ackman)
        "ackman head us wealth fund", "us wealth fund",
        # Steve Cohen Metropolitan Park casino
        "steve cohen and seminole hard rock",
        "metropolitan park casino",
        # Which chamber will move first on a funding bill
        "which chamber will move first",
        # USD/KRW exchange rate
        "usd/krw hit", "will usd/krw",
        # US adds jobs (300k variant)
        "us adds more than 300k jobs",
        "us gain more than 275k jobs", "us gain more than 353k jobs",
        # Third US bank fail
        "third us bank fail", "a third us bank fail",
        "will a third us bank",
        # Jordan 1 Mocha on StockX
        "jordan 1 mocha on stockx",
        "sale price of the jordan 1 mocha",
        # Saudi Arabia oil production boost
        "saudi arabia boost oil production",
        # Bally's casino
        "bally's new york casino",
        "bally's corporation receive a license",
        # Bank of America fail
        "bank of america fail", "will bank of america fail",
        # Caesars Entertainment acquisition
        "caesars entertainment be acquired", "caesars entertainment, inc. be acquired",
        # US jobs (various)
        "us gain between 150k and 200k jobs", "us gain less than 200k jobs",
        "us add between 150k and 200k jobs",
        "will us gain 300k-353k jobs", "us gain 300k-353k jobs",
        "us gain more than 303k jobs",
        # Port of Baltimore
        "port of baltimore",
        # Longshoremen
        "longshoremen east coast strike", "longshoremen",
        # UK/Ontario electricity
        "will ontario cut off electricity",
        # US jobs (various variant patterns)
        "us gain more than 250,000 jobs", "us gain more than 250k jobs",
        "us gain between 200k and 250k jobs", "us gain 200k-250k jobs",
        "us gain between 200k and 275k jobs",
        "us gain less than 150k jobs",
        "us add between 250k and 300k jobs",
        # Spirit Airlines bankruptcy
        "spirit airlines announce bankruptcy", "spirit airlines",
        # OPEC
        "opec hike production", "will opec",
        # Fourth US bank fail
        "a fourth us bank fail", "fourth us bank fail",
        # Bezos Washington Post
        "bezos announce washington post", "washington post sale",
        # Palmer Luckey / Erebor Bank
        "palmer luckey erebor", "erebor bank",
        # Cluely valuation
        "cluely $1b", "cluely valuation",
        # Baluta (Romania election → Politics-International, adding here as fallback)
        # Sports betting volume
        "wagered on us sports betting",
        # US jobs (with hyphen variant)
        "us gain between 200-250k", "us gain between 200 and 250k",
        "us gain between 200k-275k",
        "us add between 100k and 150k jobs",
        # "Add" variant jobs
        "us add between 200k and 250k jobs",
        "us add between 250k and 300k jobs",
        "us add between 150k and 200k jobs",
        # DOW hits 50k
        "dow hits 50k",
        # Turkish Lira
        "turkish lira", "usd/try",
        # Uranium price
        "uranium (usd/lbs)", "uranium hit $90",
        # Weekly jobless claims
        "weekly jobless claims", "will weekly jobless",
        # Goldman Sachs layoffs
        "goldman sachs lays off", "goldman sachs lay off",
        # Boeing whistleblower
        "boeing whistleblower foul play",
        # Hyperunit (DeFi/fintech startup backed by Paradigm)
        "hyperunit backed by paradigm", "hyperunit",
        # OPEC meeting
        "opec hike production", "will opec",
        # Walmart / Vizio
        "walmart buy vizio", "vizio",
        # DOJ charge Boeing
        "doj charge boeing",
        # SPAC (Chamath)
        "chamath launch a spac", "chamath",
        # SEC quarterly reporting
        "sec removes quarterly reporting",
        # US jobs additional variants
        "us gain between 150-200k", "us gain between 250-303k",
        "us gain 250k-300k", "us gain between 250k and 300k",
        # Delta flight cancellations
        "delta flight cancelations", "1,000+ delta",
        # Swiss National Bank
        "swiss national bank policy rate", "no change in swiss national bank",
        # Citigroup fail
        "citigroup fail",
        # McDonald's CEO
        "mcdonald's ceo out", "mcdonalds ceo out",
        # MGM Empire City casino
        "mgm resorts receive a license", "mgm empire city",
        # USD/CAD exchange rate
        "usd/cad hit", "will usd/cad",
        # South African Reserve Bank
        "south african reserve bank", "will the south african reserve bank",
        # Vanke default (Chinese real estate)
        "vanke default on debt", "vanke default",
        # Saks Chapter 11
        "saks file chapter 11", "saks chapter 11",
        # Bankruptcy markets (various companies)
        "carvana announce bankruptcy", "genesis announce bankruptcy",
        "jetblue airways announce bankruptcy", "jetblue airways",
        "workhorse announce bankruptcy", "beyond meat announce bankruptcy",
        "lucid announce bankruptcy", "irobot announce bankruptcy",
        "paypall be acquired", "paypal be acquired",
        "instacart market cap", "berkshire hathaway closes above",
        "berkshire hathaway resume public trading",
        # Glencore / Rio Tinto
        "glencore and rio tinto",
        # BNP Paribas
        "bnp paribas fail",
        # US federal government stake
        "will the us federal government take a stake",
        "the us federal government take a stake",
        "us federal government take a stake in",
        # Jobs in May (variants)
        "will us add between 150-200k jobs in may",
        "will us add between 200-250k jobs in may",
        "will us add between 250-300k jobs in may",
        "will us add less than 150k jobs in may",
        "will us gain more than 300k jobs in june",
        # Jobs in March (new)
        "will the us lose between", "will the us lose more than",
        # Coingecko acquired
        "coingecko be acquired",
        # Robinhood self-certifies
        "robinhood self-certifies sports", "robinhood self-certify",
        # Schwab fail
        "schwab fail by",
        # Western Alliance Bancorp fail
        "western alliance bancorp fail",
        # EU debt downgrade
        "eu debt downgrade",
        # Edi Rama (Albania)
        "edi rama out as albania pm",
        # Fomenting
        "qatarenergy resumes lng production",
        # US bank failures
        "another us bank fail", "will svb fail", "svb fail",
        "will another us bank fail",
        # Insurance M&A
        "chubb and aig merger",
        # Casino licenses (NYC)
        "sl green caesars entertainment",
        "caesars palace times square",
        "resorts world receive a license",
        "resorts world new york",
        # Sports media M&A
        "main street sports sale", "main street sports merger",
        # Bankruptcy markets
        "xerox announce bankruptcy",
        # Jobs monthly patterns (more)
        "will the us gain more than 300k jobs in july",
        "will the us gain between 100k and 150k jobs in july",
        # Costco hotdog
        "costco increases hotdog", "costco hotdog price",
        # Les Wexner
        "les wexner arrested",
    ]),
    ("Technology", [
        "openai", "chatgpt", "gpt-4", "gpt-5", "claude", "gemini",
        "artificial intelligence", " ai ", "machine learning", "llm",
        "apple ", "google", "microsoft", "meta ", "amazon", "nvidia",
        "tesla", "spacex", "tiktok", "twitter", "x.com", "youtube",
        "rocket lab", "rocketlab",
        "facebook", "instagram", "snapchat", "uber", "lyft",
        "iphone", "android", "software", "tech company",
        # Social media metrics
        "subscribers", "followers", "million subscribers",
        "mrbeast", "mr beast", "elon musk", "elon tweet",
        "post tweets", "posts per day", "number of tweets",
        " elon ", "elon's ", "elon ", " ai ", "ai wins", "ai model",
        "logan paul", "charizard",
        "hacked", "data breach", "cybersecurity",
        "pavel durov", "durov ", "telegram ceo",
        "x banned", "twitter banned",
        "zuckerberg", "mark zuckerberg",
        "ai industry", "openai gpt", "grok ", "grokipedia",
        "artificial general intelligence", "agi ",
        # Social media / platform geopolitics
        " x allowed", "x banned in", "x operate in china",
        "x allowed to operate", "x allowed to return",
        "tiktok banned", "tiktok allowed",
        # GPT/AI products
        "gpt ads", "openai announce",
        # GPU / computing
        "h100 ", "a100 ", "b200 ", "h200 ", "rtx 5090",
        "compute per hour", "gpu price",
        # Other tech
        "apple intelligence", "siri ",
        # Bluesky social network
        "bluesky", "bsky.social",
        # Robinhood prediction market
        "robinhood launches prediction",
        # DeepSeek AI
        "deepseek",
        # CrowdStrike
        "crowdstrike",
        # Twitch / streaming platforms
        "dan clancy", "twitch ceo",
        # GALBOT / robotics
        "galbot", "spring festival gala",
        # Suchir Balaji case (OpenAI whistleblower)
        "suchir balaji",
        # Air Force One
        "new air force one",
        # Artemis / space
        "artemis ii", "artemis launch",
        # X/Twitter product launches
        "x relaunches vine", "vine relaunch", "twitter relaunches",
        # Boeing aviation incidents
        "boeing emergency landing", "boeing plane",
        "boeing max 9", "boeing max-9",
        # GPT-6
        "gpt-6",
        # Cloudflare outage / security
        "cloudflare outage", "cloudflare incident", "cloudflare",
        # Sriram Krishnan (X CEO candidate)
        "sriram krishnan",
        # Jack Dorsey (Twitter/X founder)
        "jack dorsey",
        # Samsung
        "samsung", "galaxy phone", "galaxy fold",
        # PS5 price on StockX
        "sale price of a ps5", "ps5 be on stockx",
        # Jon Stewart
        "jon stewart cancelled",
        # X Money
        "x money launch",
        # Cybertruck
        "cybertruck manifesto",
        # Tea App / social media apps removed from App Store
        "tea app removed from app store", "tea app removed",
        # RedNote / Xiaohongshu
        "rednote removed from app store", "rednote/xiaohongshu",
        "rednote removed", "xiaohongshu #1 app",
        # Intel / TSMC joint venture
        "intel x tsmc joint venture", "intel tsmc joint venture",
        "tsmc joint venture",
        # Telegram banned by EU country / France
        "telegram banned by eu", "france ban telegram",
        "telegram banned in", "telegram blocked",
        # X CEO candidates (various)
        "gwynne shotwell be the next ceo of x", "gwynne shotwell",
        "john nitti be the next ceo of x", "john nitti",
        "john legere be the next ceo of x", "john legere",
        "marissa mayer be the next ceo of x", "marissa mayer",
        "jason calacanis be the next ceo of x", "jason calacanis",
        "robyn denholm be the next ceo of x", "robyn denholm",
        "keith coleman be the next ceo of x", "keith coleman",
        "mahmoud reza banki be the next ceo of x",
        # Atlas browser (web3 browser)
        "atlas global browser", "atlas browser",
        "atlas introduce ads", "atlas have a windows",
        "atlas have an ios app",
        # AWS / cloud service disruptions
        "aws service disrupted", "aws outage",
        # Discord incident
        "critical discord incident", "discord incident",
        # Anthropic deal
        "anthropic make a deal", "anthropic deal with the pentagon",
        # Mira Murati / Anthropic
        "mira murati join anthropic",
        # Hollow Knight: Silksong
        "hollow knight: silksong",
        # Wikipedia renamed
        "will wikipedia be renamed",
        # China bans US films
        "china bans us films",
        # PredictIt trading
        "predictit still support trading",
        # diVine iOS app
        "divine launch ios app",
        # BC.Game esports
        "bc.game make a roster move",
        # Cluely CEO Roy Lee
        "cluely ceo roy lee", "cluely ceo",
        # Atlas internet
        "atlas global browser market share",
        # X relaunches Vine / Twitter
        "will x relaunch vine",
        # Critical incident
        "critical discord incident", "critical incident by",
        # Port of Baltimore (Economics/Tech angle)
        # already in Politics-US
        # David Sacks / Sheryl Sandberg (X CEO candidates)
        "will david sacks be the next ceo of x", "david sacks",
        "will sheryl sandberg be the next ceo of x", "sheryl sandberg",
        # Another South American country bans X (Technology angle)
        "another south american country bans x",
        # US Intel stake (tech company)
        "us take a stake in intel",
        "u.s. take a stake in intel by",
        "will intel ceo lip-bu tan resign", "intel ceo lip-bu tan",
        "lip-bu tan resign",
        # SOL price targets
        "sol hits $", "will sol hit",
        # UNI token
        "will uni reach",
        # 4chan Fed operation
        "4chan confirmed fed operation",
        # Anduril (defense tech)
        "anduril industries",
        # GPT transaction fees
        "gpt transaction fees",
        # Robinhood stock tokens
        "robinhood launch stock tokens",
        # Warpcast iOS App Store
        "warpcast break top 5", "warpcast flip x",
        # X Community Notes / features
        "x remove community notes",
        # X data center fire
        "x data center fire",
        # Threads (Meta)
        "threads be the most popular app",
        # Deel CEO
        "deel ceo out", "deel ceo jailed",
        # Tucker Carlson / Lavrov interview
        "tucker say \"himars\"", "tucker say himars", "lavrov interview",
        # Starlink FAA contract
        "starlink gets faa", "starlink",
        # Anthropic valuation
        "anthropic",
        # Grayscale vs SEC
        "grayscale win v. sec", "grayscale",
        # Kim Dotcom extradition
        "kim dotcom extradited",
        # Valve CS2 operation
        "valve to add first cs2 operation",
        # Bing market share
        "will bing's market share",
        # NYC-Dublin portal
        "nyc-dublin portal",
        # New X CEO
        "new x ceo announced",
        # Ackman head of US Wealth Fund
        "ackman head us wealth fund",
        # Peter Attia (health influencer)
        "peter attia out",
        # Bill Clinton speaking / Bill Ackman (Economy)
        # already covered
        # Fox News Pentagon press pass
        "fox news have its pentagon press pass",
        "pentagon press pass revoked",
        # Drone detection legislation
        "drone detection legislation",
        # Cluely CEO
        "cluely ceo",
        # Erewhon NYC
        "erewhon open in nyc",
        # Chinese student visas
        "house passes bill banning chinese student visas",
        "banning chinese student visas",
        # Fido Alliance / tech
        "divinr launch ios", "divine launch ios",
        # VEO 4 (Google DeepMind video AI)
        "veo 4 released", "will veo 4",
        # New Glenn (Blue Origin rocket)
        "new glenn flight", "will new glenn",
        # Waymo (all cities)
        "waymo launch in detroit", "waymo operate in", "waymo launch in",
        "waymo launch in new york", "waymo in",
        # Cruise (autonomous taxis)
        "cruise relaunch driverless",
        # Musk tweet count markets
        "musk tweet less than", "musk tweet between", "musk tweet more than",
        "musk tweet", "@elonmusk have",
        # Linda Yaccarino (X CEO)
        "linda yaccarino",
        # New Glenn (standalone)
        "new glenn",
        # Rippling mole (Rippling vs Deel spy case)
        "rippling mole",
        # Daniel Alegre pfp change
        "daniel alegre",
        # @isnortline X ban
        "@isnortline",
        # Farcaster
        "farcaster unique users",
        # Macbook Air M4
        "macbook air m4",
        # Ilya Sutskever
        "will ilya join anthropic", "ilya join anthropic",
        "will ilya join x", "ilya join x",
        # X charging new users
        "x start charging new users", "x start charging",
        # Tinder for kids
        "tinder for kids",
        # The Outer Worlds 2
        "the outer worlds 2", "outer worlds 2",
        # Shaun Maguire Sequoia
        "shaun maguire out at sequoia", "shaun maguire",
        # Stephen King blue checkmark
        "stephen king still have a blue checkmark",
        # Cursor + Grok (Cursor IDE)
        "cursor support grok", "will cursor support grok",
        # X removes features
        "x remove likes",
        # Ilya Sutskever plans (announcement)
        "ilya doesn't announce plans", "ilya announce plans",
        "ilya join another company", "ilya joins a new company", "ilya joins",
        # AI said during Robinhood stream
        "ai be said during the robinhood",
        # NY Times privacy policy
        "new york times update its privacy policy",
        # Services Down Parlay (tech outage parlay)
        "services down parlay",
        # June 12 internet outage
        "june 12 internet outages", "internet outages caused by a hack",
        # Lucy Guo (fintech founder)
        "lucy guo arrested", "lucy guo",
        # Farcaster (decentralized social)
        "farcaster",
        # Ilya Sutskever / Apple
        "ilya join apple",
        # Susan Wojcicki (YouTube CEO) as X CEO candidate
        "susan wojcicki",
        # Dave Calhoun (Boeing CEO)
        "dave calhoun",
        # Pornhub platform access
        "pornhub",
        # DeepFuckingValue (GameStop/Reddit)
        "deepfuckingvalue",
        # Explode App
        "explode app",
        # @nubcat X suspension
        "nubcat",
        # Friend.tech platform
        "friend tech fall off", "friend.tech",
        # Neuralink
        "neuralink",
        # Tech layoffs market
        "tech layoffs up or down",
        # Project Helix
        "project helix",
        # Jordan Peterson Twitter
        "@jordanbpeterson tweet",
        # Lovable / Xerox bankruptcy
        "lovable announce bankruptcy",
        # App Store rankings
        "be #1 grossing app in play store", "be #1 free app in play store",
        "#1 free app in play store", "#1 grossing app in play store",
        "be #1 free app", "be #1 grossing app",
        "grossing app on the app store", "free app on the app store",
        "#1 app on the app store", "top free app", "top grossing app",
        "be #1 on the app store", "#1 on the app store",
        # Valve CS2 map pool removals
        "valve remove ancient from the map pool", "valve remove dust 2",
        "valve remove mirage", "valve remove overpass", "valve remove train",
        "from the map pool", "valve remove",
        # X Money
        "x money released",
    ]),
    ("Gaming", [
        "gta ", "gta vi", "gta 6", "grand theft auto",
        "game of the year", "game awards", "goty",
        "kabuto card", "kabuto ", "pokemon card", "pokemon hit", "trading card hit",
        "video game", "gaming", "playstation", "xbox", "nintendo",
        "steam game", "pc game", "console",
        "call of duty", "cod ", "battlefield",
        "cyberpunk", "elden ring", "zelda", "pokemon",
        "minecraft", "roblox", "fortnite",
        "doom ", "halo ", "destiny ", "diablo ",
        "final fantasy", "resident evil", "street fighter",
        "assassin's creed", "far cry", "ubisoft",
        "ea sports", "madden", "fifa game", "nba 2k",
        "baldur's gate", "starfield",
        "game launch", "game release",
        "half-life 3", "half life 3",
    ]),
    ("Entertainment", [
        "oscar", "grammy", "emmy", "golden globe", "academy award",
        "box office", "movie", "film ", "netflix", "disney",
        "marvel", "star wars", "music album", "number one song",
        "celebrity", "beyonce", "taylor swift", "drake", "kanye",
        "kardashian", "reality tv", "game show",
        "stranger things", "house of the dragon", "last of us",
        "succession", "euphoria", "the bear", "game of thrones",
        "joker", "barbie", "oppenheimer", "avengers",
        "spotify", "billboard", "chart-topping",
        " die in ", " season ", "episode ", "tv show", "television",
        "avatar: fire and ash", "fire and ash",
        "avatar: the way of water", "the way of water",
        "men's semifinals", "davis cup",
        # Anime awards
        "crunchyroll", "anime award", "best anime",
        "isekai", "shonen", "manga",
        # Art auctions
        "auction clearing price", "will lot ", "sold at auction",
        "sell for ", "auction house",
        "sotheby", "christie's", "bonhams",
        # Awards
        "tony award", "tony for best", "win the tony",
        # Beauty pageants
        "miss france", "miss universe", "miss world", "miss usa",
        "miss international", "miss europe",
        # TV shows and media
        "sam altman say", "sam altman", "dave portnoy",
        "barstool",
        # Box office / movies
        "gross most", "opening weekend", "opening day", "box office",
        "despicable me", "furiosa", "dune", "inside out",
        "deadpool", "kingdom of the planet", "alien romulus",
        "wicked", "gladiator", "moana", "mufasa",
        "wonka ", "saltburn", "poor things", "the holdovers",
        "top gun", "john wick", "fast furious",
        "spider-man", "batman ", "superman ", "wonder woman",
        "black panther", "thor ", "captain america",
        # Music
        "number one album", "debut album", "concert tour",
        "music video", "number one on", "chart ",
        "ariana grande", "billie eilish", "bad bunny",
        "the weeknd", "post malone", "olivia rodrigo",
        "kendrick lamar", "lana del rey", "doja cat",
        # TV/Streaming
        "hbo series", "amazon prime video", "apple tv+",
        "hulu series", "peacock", "paramount+",
        "season finale", "final season",
        # Awards shows
        "person of the year", "time person of the year",
        "person of the year for",
        # Poker (entertainment/gambling)
        "poker championship", "heads-up poker", "national heads-up",
        "poker tournament", "wsop ", "world series of poker",
        "world poker tour",
        # Eurovision
        "eurovision", "win eurovision", "win the eurovision",
        # Celebrity
        "nba dunk contest", "celebrity",
        "lord miles", "water fast", "completes a", "challenge in",
        "livestream", "youtube challenge",
        # HBO documentaries and specials
        "hbo documentary",
        "bieber", "cardi b", "lizzo", "nick cannon",
        "fact check:", "will alex honnold",
        "sza ", "sza release", "macy's parade", "thanksgiving parade",
        "gavle goat", "gävle goat", "speed break",
        "will speed ", "backflip world record",
        # Awards shows
        "bafta", "critics choice award", "cma award",
        "goodreads choice", "dga award",
        # SAG awards
        "sag award", "screen actors guild",
        # Rotten Tomatoes scores (movie reviews)
        "rotten tomatoes", "tomatometer",
        # YouTube creators
        "sidemen", "mrbeast", "mr beast",
        "pewdiepie", "logan paul", "jake paul",
        "sidemen's next video",
        "marques brownlee", "mkbhd",
        # Hot Ones / celebrity interview shows
        "say \"da bomb\"", "say \"hot ones\"",
        "on hot ones", "hot ones episode",
        "daniel radcliffe say", "will daniel radcliffe",
        # Celebrity X/Twitter activity
        "will bill ackman",
        # Life of a Showgirl (music)
        "life of a showgirl",
        "showgirl be #1",
        # Tucker Carlson (entertainment figure)
        "tucker carlson",
        # James Bond casting speculation
        "james bond", "next james bond", "announced as james",
        # Celebrity / viral events
        "john mcafee", "mcafee alive",
        "roaringkitty", "keith gill",
        "will a balloon deflate", "macy's thanksgiving", "macys thanksgiving",
        "thanksgiving day parade",
        # Bizarre/novelty prediction markets (common on Polymarket)
        "will anyone audibly", "audibly fart",
        "coin toss", "big game:",
        "sperm race", "bitlord vs",
        "musk vs. zuck", "musk vs zuck", "zuck vs musk",
        "cage match", "celebrity boxing",
        "will santa deliver",
        "lily phillips", "onlyfans creator",
        "is earth flat",
        # Reality TV shows
        "love is blind", "big brother brasil", "big brother brazil",
        "survivor 4", "survivor season", "win survivor",
        "the bachelor", "bachelorette", "the voice winner",
        "american idol winner", "amazing race",
        "the traitors", "squid game", "masked singer",
        # PGA/DGA/WGA/SAG production awards
        "pga awards", "producers guild", "directors guild",
        "writers guild", "wga award", "dga award",
        # Grammys - specific categories
        "win best new artist", "wins best new artist",
        "win best country", "wins best country",
        "win best rap", "win best r&b", "win best pop",
        "win best rock", "win best alternative",
        "win best album", "win best song",
        "win record of the year", "wins record of the year",
        "win album of the year", "wins album of the year",
        "win song of the year", "wins song of the year",
        # Emmys - specific
        "win best drama", "win best comedy",
        "win best limited", "win best actress",
        "win best actor", "win outstanding",
        # Music charts
        "number one on the billboard", "#1 on billboard",
        "debut at number one", "debut at #1",
        "reach number one", "hit number one",
        "go number one", "go #1 on",
        # Streaming milestones
        "million streams", "billion streams", "million views",
        "most streamed", "most played",
        # Concerts / tours
        "sold out", "sell out", "fill the", "headline coachella",
        "perform at coachella", "headline glastonbury",
        # Social media / influencer
        "million followers", "million subscribers",
        "first to reach", "reach 1 million", "reach 100 million",
        # Specific celebrities / music artists
        "playboi carti", "i am music",
        "sydney sweeney", "sydney sweeney break",
        "jimmy kimmel", "joey chestnut", "hot dog eating",
        "hasanabi", "hasan piker",
        "dream's next video", "will dream's",
        "nikita bier",
        # Celebrity legal / jail markets
        "diddy be sentenced", "jay-z in jail", "will diddy",
        "new diddy charges",
        "hailey welch",
        # Eating competitions / viral events
        "eat 70+ hot dogs", "hot dogs in 10",
        # Celebrity music
        "rihanna release", "will rihanna",
        # Beetlejuice movie
        "beetlejuice beetlejuice",
        # Ghislaine Maxwell / Jeffrey Epstein follow-on
        "ghislaine maxwell", "maxwell cut a deal",
        # Martin Shkreli
        "shkreli", "martin shkreli",
        # Viral internet celebrity events
        "prince andrew sentenced", "prince andrew",
        "bill clinton confirmed",
        # Thanksgiving travel
        "thanksgiving than last year", "more people travel on thanksgiving",
        # Fanduel prediction markets
        "fanduel launches prediction",
        # Lunchly recall
        "lunchly recall",
        # "The Squad" (political group)
        "members of the squad lose",
        # John Oliver / TV hosts
        "john oliver say",
        # Jay-Z legal
        "jay-z arrested", "jay-z in jail", "will jay-z",
        # Harry and Meghan
        "harry & meghan", "harry and meghan divorce",
        "meghan markle", "harry meghan",
        # Harvey Weinstein
        "harvey weinstein",
        # Ye (Kanye) divorce
        "ye divorce", "bianca censori",
        # Olivia/Liam baby name rankings (pop culture)
        "olivia rank #1", "liam rank #1",
        "rank #1 among", "rank number 1 among",
        "ssa's official list for",
        # Half-Life 3 / gaming announcement
        "half-life 3",
        # @PepMangione (Luigi fan)
        "pepmangione",
        # K-pop / BLACKPINK (unicode variant of band name)
        "blackpink", "black pink",
        # Marty Supreme (boxing movie)
        "marty supreme",
        # 50 Cent (rapper at political events)
        "50 cent attend", "50 cent at the",
        # Young Thug (rapper, legal case)
        "young thug released", "young thug free",
        # Bryce Mitchell / antisemitism awards
        "bryce mitchell be named",
        # Louvre jewels
        "stolen louvre jewels",
        # Clavicular (internet personality)
        "clavicular be named people", "clavicular sexiest",
        # Jon Stewart
        "jon stewart",
        # Rihanna baby
        "rihanna baby", "rihanna: boy or girl",
        # Hawk Tuah (viral internet person)
        "hawk tuah",
        # Lady Gaga
        "lady gaga",
        # Melodifestivalen (Swedish Eurovision qualifier)
        "melodifestivalen",
        # NewJeans (K-pop group)
        "newjeans",
        # Mary Kate Cornett
        "mary kate cornett",
        # Diplo running (celebrity charity run)
        "diplo run",
        # Clavicular Kick ban / streaming personality
        "clavicular receive a kick ban", "clavicular kick ban",
        "clavicular sentenced to prison", "clavicular sentenced",
        "clavicular in jail",
        # Devin Strader (Love is Blind reality TV)
        "will devin strader win", "devin strader",
        # David Hoffman / Nic Carter podcast debate
        "david hoffman defeat nic carter", "nic carter defeat david hoffman",
        "nic carter vs. david hoffman", "hoffman vs. nic carter",
        # Ms. Rachel / Stop antisemitism awards
        "ms. rachel be named stopantisemitism",
        "ms. rachel be named",
        "ana kasparian be named", "cenk uygur be named",
        "bryce mitchell be named", "guy christensen be named",
        "stopantisemitism's",
        "antisemite of the year",
        # Bryson DeChambeau / golf viral
        "bryson break a window", "will bryson break",
        # UHC shooter manifesto ("Brian" / "Thompson" / "Kaczynski")
        "brian\" or", "\"thompson\" be in",
        "in the manifesto",
        # Caitlyn Jenner / Sahil lawsuit
        "caitlyn jenner sue sahil",
        # Linda Lampenius / Eurovision (UMK - Finnish qualifier)
        "linda lampenius", "pete parkkonen win umk",
        "win umk 2026",
        # Vanilla Ninja / Eesti Laul 2026 (Eurovision)
        "vanilla ninja win eesti laul", "eesti laul 2026",
        # Akylas / Sing for Greece (Eurovision)
        "akylas win sing for greece", "sing for greece 2026",
        # IVE (K-pop group)
        "will ive release",
        # Jimmy Kimmel / Kirk
        "kimmel say \"kirk\"",
        "kimmel say \"",
        # Kate Middleton
        "kate middleton appearance", "princess of wales appear",
        # Eric Cartman / South Park
        "eric cartman make a trade", "south park's prediction market",
        # Travis Scott JACKBOYS 2
        "travis scott", "jackboys 2",
        # A Big Bold Beautiful Journey / movie gross
        "a big bold beautiful journey", "big bold beautiful journey",
        # The Color Purple box office
        "color purple gross",
        "the color purple",
        # Tyreek Hill suing cops
        "tyreek hill sue the cops", "tyreek hill",
        # Will Kimmel / Jon Stewart (late night hosts)
        "kimmel say", "will kimmel",
        # Police apologize to Scottie (Scheffler golf arrest)
        "police apologize to scottie",
        # Ben Shapiro + Candace Owens debate
        "ben shapiro + candace owens", "candace owens + ben shapiro",
        "shapiro owens debate",
        # Vogue editor in chief
        "next editor-in-chief of vogue", "editor-in-chief of vogue",
        # Jay-Z criminal charges (duplicating earlier pattern)
        "jay-z criminal charges",
        # Will Jersey Jerry
        "will jersey jerry",
        "will it take jerry over",
        "will it take jerry 6",
        "hit a hole in one",
        # Honus Wagner → already in Sports
        # Eileen Gu (Chinese-American figure skater)
        "eileen gu citizenship", "eileen gu",
        # Barron Trump
        "will barron speak at the rnc", "barron speak at the rnc",
        # Debate Bingo (these are Polymarket political debate markets)
        # Bezos already covered
        # Baldoni / Lively lawsuit
        "baldoni x lively lawsuit", "lively lawsuit dismissed",
        "blake lively", "justin baldoni",
        # Tom Cruise / Ana de Armas relationship
        "tom cruise and ana de armas",
        # Selena Gomez married
        "selena gomez married",
        # Tom Holland and Zendaya engaged
        "tom holland and zendaya", "zendaya engaged",
        # Timothée Chalamet and Kylie Jenner
        "timothee chalamet and kylie jenner",
        "kylie jenner engaged",
        # Anaconda movie (box office)
        "anaconda make 70 million", "anaconda gross",
        # Benny Blanco sexiest man alive
        "benny blanco named sexiest", "benny blanco",
        # New Year's Rockin' Eve / Dick Clark
        "new year's rockin' eve", "new year's rockin eve",
        "dick clark's new year's",
        # George Santos (Entertainment angle - OnlyFans)
        "george santos start an onlyfans",
        # KPop Demon Hunters viewcount
        "kpop demon hunters", "k-pop demon hunters",
        # Outdoor Boys YouTube
        "outdoor boys post another video", "outdoor boys",
        # Meek Mill / a16z
        "meek mill gets a16z",
        # Ross Ulbricht / Joe Rogan
        "ross ulbricht go on joe rogan",
        # Barron Trump social media
        "will barron tweet", "barron tweet",
        # Don't Be Dumb album
        "don't be dumb", "debut week album sales",
        # 'One Battle After Another' movie (film vs. competition)
        "one battle after another",
        # Streaker at sports event
        "will there be a streaker",
        # Bill Ackman (entertainment angle)
        "longest bill ackman tweet",
        "bill ackman tweets another manifesto",
        # Bezos divorce
        "bezos divorce",
        # Tyler The Creator album
        "tyler, the creator", "don't tap the glass",
        "don't tap the glass",
        # MSNBC show cancelled
        "another msnbc show cancelled", "msnbc show",
        # D4vd arrested (musician)
        "d4vd arrested",
        # VanEck tweet (crypto/meme)
        "vaneck tweet",
        # Sanremo (Italian music competition)
        "fedez", "marco masini", "win sanremo 2026",
        "sanremo 2026",
        # Sayf / Sanremo 2026
        "will sayf win sanremo", "sayf win sanremo",
        # Punxsutawney Phil / Groundhog Day
        "punxsutawney phil see his shadow",
        "punxsutawney phil",
        # BTS K-pop
        "will bts release", "bts release any tracks",
        # Oasis
        "will oasis break up", "oasis break up before",
        # One Direction reunion
        "one direction reunion",
        # Vietnam Intervision (Eurovision-adjacent)
        "will vietnam win intervision",
        # A$AP Rocky
        "a$ap rocky sentenced", "a$ap rocky release an album",
        "asap rocky sentenced",
        # Iggy Azalea criminal charges
        "iggy azalea criminal charges", "iggy azalea",
        # Kendrick (rapper)
        "kendrick arrested",
        # Did Diddy have sex with Meek Mill (celebrity allegation)
        "did p. diddy have sex with", "diddy have sex with meek mill",
        # Snoop smoke (viral bet)
        "will snoop smoke again",
        # Shafik Columbia president
        "shafik out as columbia president",
        # Eli Lilly / pharma → Science-Health? This one is Entertainment about universities
        # Sally Kornbluth MIT president (already in Politics-US)
        # The Thiel Parlay (Peter Thiel)
        "the thiel parlay",
        # GCR tweet again (GCR = crypto influencer, but also entertainment)
        "will gcr tweet again",
        # Pieter Mulier / Versace
        "pieter mulier be named the next creative director of versace",
        "pieter mulier",
        # Vogue editor already added
        # Tom Hanks / celebrities (general)
        # Barney vs Ansem / KO fight
        "barney ko ansem", "ansem ko barney", "will barney ko", "will ansem ko",
        "ko in the ansem", "ansem/barney fight",
        # "It's Scripted" KC Comeback Parlay
        "it's scripted",
        # Kate Middleton already added
        # William Beeple art NFT (already Crypto? or Entertainment)
        "beeple's everyday",
        # Sanremo 2026 (Italian music competition)
        "fedez & marco masini", "win sanremo 2026", "sayf win sanremo",
        "sanremo 2026",
        # WGA strike end
        "will the wga strike end",
        # Taylor Lorenz
        "taylor lorenz leaves", "taylor lorenz",
        # Avatar 4 greenlit
        "avatar 4 greenlit",
        # Anthony Vaccarello / Versace creative director
        "anthony vaccarello be named", "vaccarello be named",
        # Tiffany Fong
        "tiffany fong pregnant", "tiffany fong",
        # Rosie O'Donnell
        "rosie o'donnell citizenship", "rosie o'donnell",
        # Leléka / Vidbir 2026 (Ukraine Eurovision qualifier)
        "will leleka win vidbir", "vidbir 2026",
        # Kendrick drops a track
        "kendrick drops another track",
        # Taipei 101 climb
        "taipei 101 climb",
        # Bonnie Blue
        "bonnie blue leaves",
        # Did P. Diddy have sex with Meek Mill
        "did p. diddy have sex", "diddy have sex with meek",
        # Ye tweet again
        "will ye tweet again",
        # Tech Release Parlay
        "tech release parlay",
        # Hedi Slimane (fashion)
        "hedi slimane", "hedi slimane be named",
        # BTS world tour
        "will bts announce a new world tour", "bts announce a new world tour",
        "will bts release",
        # YNW Melly
        "ynw melly be found guilty", "ynw melly",
        # Sabrina Carpenter
        "will a sabrina carpenter song", "sabrina carpenter song",
        # Young Thug
        "young thug found guilty", "young thug's new album", "young thug",
        # Charli XCX
        "will charli xcx release", "charli xcx",
        # Clavicular
        "clavicular get frame mogged", "clavicular",
        # Nelk Boys
        "nelk boys complete hole-in-one", "nelk boys",
        # Intervision
        "will china win intervision", "united states win intervision",
        "intervision 2025",
        # Alan Garber / Harvard
        "alan garber out as harvard", "alan garber",
        # Sahil arrested
        "sahil arrested",
        # Shayne say (60 Minutes / debate)
        "will shayne say",
        # A$AP Rocky
        "a$ap rocky sentenced", "asap rocky sentenced",
        # Iggy Azalea
        "iggy azalea",
        # Kate Middleton
        "kate middleton appearance",
        # Megan Thee Stallion + Klay Thompson
        "megan thee stallion and klay thompson",
        # Avatar 4
        "avatar 4 greenlit",
        # Rollbit
        "rollbit rug",
        # Luke Littler (darts, BBC sports personality)
        "luke littler be named", "will luke littler",
        # Alessia Russo (BBC sports personality - soccer)
        # Intervision
        "will united states win intervision", "will china win intervision",
        # BBC sports personality
        "2025 bbc sports personality of the year",
        # Big Brother UK
        "big brother uk", "win big brother uk",
        # Dittman tweet count
        "dittman tweet",
        # Nosferatu (film)
        "nosferatu win best", "'nosferatu' win",
        # The Brutalist (film)
        "the brutalist win best", "brutalist win best",
        # Mission Impossible
        "mission: impossible gross", "mission impossible gross",
        # Kevin Spacey
        "kevin spacey",
        # Zoe Saldana
        "zoe salda",
        # Tory Lanez
        "tory lanez sentence", "tory lanez",
        # A$AP Rocky
        "a$ap rocky release", "asap rocky release",
        # Leonardo DiCaprio
        "leonardo dicaprio",
        # Montoya girlfriend
        "montoya stay with his girlfriend",
        # Fantano
        "fantano rate",
        # Big Cat bet
        "big cat win 20 straight",
        # Barney cry
        "will barney cry",
        # Swag II (rapper album)
        "swag ii",
        # Don Lemon
        "don lemon",
        # Zuck answer the door
        "zuck answer the door",
        # Leavitt Baby (Press Secretary Karoline Leavitt)
        "leavitt baby",
        # Takeru Kobayashi (competitive eating)
        "takeru kobayashi eat",
        # Bezos Washington Post
        "bezos announce washington post", "washington post sale",
        # Mission: Impossible (film title without surrounding quotes issue)
        "mission: impossible",
        # The Brutalist (film - shorter pattern without quote issue)
        "the brutalist",
        # Kendrick Lamar (shorter pattern)
        "kendrick drops",
        # Jack Doherty (YouTuber)
        "jack doherty",
        # Frank Ocean
        "frank ocean release", "frank ocean",
        # Shane Gillis SNL
        "shane gillis say",
        # Aella (sex researcher)
        "will more men report they were spanked",
        # Gen Z Quant (crypto kid, also Entertainment)
        "gen z quant",
        # Marcus Shoberg (tournament player?)
        "marcus shoberg",
        # Jeremy Simon (tournament)
        "jeremy simon win",
        # New Half-Life game (Valve)
        "new half-life game", "half-life game", "new half-life",
        # Jimmy Fallon cancelled
        "jimmy fallon cancelled", "jimmy fallon",
        # Fate of Ophelia (K-pop/music)
        "the fate of ophelia",
        # Aespa (K-pop group)
        "aespa release",
        # John Galliano (fashion)
        "john galliano be named",
        # Patrik Antonius (poker)
        "patrik antonius win at hustler casino", "patrik antonius",
        # Hustler Casino Live (poker)
        "win at hustler casino",
        # Kate Middleton
        "kate middleton video",
        # Katy Perry
        "katy perry confirmed pregnant", "katy perry",
        # John Oliver cancelled
        "john oliver cancelled",
        # Markiplier
        "markiplier engaged", "markiplier",
        # Streamer of the Year / Streamer Awards
        "streamer of the year", "2025 streamer awards",
        # Cluely
        "cluely declare bankruptcy", "cluely",
        # #1 album pure sales
        "pure sales for the week",
        # Reality show (Peter biggest loser)
        "will peter be the biggest loser",
        # JasonTheWeen
        "jasontheween win streamer",
        # Brittney Griner (political prisoner)
        "brittney griner return",
        # Blue Beetle (film)
        "blue beetle gross", "blue beetle",
        # Sabrina Carpenter album sales
        "man's best friend",
        # Bill Maher cancelled
        "bill maher cancelled", "bill maher",
        # Rihanna
        "rihanna confirmed pregnant", "rihanna",
        # Britney Spears
        "britney spears tour", "britney spears",
        # Lil Uzi Vert
        "lil uzi vert release",
        # Kendrick track (variant)
        "kendrick track drops",
        # James Harden
        "james harden not be traded", "james harden",
        # Marseille UCL
        "marseille finish first in ucl",
        # Nobel Prize in Literature (Entertainment category)
        "nobel prize in literature", "win the nobel prize in literature",
        "win the 2025 nobel prize in literature",
        "haruki murakami win the nobel", "thomas pynchon win the nobel",
        "ko un win the nobel", "salman rushdie win the nobel",
        "jamaica kincaid win the nobel", "gerald murnane win the nobel",
        "ngũgĩ wa thiong'o win the nobel", "ngug win the nobel",
        "michel houellebecq win the nobel", "hélène cixous win the",
        "anne carson win the nobel", "can xue win the nobel",
        "mircea cartarescu win the", "alexis wright win the nobel",
        "adonis win the 2025 nobel",
        # Fields Medal (mathematics)
        "fields medal",
        # IMDb Top 250
        "imdb top 250", "make it into the imdb top",
        # Metascore / game review aggregator
        "metascore 60", "metascore 70", "metascore 80", "metascore 90",
        "metascore <60", "metascore 50",
        "borderlands 4", "metal gear solid delta",
        # App Store rankings (Technology context? Adding here for Entertainment)
        # Nicole Kidman Met Gala outfits
        "nicole kidman wear", "will nicole kidman wear",
        # Sperm racing challenges (viral/weird)
        "sperm racing challenge", "october 4th sperm racing",
        "october 4th sperm",
        # Ashton Hall (YouTube viral personality)
        "ashton hall post another", "ashton hall x saratoga",
        "ashton hall's next morning routine",
        # Roon (Twitter personality)
        "will roon deactivate", "will roon tweet again",
        # Tyler1 shave (Twitch streamer)
        "tyler1 shave his head",
        # Dantes Twitch ban
        "dantes receive a twitch ban",
        # Mercury Prize (UK music award)
        "mercury prize", "win the 2025 mercury prize",
        # Rolling Stone Best Albums
        "rolling stone's 100 best albums", "rolling stone 100 best albums",
        "rolling stone's best albums of 2025", "#1 album on rolling stone",
        "be the #1 album on rolling", "be the number 1 album on rolling",
        # Britain's Got Talent
        "britain's got talent", "win britain's got talent",
        # Golden Lion (Venice Film Festival)
        "win the 2025 golden lion",
        # Todo Mundo no Rio (Brazil concert festival)
        "todo mundo no rio music festival", "todo mundo no rio",
        # Critics' Choice Awards
        "critics' choice awards", "win the 2025 critics' choice",
        "in the 2025 critics' choice",
        # SAG (Screen Actors Guild Awards) / Actor Awards
        "outstanding performance by a cast", "32nd actor awards",
        "actor awards", "sag award",
        # ESPYS
        "espys award for best driver", "espys for best play",
        "espys award for best play",
        "best athlete - women's sports", "best athlete - men's sports",
        "trinity rodman ot goal", "sabrina ionescu logo",
        # People's Sexiest Man Alive
        "people's sexiest man alive",
        "timothée chalamet be named people's",
        # Gucci Creative Director
        "sabato de sarno out as creative director",
        # Lululemon CEO candidates
        "next ceo of lululemon", "be the next ceo of lululemon",
        "alison loehnis be the next ceo", "emily white be the next ceo",
        "jane nielsen be the next ceo", "marti morfitt be the next ceo",
        "teri list be the next ceo", "stephanie linnartz be the next ceo",
        "andrea maestrini be the next ceo", "andre maestrini",
        # Balenciaga Creative Director
        "next creative director of balenciaga",
        "next creative director of versace",
        "john galliano be the next creative", "ricardo tisci be the next",
        "martine rose be the next creative", "stefano cangiano be the next",
        "pieter mullier be the next", "luke and/or lucie meier",
        "pierpaolo piccioli be named", "pierpaolo piccioli",
        # Versace
        "next creative director of versace",
        # Secretary General of the UN
        "next secretary general of the united nations",
        "be the next secretary general", "secretary general of the un",
        "achim steiner be the next", "alicia bárcena be the next",
        "michelle bachelet be the next", "kristalina georgieva be the next",
        "rebeca grynspan be the next", "vuk jeremić be the next",
        # Adele concert performance
        "adele perform at the 2026 todo",
        "shakira perform at the 2026 todo",
        "coldplay perform at the 2026 todo",
        # Music releases (K-pop)
        "babymonster release a song", "illit release a song",
        "le sserafim release a song", "twice release a song",
        "itzy release a song",
        # Celebrity relationships
        "alix earle and tom brady", "alix earle",
        "amouranth divorced", "adam22 and lena the plug",
        "jacob elordi and olivia jade",
        "halle berry and van hunt",
        "larry wheels divorce",
        "nara & lucky divorce", "nara and lucky divorce",
        "ben affleck and jennifer lopez divorce",
        "kylie jenner and timothée chalamet", "kylie jenner confirmed pregnant",
        # Celebrity misc
        "bonnie blue baby", "alex jones banned from x",
        "zendaya and tom holland get married",
        "ángela aguilar & christian nodal",
        # New Carti music
        "new carti music", "playboy carti drops",
        # Award show specific
        "2025 bbc sports personality of the year",
        # Sierra Hull (musician)
        "sierra hull",
        # Unwell Winter Games
        "unwell winter games",
        # Sam Hyde bet
        "sam hyde makes a sports bet",
        # Alan Keating (poker)
        "alan keating be the biggest loser on day",
        "alan keating be the biggest winner on day",
        "alan keating biggest loser", "alan keating biggest winner",
        "dan bilzerian biggest loser", "dan bilzerian biggest winner",
        "brandon steven be the biggest loser", "brandon steven be the biggest winner",
        "santhosh be the biggest loser", "santhosh be the biggest winner",
        "peter be the biggest winner on day", "stanley tang be the biggest",
        "velasco biggest loser", "velasco biggest winner",
        "ninja biggest loser", "ninja biggest winner",
        "chris eubank jr. biggest loser", "chris eubank jr. biggest winner",
        "jon vlogs biggest", "jimmy butler biggest",
        "another player biggest loser", "another player biggest winner",
        # Poker parlays (Hustler Casino style)
        "who is the biggest loser",
        # Be the biggest loser/winner (generic Hustler form)
        "be the biggest loser on day", "be the biggest winner on day",
        # Stolen jewelry / art recovery
        "empress eugénie", "empress eugenie",
        "tiara of empress", "empress eugénie brooch", "empress eugenie brooch",
        "napoleon's emerald", "sapphire set be recovered",
        # World leader novelty market
        "a world leader shit themselves",
        # The Thanksgiving Special
        "the thanksgiving special",
        # RNC primary debate (word counting markets)
        "in the 3rd rnc primary debate", "in the 4th rnc primary debate",
        "in the 2nd rnc primary debate", "rnc primary debate",
        # Josh Allen / Hailee Steinfeld baby
        "josh allen x hailee steinfeld",
        # Celebrity charges / convictions
        "joe gatto charged",
        "a$ap rocky convicted",
        "dan schneider arrested",
        "neil gaiman charged",
        "skip bayless arrested", "skip bayless settle with his accuser",
        "alec baldwin guilty",
        "michael rainey jr. press charges",
        "is p. diddy queer",
        "j. k. rowling arrested", "jk rowling arrested",
        "neri oxman's mit degree",
        # Musicians / music releases
        "noah kahan",
        "harry styles release an album",
        "lil uzi vert",
        "nicki minaj drops music", "nicki minaj release a new song",
        "lil wayne drops music",
        "21 savage drops music",
        "the weekend drops music",
        "cate blanchett",
        "darren waller",
        "north west release",
        "new ye music", "ye music this year",
        "alex warren",
        "youngboy drops music", "youngboy nba",
        "nettspend release",
        "jay z release an album",
        "rami leave babymonster",
        "tate brother be arrested",
        "either tate brother be arrested",
        "trainwreckstv",
        "lockedIn poker reach", "lockedIn poker",
        "justin aguiar convicted",
        # SAG strike
        "sag end strike", "sag-aftra end strike",
        "will sag end strike",
        # Box office
        "the little mermaid",
        "the equalizer 3",
        # Nathan's hot dog contest
        "eat the most hot dogs", "geoffrey esper", "patrick bertoletti",
        "nick wehry eat", "who will eat the most hot dogs",
        # Social media / influencers
        "aella find someone new to seriously date",
        "cody ko address allegations",
        # Sabrina Carpenter SNL
        "sabrina carpenter say",
        # Chess (non-competitive entertainment context)
        "will magnus play hans by eoy",
        # Alix Earle already there, Kate Middleton
        "kate middleton",
        # Nina Agdal
        "nina agdal win restraining order",
        # Dillon Danis (streamer beef) - also in MMA but relevant here
        "will dillon danis post",
        "dillon danis release 'the picture'",
        "dillon danis release the picture",
        # Content creators exposed
        "another content creator get exposed for cheating",
        # gainzy streamer bet
        "gainzy shave his shoulders",
        # GameStop / DeepFuckingValue
        "deepfuckingvalue posts on reddit",
        # Zendaya + Tom Holland
        "zendaya confirmed pregnant",
        # Megan Thee Stallion + Klay Thompson
        "megan thee stallion",
        # Angela Aguilar + Christian Nodal
        "angela aguilar & christian nodal",
        # Timothy Chalamet / Timothée Chalamet
        "timothy chalamet confirmed to be",
        # New Ye (Kanye)
        "new ye music",
        # Nicki Minaj 2026
        "nicki minaj release a new song in 2026",
        # Shane Gillis Cracker of the Year
        "cracker of the year", "shane gillis win cracker",
        "will another person win cracker of the year",
        "mike mayock win cracker",
        # LockedIn Poker
        "will lockedIn poker",
        # Darren Waller rap album
        "darren waller rap album",
        # Bill Clinton Speaking
        "will bill clinton's remarks",
        "will hillary's remarks",
        # "Once Upon a Farm"
        "once upon a farm",
        # David Hoffman "fundamentals"
        "david hoffman say the word",
        # Robinhood stream (entertainment context)
        "during the robinhood stream",
        # Porn access
        "pornhub restores access in texas",
    ]),
    ("Science-Climate", [
        "climate change", "global warming", "carbon", "emissions",
        "renewable energy", "solar", "wind energy", "paris agreement",
        "temperature record", "sea level", "hurricane", "wildfire",
        "earthquake", "hottest year", "hottest on record",
        # Weather forecast markets (very common on Polymarket)
        "highest temperature in", "will it snow in", "will snow in",
        "inches of snow", "snowfall in", "degrees on march",
        "temperature in london", "temperature in new york", "temperature in nyc",
        "temperature in miami", "temperature in seattle", "temperature in dallas",
        "temperature in chicago", "temperature in la be",
        # Global temperature increase markets (IPCC-style)
        "temperature increase be between", "temperature increase be above",
        "temperature increase be below",
        "temperature increase by more than", "temperature increase by less than",
        "temperature increase by between", "temperature increase by greater",
        "temperature increase of less than", "temperature increase of more than",
        "temperature increase of between", "temperature increase of greater",
        "temperature increase be less than", "temperature increase be greater",
        "temperature increase be between", "temperature increase be above",
        "temperature increase be below",
        "global temperature be", "temperature anomaly",
        # City-level weather/precipitation patterns
        "will nyc have", "will seattle have",
        "will chicago have", "will miami have",
        "will denver have", "will houston have",
        "will boston have", "will la have",
        "will dallas have", "will atlanta have",
        "inches of precipitation", "inches of rain",
        "of precipitation in", "of snowfall in",
        # Hurricane tracking markets
        "make landfall as a category", "make landfall as category",
        "hurricane category", "named hurricane",
        "tropical storm", "hurricane hits", "hurricane strike",
        "hurricane season", "storm surge", "storm track",
        # California wildfires
        "palisades fire", "eaton fire", "los angeles fire",
        "containment by", "fire fully contained",
        # Hottest X on record patterns
        "hottest march on record", "hottest month on record",
        "hottest on record", "hottest january", "hottest february",
        "hottest april", "hottest may", "hottest june",
        "hottest july", "hottest august", "hottest september",
        "hottest october", "hottest november", "hottest december",
        # Other climate events
        "polar vortex", "bomb cyclone", "derecho",
        # Tsunamis
        "tsunami flooding", "tsunami hits", "tsunami warning",
        # Temperature increase markets (additional variants)
        "temperature increase greater than", "temperature increase be greater than",
        "august temperature increase", "july temperature increase",
        "june temperature increase", "september temperature increase",
        # Monthly temperature anomaly markets (common Polymarket format)
        "show an increase between", "show an increase of",
        "increase between 1.", "increase between 0.",
        "show an increase greater than",
        "global temperature anomaly",
        # City temperature specific
        "70°f in nyc", "70 degrees in nyc",
        "degrees in nyc in december",
        # Natural disasters
        "natural disaster in 20",
        # LA flooding
        "widespread flooding in la", "flooding in la",
        # Hurricane landfalls (generic - Helene, Melissa)
        "make landfall at category",
        "helene make landfall", "melissa make landfall",
        # Rain forecasts
        "will it rain in la",
        "will it rain in nyc",
        "will it rain in",
        # First snowfall city records
        "record the first snowfall", "detroit record the first snowfall",
        "chicago record the first snowfall",
        "will detroit record", "will chicago record the first",
        # Washington DC temperature (inauguration day)
        "high in washington dc be between",
        "will the high in washington dc",
        # Combined points scored (NFL/generic sports)
        "combined points scored",
        "44 or more combined points",
        # Lahaina fire (Maui wildfire)
        "lahaina fire in maui", "lahaina fire",
    ]),
    ("Science-Health", [
        "covid", "vaccine", "fda ", "drug approval", "clinical trial",
        "cancer", "diabetes", "obesity", "pandemic", "virus",
        "epidemic", "who ", "cdc ", "health",
        "weight loss drug", "ozempic", "wegovy", "glp-1",
        "alzheimer", "dementia", "longevity",
        "measles", "mpox", "monkeypox", "avian flu", "bird flu",
        "h5n1", "outbreak cases",
        # Flu tracking markets
        "flu hospitalization", "flu rate", "flu season",
        "u.s. flu", "us flu hospitalization",
        "influenza rate", "flu deaths",
        # Tornado / weather event tracking
        "tornadoes occur", "tornado in", "tornadoes in",
    ]),
    ("Science", [
        "nasa", "spacex launch", "moon landing", "moon mission", "mars ",
        "asteroid", "black hole", "scientific", "research", "study shows",
        "james webb", "telescope", "rocket launch",
        "alien", "ufo ", "uap ", "extraterrestrial",
        "confirm that aliens", "existence of aliens",
        "jesus christ return", "second coming",
        "room-temp superconductor", "superconductor", "lk-99",
        "gold missing from fort knox", "fort knox",
        "megaquake", "mega earthquake", "global temperature increase",
        "nothing ever happens",
        # MH370 (aviation mystery)
        "mh370",
        # Volcanic eruptions
        "volcanic eruption", "vei 4", "vei 5", "vei 6",
        "confirmed vei", "volcanic eruptions worldwide",
        # Meteor / space events
        "meteor strike", "asteroid strike", "meteor impact",
        "5kt meteor", "10kt meteor",
        # Doomsday Clock
        "doomsday clock", "closest to midnight",
        # Boeing / aviation incidents
        "boeing at fault",
        # Miscellaneous weird science markets
        "brown university shooter",
        "commercial airline evacuation",
        # Giza Pyramid generator theory
        "giza pyramid underground", "pyramid underground structures",
        "confirmed generators",
        "underground pyramid structures confirmed",
        # Havana Syndrome (science investigation)
        "havana syndrome",
        "havana syndrome-causing device",
        # Millennium Prize Problem (mathematics)
        "millennium prize problem", "millennium prize",
        # Anduril Industries (defense technology)
        "anduril industries",
        # Shooter identity
        "shooter identity released",
        # Isar Aerospace (launch)
        "isar aerospace",
        # Boeing Starliner
        "boeing starliner successfully", "will boeing starliner",
        "boeing starliner return", "boeing starliner",
        # New Glenn (Blue Origin) - also in Technology
        "new glenn flight 2", "new glenn flight 3",
        # Odysseus Lander (lunar mission)
        "odysseus lander",
        # International Math Olympiad
        "international math olympiad", "2025 international math olympiad",
        "will south korea win the 2025 international", "will vietnam win the 2025 international",
        # New excavation under Giza
        "new excavation beneath giza", "excavation beneath giza",
        # Artemis vs Starship
        "artemis or starship reach space first",
        # Neuralink (already in Technology but also Science-Health)
        # Alaska balloon (spy balloon science)
        "alaska balloon come from china",
        # Flat Earth / Loch Ness (novelty science markets)
        "is the earth flat", "earth flat?",
        "is the loch ness monster real", "loch ness monster",
        # Pandemic / lockdown
        "new lockdown in us",
        # Mystery balloon
        "will the new \"mystery balloon\" be downed",
        "new mystery balloon",
        # Plane cabin door
        "another plane's cabin door blow off",
        "plane's cabin door blow off",
    ]),
]


def classify_polymarket_markets(
    batch_size: int = 10_000,
    dry_run: bool = False,
    min_volume: float = 0.0,
) -> dict:
    """
    Classify Polymarket markets where primary_topic IS NULL.
    Returns stats dict with counts per category and total updated.
    """
    with get_conn() as conn:
        # Fetch unclassified markets
        vol_filter = "AND COALESCE(volume, 0) >= ?" if min_volume > 0 else ""
        vol_params = [min_volume] if min_volume > 0 else []
        rows = conn.execute(
            f"""SELECT market_id, LOWER(COALESCE(question, '')) AS q
                FROM tracked_markets
                WHERE provider = 'polymarket'
                  AND primary_topic IS NULL
                  {vol_filter}
                LIMIT ?""",
            vol_params + [batch_size],
        ).fetchall()

    logger.info(f"classify_polymarket: {len(rows)} unclassified markets to process")

    # Classify
    category_counts: dict[str, int] = {}
    updates: list[tuple[str, str]] = []  # (category, market_id)

    for market_id, question in rows:
        matched = _classify_question(question)
        if matched:
            updates.append((matched, market_id))
            category_counts[matched] = category_counts.get(matched, 0) + 1

    logger.info(
        f"classify_polymarket: classified {len(updates)}/{len(rows)} markets — "
        + ", ".join(f"{cat}={cnt}" for cat, cnt in sorted(category_counts.items(), key=lambda x: -x[1])[:10])
    )

    if not dry_run and updates:
        with get_conn() as conn:
            conn.executemany(
                "UPDATE tracked_markets SET primary_topic=? WHERE provider='polymarket' AND market_id=?",
                updates,
            )
            conn.commit()
        logger.info(f"classify_polymarket: committed {len(updates)} category updates")

    return {
        "total_unclassified": len(rows),
        "classified": len(updates),
        "skipped": len(rows) - len(updates),
        "dry_run": dry_run,
        "by_category": category_counts,
    }


def _ascii_normalize(text: str) -> str:
    """Normalize Unicode accents and smart quotes to ASCII for robust matching."""
    # Replace smart/curly quotes with straight ASCII equivalents before normalizing
    text = text.replace('\u2018', "'").replace('\u2019', "'")  # ' '
    text = text.replace('\u201c', '"').replace('\u201d', '"')  # " "
    text = text.replace('\u2014', '-').replace('\u2013', '-')  # em/en dash
    # Handle characters that don't decompose to ASCII via NFKD but have clear equivalents
    text = text.replace('\u0131', 'i')  # Turkish dotless ı → i (e.g. Kasımpaşa)
    text = text.replace('\u0130', 'I')  # Turkish dotted İ → I
    return unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode('ascii')


def _classify_question(question: str) -> Optional[str]:
    """Return first matching category for a question, or None."""
    q = " ".join(_ascii_normalize(question).lower().split())  # normalize whitespace
    for category, keywords in _RULES:
        for kw in keywords:
            if _ascii_normalize(kw).lower() in q:
                return category
    return None


# ---------------------------------------------------------------------------
# Kalshi series prefix → category mapping
# ---------------------------------------------------------------------------

_KALSHI_SERIES_RULES: dict[str, str] = {
    # Sports – NBA
    "KXNBA": "Sports-NBA", "KXNBAMVP": "Sports-NBA", "KXNBAEAST": "Sports-NBA",
    "KXNBAWEST": "Sports-NBA", "KXNBAWINS": "Sports-NBA", "KXNBAPLAYOFF": "Sports-NBA",
    "KXNBAMIMP": "Sports-NBA", "KXNBADPOY": "Sports-NBA", "KXNBAROY": "Sports-NBA",
    "KXNBASIXTH": "Sports-NBA", "KXNBACOY": "Sports-NBA", "KXNBAGAME": "Sports-NBA",
    # Sports – NFL
    "KXSB": "Sports-NFL", "KXNEXTTEAMNFL": "Sports-NFL",
    "KXNFLNFCCHAMP": "Sports-NFL", "KXNFLAFCCHAMP": "Sports-NFL",
    "KXNFLDRAFTPICK": "Sports-NFL", "KXNFLDRAFT1": "Sports-NFL",
    "KXNFLDRAFT1ST": "Sports-NFL", "KXNFLMVP": "Sports-NFL",
    "KXNCAAF": "Sports-NFL", "KXHEISMAN": "Sports-NFL",
    # Sports – NHL
    "KXNHL": "Sports-Hockey", "KXNHLEAST": "Sports-Hockey",
    "KXNHLWEST": "Sports-Hockey", "KXNHLPLAYOFF": "Sports-Hockey",
    # Sports – MLB
    "KXMLB": "Sports-Baseball", "KXNCAABASEBALL": "Sports-Baseball",
    # Sports – Soccer
    "KXMENWORLDCUP": "Sports-Soccer", "KXPREMIERLEAGUE": "Sports-Soccer",
    "KXUCL": "Sports-Soccer", "KXEPLTOP4": "Sports-Soccer",
    "KXEPLGAME": "Sports-Soccer", "KXLALIGAGAME": "Sports-Soccer",
    "KXLALIGA": "Sports-Soccer", "KXBUNDESLIGA": "Sports-Soccer",
    "KXSERIEA": "Sports-Soccer", "KXSERIEAGAME": "Sports-Soccer",
    "KXEFLCUPGAME": "Sports-Soccer", "KXPFAPOY": "Sports-Soccer",
    # Sports – Cricket
    "KXIPL": "Sports-Cricket",
    # Sports – Racing
    "KXNASCARRACE": "Sports-Racing", "KXGOLDCARDS": "Sports-Racing",
    # Sports – Golf
    "KXPGATOUR": "Sports-Golf", "KXPGATOP20": "Sports-Golf",
    "KXPGATOP5": "Sports-Golf", "KXPGATOP10": "Sports-Golf",
    "KXLIVTOUR": "Sports-Golf", "KXDPWORLDTOUR": "Sports-Golf",
    # Sports – Tennis
    "KXATPCHALLENGERMATCH": "Sports-Tennis", "KXATPMATCH": "Sports-Tennis",
    # Sports – Racing
    "KXF1": "Sports-Racing", "KXF1CONSTRUCTORS": "Sports-Racing",
    "KXNASCARCUPSERIES": "Sports-Racing",
    # Sports – College basketball (March Madness)
    "KXMARMAD": "Sports-NBA", "KXMARMADROUND": "Sports-NBA",
    "KXMARMADSEED": "Sports-NBA", "KXMARMADUPSET": "Sports-NBA",
    "KXMARMADSEEDROUND": "Sports-NBA", "KXWMARMAD": "Sports-NBA",
    "KXNCAAMBGAME": "Sports-NBA", "KXNCAAMBSPREAD": "Sports-NBA",
    "KXNCAAMBTOTAL": "Sports-NBA", "KXNCAAWBGAME": "Sports-NBA",
    "KXNCAAMBNAISMITH": "Sports-NBA", "KXQUADRUPLEDOUBLE": "Sports-NBA",
    "KXNBADRAFT1": "Sports-NBA", "KXMJSCHEDULE": "Sports-NBA",
    # Sports – MMA/Boxing
    "KXUFC": "Sports-MMA", "KXCARDPRESENCEUFCWH": "Sports-MMA",
    # Multi-sport market-maker
    "KXMVESPORTSMULTIGAMEEXTENDED": "Sports",
    "KXMVECROSSCATEGORY": "Sports",
    "KXMVECBCHAMPIONSHIP": "Sports-NBA",
    # Politics – US
    "KXPRESNOMD": "Politics-US", "KXPRESNOMR": "Politics-US",
    "KXPRESPERSON": "Politics-US", "KXVPRESNOMD": "Politics-US",
    "KXVPRESNOMR": "Politics-US", "KXTRUMPOUT27": "Politics-US",
    "KXTRUMPADMINLEAVE": "Politics-US", "KXSENATETXR": "Politics-US",
    "KXSENATEMED": "Politics-US", "KXTXSENCOMBO": "Politics-US",
    "KXBALANCEPOWERCOMBO": "Politics-US", "KXELECTIONBILL": "Politics-US",
    "KXREDISTRICTING": "Politics-US", "KXSAVEACT": "Politics-US",
    "KXIMPEACH": "Politics-US", "KXGOVCA": "Politics-US",
    "KXLEAVEWALZ": "Politics-US", "KXNOEMOUT": "Politics-US",
    "KXFEDCHAIRCONFIRM": "Politics-US", "KXFEDCHAIRCONFIRMED": "Politics-US",
    "KXGOVTSHUTLENGTH": "Politics-US", "KXDOGE": "Politics-US",
    "KXIMMIGRATION": "Politics-US", "KXTARIFFCHECKS": "Politics-US",
    "CONTROLH": "Politics-US", "CONTROLS": "Politics-US",
    "KXCABOUT": "Politics-US", "SENATETX": "Politics-US",
    "KXGOVFLNOMR": "Politics-US", "KXLEAVEPOWELL": "Politics-US",
    "LEAVEPOWELL": "Politics-US", "KXHOUSERACE": "Politics-US",
    "KXGA14S": "Politics-US", "KXGABBARDOUT": "Politics-US",
    "KXGAMBLINGREPEAL": "Politics-US", "KXSTATE51": "Politics-US",
    "KXGOVOHNOMR": "Politics-US", "KXRHOUSESEATS": "Politics-US",
    "KXFEDERALCHARGE": "Politics-US", "KXKY4R": "Politics-US",
    "KXDHSFUND": "Politics-US", "KXTRUMPSAY": "Politics-US",
    "KXGOVMNNOMD": "Politics-US", "KX2028DRUN": "Politics-US",
    "KXCITRINI": "Politics-US",
    # Politics – International
    "KXVENEZUELALEADER": "Politics-International",
    "KXBRPRES": "Politics-International",
    "KXLEADERSOUT": "Politics-International",
    "KXPAHLAVIHEAD": "Politics-International",
    "KXPAHLAVIVISITA": "Politics-International",
    "KXLEAVESTARMER": "Politics-International",
    "KXNEXTUKPM": "Politics-International",
    "KXNEXTHUNGARYPM": "Politics-International",
    # Geopolitics
    "KXGREENLAND": "Geopolitics", "KXGREENLANDPRICE": "Geopolitics",
    "KXGREENTERRITORY": "Geopolitics", "KXALIENS": "Geopolitics",
    "KXUSAIRANAGREEMENT": "Geopolitics", "KXARREST": "Geopolitics",
    "KXRECOGPERSONIRAN": "Geopolitics", "KXCANAL": "Geopolitics",
    # Economics – Fed
    "KXFEDDECISION": "Economics-Fed", "KXRATECUTCOUNT": "Economics-Fed",
    "KXECONSTATCPIYOY": "Economics-Fed", "KXECONSTATCORECPIYOY": "Economics-Fed",
    "KXECONSTATCPI": "Economics-Fed", "KXRECSSNBER": "Economics-Fed",
    "KXCPIYOY": "Economics-Fed", "KXCPI": "Economics-Fed",
    "KXECONSTATCPICORE": "Economics-Fed", "KXNBERRECESSQ": "Economics-Fed",
    "FEDHIKE": "Economics-Fed",
    # Economics
    "KXLAYOFFSYINFO": "Economics", "KXWTIMAX": "Economics",
    "KXEARNINGSMENTIONEA": "Economics", "KXIPO": "Economics",
    "KXIPOSPACEX": "Economics", "KXNASDAQ100Y": "Economics",
    "KXTAKEOVERACQWB": "Economics", "KXAAAGASM": "Economics",
    "KXAAAGASW": "Economics", "KXUSDBRLMAX": "Economics",
    "KXSP500ADDQ": "Economics", "KXU3MAX": "Economics",
    "KXINXMAXY": "Economics", "KXBOND": "Economics",
    "KXMLBAL": "Sports-Baseball",
    # Crypto
    "KXBTCMAX150": "Crypto", "KXBTCY": "Crypto", "KXBTC2026200": "Crypto",
    "KXBTC2026250": "Crypto", "KXBTCMAX100": "Crypto", "KXBTCMAXY": "Crypto",
    "KXBTCMAXMON": "Crypto", "KXBTCMINMON": "Crypto", "KXBTCMINY": "Crypto",
    "KXBTCD": "Crypto", "KXETHY": "Crypto", "KXETHMAXY": "Crypto",
    "KXINXY": "Crypto", "KXCRYPTOSTRUCTURE": "Crypto",
    # Technology
    "KXLLM1": "Technology", "KXTESLA": "Technology",
    "KXSPACEXBANKPUBLIC": "Technology", "KXSPACEXCOUNT": "Technology",
    "KXSPACEXSTARSHIP": "Technology",
    # Entertainment
    "KXSURVIVOR": "Entertainment", "KXRANKLIST1SONG": "Entertainment",
    "KXRT": "Entertainment", "KXMEDIARELEASEST": "Entertainment",
    # Gaming
    "GTA6": "Gaming", "KXGTA6ONTIME": "Gaming", "KXGTAPRICE": "Gaming",
    # Science / Space
    "KXALIENSB4": "Geopolitics", "KXMEASLES": "Science",
    # Political/other one-offs
    "KXLAGODAYS": "Politics-International",
    # Politics - US (new series)
    "KXSUPERBOWLWHITEHOUSE": "Politics-US",
    "KXTRUMPBULLCASECOMBO": "Economics",
    "KXTRUMPREMOVE": "Politics-US",
    "KXTRUMPRESIGN": "Politics-US",
    "KXACAEXT": "Politics-US",
    "KXDHSFUNDING": "Politics-US",
    "KXAMEND22": "Politics-US",
    "KXINSURRECTION": "Politics-US",
    "KXVIRGINIAREDISTRICTING": "Politics-US",
    "GOVPARTYCA": "Politics-US",
    "GOVPARTYNY": "Politics-US",
    "KXDIAZOUT": "Politics-US",
    "KXLEAVEPOWELLGOV": "Economics-Fed",
    "KXLARGECUT": "Economics-Fed",
    "KXPRESPARTY": "Politics-US",
    "KXRETIREMM": "Sports-NBA",
    "KXLEADERNBA3PT": "Sports-NBA",
    "KXSCOTTIESLAM": "Sports-Golf",
    # Politics - International (new series)
    "KXVENEZUELALEADER2": "Geopolitics",
    "KXBRPRESCOMBO": "Politics-International",
    # Economics (new series)
    "KXNFLXINCREASE": "Economics",
    "KXBRAZILU": "Economics",
    "KXGDPUSMAX": "Economics",
    "KXINXPOS": "Economics",
    "KXCAWEALTHTAX": "Economics",
    "KXCCLIMIT": "Economics",
    # Technology (new series)
    "KXMUSKOAI": "Technology",
    "TESLAOPTIMUS": "Technology",
    "KXMUSKTRILLION": "Technology",
    "KXTOPMODEL": "Technology",
    "OAIAGI": "Technology",
    # Entertainment (new series)
    "KXMARRIAGESWIFTKELCE": "Entertainment",
    "KXMEDIACOVERMADDEN": "Entertainment",
    "KXNFLXINCREASE": "Economics",
    # Science (new series)
    "KXREACTOR": "Science",
    "KXHMONTH": "Science-Health",
    # Geopolitics
    "KXNOBELPEACE": "Geopolitics",
    # Crypto (new series)
    "KXSOL26500": "Crypto",
    # Soccer
    "KXLIGUE1": "Sports-Soccer",
    # Economics - Forex/Commodities intraday (large number of markets)
    "KXEURUSDH": "Economics", "KXUSDJPYH": "Economics",
    "KXWTIW": "Economics", "KXWTIM": "Economics",
    "NASDAQ100I": "Economics", "INXI": "Economics",
    "KXGDPNOM": "Economics", "KXECONSTATU3": "Economics",
    "KXPAYROLLS": "Economics", "KXUE": "Economics",
    "KXGDPQ": "Economics", "KXPCECOREW": "Economics",
    # Crypto intraday/daily
    "KXBTCD": "Crypto", "KXBTCMIN": "Crypto",
    "KXETHD": "Crypto", "KXETHY": "Crypto",
    "KXSOLD": "Crypto", "KXSOLE": "Crypto",
    "KXSOLY": "Crypto",
    "KXXRP": "Crypto", "KXXRPD": "Crypto", "KXXRPY": "Crypto",
    "KXDOGED": "Crypto", "KXDOGEY": "Crypto",
    "KXAVAXD": "Crypto", "KXLINKD": "Crypto",
    # Sports - NBA (missing series)
    "KXNEXTTEAMNBA": "Sports-NBA",
    "KXNCAABBGAME": "Sports-NBA", "KXNCAABMENTION": "Sports-NBA",
    "KXNCAAWBTOTAL": "Sports-NBA", "KXNCAAWBSPREAD": "Sports-NBA",
    "KXNCAAMB1HSPREAD": "Sports-NBA", "KXNCAAMB1HTOTAL": "Sports-NBA",
    "KXNBAPTS": "Sports-NBA", "KXNBAREB": "Sports-NBA",
    "KXWMARMADROUND": "Sports-NBA",
    # Sports - Baseball
    "KXTEAMSINWS": "Sports-Baseball", "KXMLBWINS": "Sports-Baseball",
    "KXMLBHITS": "Sports-Baseball", "KXMLBERAS": "Sports-Baseball",
    # Sports - Soccer
    "KXWCROUND": "Sports-Soccer", "KXWCGAME": "Sports-Soccer",
    "KXINTLFRIENDLYGAME": "Sports-Soccer",
    "KXWOMENSWORLDCUP": "Sports-Soccer",
    # Sports - Hockey
    "KXNHLTOTAL": "Sports-Hockey", "KXNHLGOAL": "Sports-Hockey",
    "KXNHLSERIES": "Sports-Hockey",
    # Sports - Golf
    "KXLPGATOUR": "Sports-Golf",
    # Sports - NFL
    "KXSTARTINGQBWEEK1": "Sports-NFL",
    # Economics - Fed
    "KXFED": "Economics-Fed",
    # Esports
    "KXCS2MAP": "Esports",
    # Entertainment
    "KX1SONG": "Entertainment", "KX10SONG": "Entertainment",
    "KXSPOTIFYVIRALD": "Entertainment", "KXALBUMRELEASE": "Entertainment",
    "KX1ALBUM": "Entertainment", "KXROLEATEVENTCOACHELLA": "Entertainment",
    "KXSOUNDSCAN1SONG": "Entertainment",
    # Remaining series prefixes
    "KXTEAMSINNBAF": "Sports-NBA", "KXNBAFINMVP": "Sports-NBA",
    "KXNBACLUTCH": "Sports-NBA",
    "KX20SONG": "Entertainment", "KXSONGRELEASE": "Entertainment",
    "KXGRAMMYNOMNAOTY": "Entertainment",
    "KXTEAMSINUCL": "Sports-Soccer", "KXWCSQUAD": "Sports-Soccer",
    "KXLEADERMLBRUNS": "Sports-Baseball", "KXLEADERMLBRBI": "Sports-Baseball",
    "KXLEADERMLBHITS": "Sports-Baseball", "KXLEADERMLBDOUBLES": "Sports-Baseball",
    "KXNASDAQ100U": "Economics", "KXINXU": "Economics",
    "KXLIVTOP5": "Sports-Golf", "KXLIVTOP10": "Sports-Golf",
    "KXTEAMSINSC": "Sports-Hockey",
    # ---- Batch 3: 2026-03-22 ----
    # Crypto — bare prefixes that extract as KXBTC, KXETH etc.
    "KXBTC": "Crypto", "KXETH": "Crypto", "KXDOGE": "Crypto",
    "KXSHIBA": "Crypto", "KXSHIBAD": "Crypto",
    "KXBTCVSGOLD": "Crypto", "KXBTCRESERVE": "Crypto", "KXBTC15M": "Crypto",
    "KXBTC1H": "Crypto", "KXBTC4H": "Crypto",
    # Sports-NBA — new sub-series
    "KXNBAAST": "Sports-NBA", "KXNBATEAMTOTAL": "Sports-NBA",
    "KXNBAMENTION": "Sports-NBA", "KXNBADRAFTTOP": "Sports-NBA",
    "KXNBA3PT": "Sports-NBA", "KXNBASPREAD": "Sports-NBA",
    "KXNBATOTAL": "Sports-NBA", "KXNBA1HSPREAD": "Sports-NBA",
    "KXNBASTL": "Sports-NBA", "KXNBA1HTOTAL": "Sports-NBA",
    "KXNBAEFINMVP": "Sports-NBA", "KXNBAWFINMVP": "Sports-NBA",
    "KXTEAMSINNBAEF": "Sports-NBA", "KXTEAMSINNBAWF": "Sports-NBA",
    "KXNCAAMB1HWINNER": "Sports-NBA", "KXNBADRAFTPICK": "Sports-NBA",
    "KXNBAPLAYIN": "Sports-NBA", "KXNBA2D": "Sports-NBA",
    "KXNBABLK": "Sports-NBA", "KXRECORDNBABEST": "Sports-NBA",
    "KXNCAAMBMOP": "Sports-NBA", "KXNCAABBGS": "Sports-NBA",
    "KXNCAAWBWBIT": "Sports-NBA", "KXNCAAWBNIT": "Sports-NBA",
    "KXNCAAMBFIRST10": "Sports-NBA", "KXCBAGAME": "Sports-NBA",
    "KXMVENBASINGLEGAME": "Sports-NBA",
    # Sports-NFL — new sub-series
    "KXNFLDRAFTTOP": "Sports-NFL", "KXNFLTRADE": "Sports-NFL",
    "KXSUPERBOWLHEADLINE": "Sports-NFL", "KXNFLOPOTY": "Sports-NFL",
    "KXNFLDPOTY": "Sports-NFL", "KXNCAAFPLAYOFF": "Sports-NFL",
    "KXNCAAFFINALIST": "Sports-NFL", "KXNFLPLAYOFF": "Sports-NFL",
    "KXNCAAFCOTY": "Sports-NFL", "KXNCAAFUNDEFEATED": "Sports-NFL",
    "KXRECORDNFLBEST": "Sports-NFL", "KXRECORDNFLWORST": "Sports-NFL",
    "KXNFLPRIMETIME": "Sports-NFL",
    # Sports-Hockey — new sub-series
    "KXNHLSPREAD": "Sports-Hockey", "KXNHLPTS": "Sports-Hockey",
    "KXNHLFIRSTGOAL": "Sports-Hockey", "KXNHLAST": "Sports-Hockey",
    "KXNHLGAME": "Sports-Hockey", "KXNHLHART": "Sports-Hockey",
    "KXNHLCALDER": "Sports-Hockey", "KXNHLVEZINA": "Sports-Hockey",
    "KXNHLNORRIS": "Sports-Hockey", "KXNHLROSS": "Sports-Hockey",
    "KXNHLADAMS": "Sports-Hockey", "KXNHLPRES": "Sports-Hockey",
    "KXNHLRICHARD": "Sports-Hockey", "KXAHLGAME": "Sports-Hockey",
    # Esports — new sub-series
    "KXDOTA2GAME": "Esports", "KXCS2GAME": "Esports",
    "KXDOTA2MAP": "Esports", "KXCS2TOTALMAPS": "Esports",
    "KXVALORANTMAP": "Esports",
    # Economics — new sub-series
    "KXEURUSD": "Economics", "KXGOLDW": "Economics",
    "KXSILVERW": "Economics", "KXUSDJPY": "Economics",
    "KXTNOTED": "Economics", "KXUSTYLD": "Economics",
    "KXADP": "Economics", "KXINX": "Economics",
    "KXNASDAQ100": "Economics", "KXGOLDMON": "Economics",
    "KXSILVERMON": "Economics", "KXCOPPERMON": "Economics",
    "KXBRENTD": "Economics", "KXWTI": "Economics",
    "USDJPY": "Economics", "EURUSD": "Economics",
    "WTI": "Economics", "EURUSDH": "Economics",
    "KXFEAR": "Economics",
    # Economics-Fed — central bank decisions
    "KXCPICOREYOY": "Economics-Fed", "KXPCECORE": "Economics-Fed",
    "KXCPICORE": "Economics-Fed", "KXCBDECISIONCANADA": "Economics-Fed",
    # Technology — GPU compute pricing
    "KXH100MON": "Technology", "KXB200MON": "Technology",
    "KXH200MON": "Technology", "KXA100MON": "Technology",
    "KXRTX5090MON": "Technology",
    # Entertainment — new sub-series
    "KXALBUMSALES": "Entertainment", "KXIHEART": "Entertainment",
    "KXSPOTIFYALBUMW": "Entertainment", "KXSPOTIFYARTISTD": "Entertainment",
    "KXRANKLISTSONGTOP10": "Entertainment", "KXSPOTIFYBRAZILD": "Entertainment",
    "KXRANKLISTDJMAGTOP10": "Entertainment", "KXPERFORMROLE007": "Entertainment",
    "KXSNLHOST": "Entertainment", "KXSPOTSTREAMGLOBAL": "Entertainment",
    "KXSURVIVORMENTION": "Entertainment", "KXSPOTIFYD": "Entertainment",
    "KXSPOTIFYGLOBALD": "Entertainment", "KXSPOTIFY2D": "Entertainment",
    "KXMEDIAGUESTFALLON": "Entertainment", "KXMEDIAGUESTKIMMEL": "Entertainment",
    "KXPODCASTGUESTCALLHERDADDY": "Entertainment",
    "KXAMERICANIDOL": "Entertainment", "KXEUROVISION": "Entertainment",
    "KXOSCARNOMPIC": "Entertainment", "KXOSCARPIC": "Entertainment",
    "KXKXMEDIAGUESTTINYDESK": "Entertainment",
    "KXRANKLISTSONGSPOTUSA": "Entertainment",
    "KXRANKLISTSONGSPOTGLOBAL": "Entertainment",
    "KXSPOTSTREAMSUSA": "Entertainment",
    "KXSPOTIFYCOSTARICAD": "Entertainment", "KXSPOTIFYCANADAD": "Entertainment",
    "KXTOPMONTHLY": "Entertainment", "KXFEATUREYEAT": "Entertainment",
    "KXKXROLEATEVENTGOVBALL": "Entertainment",
    "KXTOUR": "Entertainment",
    # Science-Climate
    "KXTEMPNYCH": "Science-Climate",
    # Politics-US — primaries and mentions
    "KXTXPRIMARY": "Politics-US", "KXOHPRIMARY": "Politics-US",
    "KXTRUMPMENTION": "Politics-US", "KXINPRIMARY": "Politics-US",
    "KXTRUMPPARDONS": "Politics-US", "KXTRUMPPARDON": "Politics-US",
    "KXSECPRESSMENTION": "Politics-US", "KX2028RRUN": "Politics-US",
    "KXWHVISIT": "Politics-US", "KXNVPRIMARY": "Politics-US",
    "KXSCOURT": "Politics-US", "KXLAPRIMARY": "Politics-US",
    "KXMDPRIMARY": "Politics-US",
    # Politics-International
    "KXFRENCHPRES": "Politics-International",
    # Sports-Baseball — new sub-series
    "KXMLBSTGAME": "Sports-Baseball", "KXLEADERMLBWINS": "Sports-Baseball",
    "KXLEADERMLBERA": "Sports-Baseball", "KXLEADERMLBSTEALS": "Sports-Baseball",
    "KXLEADERMLBAVG": "Sports-Baseball", "KXLEADERMLBWAR": "Sports-Baseball",
    "KXLEADERMLBOPS": "Sports-Baseball", "KXMLBNLMVP": "Sports-Baseball",
    "KXMLBNLHAARON": "Sports-Baseball", "KXMLBNLCY": "Sports-Baseball",
    "KXMLBALMVP": "Sports-Baseball", "KXMLBALCY": "Sports-Baseball",
    "KXMLBALHAARON": "Sports-Baseball", "KXMLBSTATCOUNT": "Sports-Baseball",
    "KXMLBGAME": "Sports-Baseball", "KXLEADERMLBTRIPLES": "Sports-Baseball",
    "KXMLBEOTY": "Sports-Baseball", "KXMLBNLROTY": "Sports-Baseball",
    "KXMLBALROTY": "Sports-Baseball", "KXMLBPLAYOFFS": "Sports-Baseball",
    "KXMLBBESTRECORD": "Sports-Baseball", "KXMLBWORSTRECORD": "Sports-Baseball",
    "KXMLBWSTREAK": "Sports-Baseball", "KXMLBLSTREAK": "Sports-Baseball",
    "KXNEXTTEAMMLB": "Sports-Baseball", "KXNEXTTEAMSKUBAL": "Sports-Baseball",
    # Sports-Soccer — new sub-series
    "KXWCGROUPWIN": "Sports-Soccer", "KXWCGROUPQUAL": "Sports-Soccer",
    "KXBRASILEIROTOPX": "Sports-Soccer", "KXBRASILEIROTOTAL": "Sports-Soccer",
    "KXBRASILEIROSPREAD": "Sports-Soccer", "KXBRASILEIROGAME": "Sports-Soccer",
    "KXWCGOALLEADER": "Sports-Soccer", "KXMLSCUP": "Sports-Soccer",
    "KXBALLONDOR": "Sports-Soccer", "KXEPLGOAL": "Sports-Soccer",
    "KXUSL": "Sports-Soccer", "KXUEL": "Sports-Soccer",
    "KXUECL": "Sports-Soccer", "KXEFLCHAMPIONSHIP": "Sports-Soccer",
    "KXLEADERUCLGOALS": "Sports-Soccer", "KXARGPREMDIVGAME": "Sports-Soccer",
    "KXFIFAGAME": "Sports-Soccer", "KXBELGIANPLGAME": "Sports-Soccer",
    # Sports-Golf — new sub-series
    "KXPGAMAJORWIN": "Sports-Golf", "KXDPWORLDTOURMAKECUT": "Sports-Golf",
    # Sports-Racing — new sub-series
    "KXNASCARAUTOPARTSSERIES": "Sports-Racing",
    "KXNASCARTRUCKSERIES": "Sports-Racing", "KXNASCARTOP5": "Sports-Racing",
    "KXNASCARTOP10": "Sports-Racing", "KXNASCARTOP3": "Sports-Racing",
    "KXNASCARTOP20": "Sports-Racing", "KXINDYCARSERIES": "Sports-Racing",
    # Sports-Tennis — new sub-series
    "KXATPSETWINNER": "Sports-Tennis", "KXMOMEN": "Sports-Tennis",
    "KXFOMEN": "Sports-Tennis",
    # Sports (generic) — lacrosse, misc
    "KXNCAALAXFINAL": "Sports", "KXLAXTEWAARATON": "Sports",
    "KXFIGHTMENTION": "Sports-MMA", "KXUFCFIGHT": "Sports-MMA",
    # ---- Batch 4: 2026-03-22 ----
    # Entertainment
    "KXACTORWHITELOTUS": "Entertainment",
    "KXRANKLISTIFPIARTIST": "Entertainment",
    "KXLOVEOVERBOARD": "Entertainment",
    "KXLEASTSTREAMEDMORECHAOS": "Entertainment",
    "KXFEATURETRIPPIERED": "Entertainment",
    "KXBIGBROTHERBRAZIL": "Entertainment",
    "KXTOPSONGSPOTIFYUSA": "Entertainment",
    "KXROGANGUEST": "Entertainment",
    "KXPERFORMBONDSONG": "Entertainment",
    "KXFEATUREDRAKE": "Entertainment",
    "KXTOURNAMENTOFCHAMPIONS": "Entertainment",
    "KXROLEINPRODUCTIONDOOMSDAY": "Entertainment",
    "KXRANKLISTDJMAGCLUBS": "Entertainment",
    "KXVENUEPERFORMANCEYE": "Entertainment",
    "KXTOPSONGSPOTIFY": "Entertainment",
    "KXSURVIVORELIMINATION": "Entertainment",
    "KXMEDIACOVERSI": "Entertainment",
    # Sports-Soccer
    "KXFACUP": "Sports-Soccer",
    "KXNEXTMANAGERMANU": "Sports-Soccer",
    "KXEPLFIRSTGOAL": "Sports-Soccer",
    "KXSERIEATOP4": "Sports-Soccer",
    "KXSERIEARELEGATION": "Sports-Soccer",
    "KXNEXTMANAGEREPL": "Sports-Soccer",
    "KXEPLTOP6": "Sports-Soccer",
    "KXEPLTOP2": "Sports-Soccer",
    "KXEPLRELEGATION": "Sports-Soccer",
    "KXBRASILEIRO": "Sports-Soccer",
    "KXLALIGATOP4": "Sports-Soccer",
    "KXLALIGARELEGATION": "Sports-Soccer",
    "KXCOPADELREY": "Sports-Soccer",
    # Sports-NFL
    "KXNFLNEXTTD": "Sports-NFL",
    "KXCOACHOUTNFL": "Sports-NFL",
    # Sports-NBA
    "KXLEADERNBASTL": "Sports-NBA",
    # Sports-Baseball
    "KXLEADERMLBHR": "Sports-Baseball",
    "KXMLBNLRELOTY": "Sports-Baseball",
    "KXMLBALRELOTY": "Sports-Baseball",
    # Sports-Golf
    "KXPGAMAJORTOP10": "Sports-Golf",
    # Sports-Racing
    "KXMOTOGPRACE": "Sports-Racing",
    # Sports-Boxing/MMA
    "KXWBCBANTAMWEIGHTTITLE": "Sports-MMA",
    "KXWBCMIDDLEWEIGHTTITLE": "Sports-MMA",
    "KXWBCFLYWEIGHTTITLE": "Sports-MMA",
    # Sports (generic)
    "KXMOWOMEN": "Sports",
    "KXFOWOMEN": "Sports",
    "KXABAGAME": "Sports-Basketball",
    "KXAFLGAME": "Sports",
    "KXACBGAME": "Sports-Basketball",
    # Economics
    "USDJPYH": "Economics",
    "KXNASDAQ100MAXY": "Economics",
    "KXCBDECISIONAUSTRALIA": "Economics",
    "KXCBDECISIONBRAZIL": "Economics",
    "KXCBDECISIONENGLAND": "Economics",
    "KXCBDECISIONEU": "Economics",
    "KXCBDECISIONKOREA": "Economics",
    "KXCBDECISIONMEXICO": "Economics",
    "KXCBDECISIONRUSSIA": "Economics",
    # Politics-US
    "KXTRUMPCOUNTRIES": "Politics-US",
    "KXTRUMPMEETING": "Politics-US",
    "GOVPARTYVT": "Politics-US", "GOVPARTYAL": "Politics-US",
    "GOVPARTYAR": "Politics-US", "GOVPARTYAZ": "Politics-US",
    "GOVPARTYCO": "Politics-US", "GOVPARTYCT": "Politics-US",
    "GOVPARTYDE": "Politics-US", "GOVPARTYFL": "Politics-US",
    "GOVPARTYGA": "Politics-US", "GOVPARTYHI": "Politics-US",
    "GOVPARTYIA": "Politics-US", "GOVPARTYID": "Politics-US",
    "GOVPARTYIL": "Politics-US", "GOVPARTYIN": "Politics-US",
    "GOVPARTYKS": "Politics-US", "GOVPARTYKY": "Politics-US",
    "GOVPARTYLA": "Politics-US", "GOVPARTYMA": "Politics-US",
    "GOVPARTYMD": "Politics-US", "GOVPARTYME": "Politics-US",
    "GOVPARTYMI": "Politics-US", "GOVPARTYMN": "Politics-US",
    "GOVPARTYMO": "Politics-US", "GOVPARTYMS": "Politics-US",
    "GOVPARTYMT": "Politics-US", "GOVPARTYNC": "Politics-US",
    "GOVPARTYND": "Politics-US", "GOVPARTYNE": "Politics-US",
    "GOVPARTYNH": "Politics-US", "GOVPARTYNM": "Politics-US",
    "GOVPARTYNV": "Politics-US", "GOVPARTYOH": "Politics-US",
    "GOVPARTYOK": "Politics-US", "GOVPARTYOR": "Politics-US",
    "GOVPARTYPA": "Politics-US", "GOVPARTYRI": "Politics-US",
    "GOVPARTYSC": "Politics-US", "GOVPARTYSD": "Politics-US",
    "GOVPARTYTN": "Politics-US", "GOVPARTYTX": "Politics-US",
    # Economics (travel/economic indicators)
    "KXTSAW": "Economics",
    # Geopolitics
    "KXVISITVENEZUELA": "Geopolitics",
    # Politics-International
    "KXPERUPRES": "Politics-International",

    # ---- Batch 5: 2026-03-22 ----
    # Entertainment — music album releases
    "KXALBUMRELEASEDATEDUALIPA": "Entertainment",
    "KXALBUMRELEASEDATEFRANK": "Entertainment",
    "KXALBUMRELEASEDATEJCOLE": "Entertainment",
    "KXALBUMRELEASEDATELUCKI": "Entertainment",
    "KXALBUMRELEASEDATETRAVIS": "Entertainment",
    "KXALBUMRELEASEDATETRIPPIE": "Entertainment",
    "KXALBUMRELEASEDATEUZI": "Entertainment",
    "KXALBUMRELEASEDATEYEAT": "Entertainment",
    "KXALBUMRELEASENBAYB": "Entertainment",
    "KXALBUMRELEASETRAVYE": "Entertainment",
    "KXSPOTIFYALBUMRELEASEDATEBABYBOI": "Entertainment",
    "KXSONGRELEASEDATEPC": "Entertainment",
    "BILLBOARDPEAKLLL": "Entertainment", "BILLBOARDPEAKWW": "Entertainment",
    # Entertainment — TV/streaming
    "KXACTORSONNYCROCKETT": "Entertainment",
    "KXDAILYSHOW": "Entertainment",
    "KXMEDIARELEASEQUIETPLACE3": "Entertainment",
    "KXMEDIARELEASESCREAM8": "Entertainment",
    "KXPERFORMROLEBRITNEY": "Entertainment",
    "KXROLEATEVENTLOLLA": "Entertainment",
    "KXROLLINGSTONECOVER": "Entertainment",
    "KXSHOWENDFAMILYGUY": "Entertainment",
    "KXSHOWENDSIMPSONS": "Entertainment",
    "KXSNLMENTION": "Entertainment",
    "KXSPINOFFTELLMELIES": "Entertainment",
    "KXTVSEASONRELEASEACOURTOFTHORNSANDROSES": "Entertainment",
    "KXTVSHOWSCANCELLED": "Entertainment",
    "KXTWOW": "Entertainment",  # Winds of Winter
    "KXVINE": "Entertainment",  # Vine revival
    "KXCOLLEGEGAMEDAYGUEST": "Entertainment",
    "KXBEZELP": "Entertainment", "KXBEZELR": "Entertainment",
    "KXBEZELRO": "Entertainment", "KXBEZELROL": "Entertainment",
    "KXBEZELTBBGMT": "Entertainment", "KXBEZELD": "Entertainment",
    "KXBEZELOMOON": "Entertainment",
    "KXBANDANTES": "Entertainment",
    "KXMETGALA": "Entertainment",
    "KXMARRIAGEBELICHICKHUDSON": "Entertainment",
    "KXTOPALBUMRECORDSWAG": "Entertainment",
    "KXTOPSONGS": "Entertainment",
    "KXSPOTIFYARTISTW": "Entertainment",
    "KXSPOTIFYSONGCITYATLANTAW": "Entertainment",
    "KXSPOTIFYSONGCITYCHICAGOW": "Entertainment",
    "KXSPOTIFYSONGCITYLAW": "Entertainment",
    "KXSPOTIFYSONGCITYMIAMIW": "Entertainment",
    "KXSPOTIFYSONGCITYNASHVILLEW": "Entertainment",
    "KXSPOTIFYSONGCITYNYCW": "Entertainment",
    "KXSPOTIFYW": "Entertainment",
    "KXSPOTIFYAUSTRALIAD": "Entertainment",
    # Sports-Soccer — league games
    "KXAPFDDH": "Sports-Soccer", "KXAPFDDHGAME": "Sports-Soccer",
    "KXARGLNBGAME": "Sports-Soccer",
    "KXBBLGAME": "Sports-Soccer", "KXBBSERIEAGAME": "Sports-Soccer",
    "KXBELGIANPL": "Sports-Soccer",
    "KXBUNDESLIGA1H": "Sports-Soccer", "KXBUNDESLIGAGAME": "Sports-Soccer",
    "KXBUNDESLIGASPREAD": "Sports-Soccer", "KXBUNDESLIGATOTAL": "Sports-Soccer",
    "KXBUNDESLIGA2GAME": "Sports-Soccer",
    "KXCOPPAITALIA": "Sports-Soccer",
    "KXDFBPOKAL": "Sports-Soccer",
    "KXEKSTRAKLASA": "Sports-Soccer",
    "KXHNLGAME": "Sports-Soccer",
    "KXMLSGAME": "Sports-Soccer", "KXMLSSPREAD": "Sports-Soccer", "KXMLSTOTAL": "Sports-Soccer",
    "KXNLGAME": "Sports-Soccer",
    "KXNWSLGAME": "Sports-Soccer",
    "KXPERLIGA1": "Sports-Soccer",
    "KXSERIEA1H": "Sports-Soccer", "KXSERIEASPREAD": "Sports-Soccer",
    "KXSERIEATOTAL": "Sports-Soccer", "KXSERIEBGAME": "Sports-Soccer",
    "KXSLGREECE": "Sports-Soccer", "KXSLGREECEGAME": "Sports-Soccer",
    "KXSWISSLEAGUEGAME": "Sports-Soccer",
    "KXTHAIL1": "Sports-Soccer", "KXTHAIL1GAME": "Sports-Soccer",
    "KXUCLFINALIST": "Sports-Soccer", "KXUCLRO4": "Sports-Soccer", "KXUCLWGAME": "Sports-Soccer",
    "KXURYPDGAME": "Sports-Soccer",
    "KXUSLGAME": "Sports-Soccer",
    "KXVENFUTVEGAME": "Sports-Soccer",
    "KXVTBGAME": "Sports-Soccer",
    "KXSOCCERTRANSFER": "Sports-Soccer",
    "KXRELOCATEUNITED": "Sports-Soccer",
    # Sports-Hockey
    "KXNCAAHOCKEYGAME": "Sports-Hockey",
    "KXSHLGAME": "Sports-Hockey",  # Swedish Hockey League
    # Sports-Basketball
    "KXNBA1HWINNER": "Sports-NBA", "KXNBA2HWINNER": "Sports-NBA", "KXNBA3D": "Sports-NBA",
    "KXNBALOTTERYODDS": "Sports-NBA",
    "KXMARMAD3D": "Sports-NBA", "KXMARMADPTS": "Sports-NBA", "KXMARMADSEEDSUM": "Sports-NBA",
    "KXBSLGAME": "Sports-Basketball",
    # Sports-Baseball
    "KXMLBALCENT": "Sports-Baseball", "KXMLBALCPOTY": "Sports-Baseball",
    "KXMLBALEAST": "Sports-Baseball", "KXMLBALWEST": "Sports-Baseball",
    "KXMLBNLCENT": "Sports-Baseball", "KXMLBNLCPOTY": "Sports-Baseball",
    "KXMLBNLEAST": "Sports-Baseball", "KXMLBNLMOTY": "Sports-Baseball",
    "KXMLBNLWEST": "Sports-Baseball", "KXMLBSTAT": "Sports-Baseball",
    # Sports-Golf
    "KXBRYSONCOURSERECORDS": "Sports-Golf",
    "KXPGASTROKEMARGIN": "Sports-Golf",
    "KXPGATIGER": "Sports-Golf",
    # Sports-MMA / Boxing
    "KXBOXING": "Sports-MMA",
    # Sports-Tennis
    "KXWTACHALLENGERMATCH": "Sports-Tennis", "KXWTAMATCH": "Sports-Tennis",
    # Sports-NFL (college football)
    "KXCOACHOUTNCAAFB": "Sports-NFL",
    "KXNCAAFAPRANK": "Sports-NFL",
    "KXNFLDRAFTRB": "Sports-NFL",
    "KX1STHOMEGAME": "Sports-NFL",
    "KXBILLS": "Sports-NFL",
    "KXARODGRETIRE": "Sports-NFL",
    # Sports-Rugby
    "KXRUGBYFRA14MATCH": "Sports-Rugby",
    # Sports-Cricket
    "KXNCAAMLAXGAME": "Sports",  # lacrosse
    # Economics
    "COSTCOHOTDOG": "Economics",
    "KXBARRELS": "Economics",
    "KXBUILDPERMS": "Economics",
    "KXCREDITRATING": "Economics",
    "KXJPMCEOCHANGE": "Economics",
    "KXMORTGAGERATE": "Economics",
    "KXMUSKWEALTH": "Economics",
    "KXNHSALES": "Economics",  # new home sales
    "KXOILRIGS": "Economics",
    "KXQATARLNGPROD": "Economics",
    "KXSEAHOMEVAL": "Economics",
    "KXSTRIPEIPO": "Economics",
    "KXIPOSTARLINK": "Economics",
    "KXTOP3WEALTH": "Economics",
    "KXTRILLIONAIRE": "Economics",
    "KXUKRETAIL": "Economics",
    "KXUSDIRR": "Economics",
    "KXUSHOMEVAL": "Economics",
    "KXUSRETAIL": "Economics",
    "RENTNYC": "Economics",
    "KXNYCRENTFREEZE": "Economics", "KXNYCRENTSY": "Economics",
    "KXBOSHOMEVAL": "Economics",
    "KXUKRENEWOB": "Economics",
    "KXEVSHARE": "Economics",
    "APPLEUS": "Economics",  # Apple US data
    "HIGHUS": "Economics",   # high-yield
    "HOMEUS": "Economics",
    "KXMEXCUBOIL": "Economics",
    "KXYPFARGENTINA": "Economics",
    "KXCORPTAXCUT": "Economics",
    "KXCRYPTOCAPGAIN": "Economics",
    "KXBOEING": "Economics",
    "KXSPRLVL": "Economics",   # some price level series
    "KXNYCPROPERTYTAX": "Economics",
    "KXNYCTAXBILLIONS": "Economics", "KXNYCTAXMILLIONS": "Economics",
    "KXNYCMINWAGE": "Economics",
    "KXNYCGROCERY": "Economics",
    "KXCABILLIONAIRETAX": "Economics",
    # Technology
    "KXAILEGISLATION": "Technology",
    "KXPS6": "Technology",
    "KXQUANTUM": "Technology",
    "KXSOCIALMEDIABAN": "Technology",
    "KXSTEAMPRICE": "Technology",
    "KXTECHLAYOFF": "Technology",
    "KXMTGSWITCH": "Technology",  # Magic: The Gathering (card game digital?)
    "KXSNAPRESTRICT": "Technology",
    # Politics-US
    "KXAGENCYELIM": "Politics-US",
    "KXATF": "Politics-US",
    "KXAOCSENATE": "Politics-US",
    "KXAPRPOTUS": "Politics-US",
    "KXCAFRAUD": "Politics-US",
    "KXCALIFORNIALEAVE": "Politics-US",
    "KXCARROUT": "Politics-US",
    "KXCONCEALEDRECIPROCITY": "Politics-US",
    "KXCONGESTIONEND": "Politics-US",
    "KXCONSTAMEND": "Politics-US",
    "KXFREEBUSES": "Politics-US",
    "KXICEREFORM": "Politics-US",
    "KXLUTNICKOUT": "Politics-US",
    "KXMARALAGO": "Politics-US",
    "KXMULLINCONF": "Politics-US",
    "KXNDJOINCONF": "Politics-US",
    "KXNEXTSPEAKER": "Politics-US",
    "KXNYAIBILL": "Politics-US",
    "KXNYCBILLIONAIRES": "Politics-US",
    "KXNYCCHILDCARE": "Politics-US",
    "KXNYCCORPORATETAX": "Politics-US",
    "KXNYCDEPTSAFETY": "Politics-US",
    "KXPOPCHANGENYC": "Politics-US",
    "KXPOPCHANGESTATE10": "Politics-US",
    "KXREPRODUCTIVEMEASURES": "Politics-US",
    "KXRETIREBACON": "Politics-US",
    "KXRETIREMACE": "Politics-US",
    "KXRUNBYMIDTERM": "Politics-US",
    "KXSENATECONFIRM": "Politics-US",
    "KXSTATE": "Politics-US",
    "KXVANCERUBIORUN": "Politics-US",
    "KXWAINCOMETAX": "Politics-US",
    "KXWITHDRAW": "Politics-US",
    "KXZERORATE": "Politics-US",
    "KX538APPROVE": "Politics-US",
    "KXBESSENTMTPMENTION": "Politics-US",
    "KXMTPMENTION": "Politics-US",
    "KXNYTHEAD": "Politics-US",
    "KXCHRISTAYLORCOUNTIES": "Politics-US",
    "KXRELOCATIONCHI": "Politics-US",
    "KXACAHSAFSA": "Politics-US",
    "KXPRICEINCREASEAZICEDTEA": "Economics",
    "KXPERMIT": "Politics-US",
    "KXVISITNYC": "Politics-US",
    "KXNYCSNOWM": "Science-Climate",
    # Politics-International
    "KXAFRICALEADEROUT": "Politics-International",
    "KXAMBMALAY": "Politics-International",
    "KXBOUGAINVILLEIND": "Politics-International",
    "KXBRICS": "Geopolitics",
    "KXCHLLDP": "Politics-International",
    "KXCHNSL": "Politics-International",
    "KXEUEXIT": "Politics-International",
    "KXEUEXPANSION": "Politics-International",
    "KXMOVPARISRUNOFF": "Politics-International",
    "KXMOVVAREDISTRICT": "Politics-International",
    "KXNORDSTREAM2": "Geopolitics",
    "KXPERUIMPEACH": "Politics-International",
    "KXSPAINBULLFIGHTING": "Politics-International",
    "KXSWENCOUNTERS": "Politics-International",
    "KXXISUCCESSOR": "Politics-International",
    "KXSECQUARTERLY": "Politics-International",
    "KXSECSTATEIN": "Politics-International",
    "KXSECSTATEVISIT": "Politics-International",
    "EUCLIMATE": "Science-Climate",
    "INDIACLIMATE": "Science-Climate",
    "USCLIMATE": "Science-Climate",
    # Science-Climate — weather (city-specific patterns)
    "KXARCTICICEMAX": "Science-Climate",
    "KXCO2LEVEL": "Science-Climate",
    "KXWARMING": "Science-Climate",
    "KXCHISNOWM": "Science-Climate",
    "KXAUSSNOWM": "Science-Climate", "KXBOSSNOWM": "Science-Climate",
    "KXMIASNOWM": "Science-Climate", "KXPHILSNOWM": "Science-Climate",
    "KXSEASNOWM": "Science-Climate", "KXSFOSNOWM": "Science-Climate",
    "KXSLCSNOWM": "Science-Climate",
    "KXRAINCHIM": "Science-Climate", "KXRAINDALM": "Science-Climate",
    "KXRAINDENM": "Science-Climate", "KXRAINHOUM": "Science-Climate",
    "KXRAINLAXM": "Science-Climate", "KXRAINMIAM": "Science-Climate",
    "KXRAINNYC": "Science-Climate", "KXRAINNYCM": "Science-Climate",
    "KXRAINSEAM": "Science-Climate", "KXRAINSFOM": "Science-Climate",
    "KXRAINAUSM": "Science-Climate",
    "KXHIGHTNOLA": "Science-Climate",
    "KXLOWTMIA": "Science-Climate", "KXLOWTNYC": "Science-Climate",
    "KXLOWTPHIL": "Science-Climate",
    "KXMODELHIGH": "Science-Climate",
    "KXMETEOR": "Science",
    # Science-Health
    "KXPOLIOELIM": "Science-Health",
    "KXMICHELINNYC3": "Science-Health",  # Michelin stars? Actually Entertainment
    # Entertainment (correction)
    "KXMICHELINNYC3": "Entertainment",
    "KXPUBLICBECKHAM": "Entertainment",
    "KXNETWORTHKAICENAT": "Entertainment",
    "KXNETWORTHROYLEE": "Entertainment",
    "KXNEWTAYLOR": "Entertainment",
    "KXMOONMAN": "Entertainment",
    "KXSTRMRSOTY": "Entertainment",
    "KXRELEASEMAXWELL": "Entertainment",
    "KXFYREFESTPRICE": "Entertainment",
    "KXMILLENNIUM": "Entertainment",
    # Crypto
    "KXSOL15M": "Crypto", "KXSOLMAXMON": "Crypto", "KXSOLMINMON": "Crypto",
    "KXSOLD26": "Crypto",
    "KXUSFUND": "Crypto",   # crypto/investment fund
    "KXSAFEBANK": "Crypto",
    # Science
    "KXARTEMISII": "Science",
    "KXUSTESTSMATH": "Science", "KXUSTESTSREADING": "Science",
    "KXPRIMEENGCONSUMPTION": "Science",
    "KXMARMAD3D": "Sports-NBA",  # (correct, March Madness)
    # Sports-Golf (additional)
    "KXPGASTROKEMARGIN": "Sports-Golf",
    "KXACQANNOUNCECAESARS": "Economics",
    "KXACQUANNOUNCEPINS": "Economics",
    # Misc
    "KXCH11": "Economics",  # Chapter 11 bankruptcy
    "KXBANKRUPTCY": "Economics",
    "KXBANKRUPTS": "Economics",
    "KXRIPPLINGDEEL": "Economics",  # Rippling vs. Deel
    "KXCASEWINSHOHEI": "Sports-Baseball",  # Shohei Ohtani case
    "KXMARMAD3D": "Sports-NBA",
    "KXNDJOINCONF": "Sports-NFL",  # Notre Dame joining conference
    "KXMLBALCENT": "Sports-Baseball",
    "KXUSACOMPANYSTAKE": "Economics",
    "KXTRAVELDOWNGRADE": "Politics-US",

    # ---- Batch 6: 2026-03-22 ----
    # Entertainment — celebrity/media
    "AUCTIONPRICETREY": "Entertainment",
    "KXENGAGEMENTBOBBIALTHOFF": "Entertainment",
    "KXENGAGEMENTBOSAAILIFF": "Entertainment",
    "KXENGAGEMENTDARTBEER": "Entertainment",
    "KXENGAGEMENTDUNSKE": "Entertainment",
    "KXENGAGEMENTISHOWSPEED": "Entertainment",
    "KXENGAGEMENTMEGKLAY": "Entertainment",
    "KXENGAGEMENTPUKA": "Entertainment",
    "KXENGAGEMENTSWEENEYBRUAN": "Entertainment",
    "KXENGAGEMENTTATEJACKHUGHES": "Entertainment",
    "KXENGAGEMENTTIMOTHEEKYLIE": "Entertainment",
    "KXENGAGEMENTTOMBRADYEARLE": "Entertainment",
    "KXESDEEKID": "Entertainment",
    "KXFEATURETRAVISSCOTT": "Entertainment",
    "KXFEATUREZLARSSON": "Entertainment",
    "KXFOXNEWSMENTION": "Entertainment",
    "KXGAMERELEASE": "Entertainment",
    "KXGOLIVEKAICENAT": "Entertainment",
    "KXHELLCAT": "Entertainment",
    "KXINTERSTELLAR": "Entertainment",
    "KXJUMANJI3DELAY": "Entertainment",
    "KXKPOPDH2": "Entertainment",
    "KXLIPATURNERLOCATION": "Entertainment",
    "KXBABYNAMEBOY": "Entertainment",
    "KXBABYNAMEGIRL": "Entertainment",
    "KXVENUEPERFORMANCEMSG": "Entertainment",
    "KXVENUEPERFORMANCESPHERE": "Entertainment",
    "KXMOVIERELEASEINTERSTELLAR": "Entertainment",
    # Sports-Soccer
    "KXDENSUPERLIGAGAME": "Sports-Soccer",
    "KXDIMAYORGAME": "Sports-Soccer",
    "KXECULP": "Sports-Soccer", "KXECULPGAME": "Sports-Soccer",
    "KXEGYPLGAME": "Sports-Soccer",
    "KXEKSTRAKLASAGAME": "Sports-Soccer",
    "KXELHGAME": "Sports-Soccer",
    "KXEPLSPREAD": "Sports-Soccer",
    "KXEREDIVISIEGAME": "Sports-Soccer",
    "KXGBLGAME": "Sports-Soccer",
    "KXKNVBCUP": "Sports-Soccer",
    "KXKLEAGUE": "Sports-Soccer",
    "KXLALIGA1H": "Sports-Soccer", "KXLALIGA2GAME": "Sports-Soccer",
    "KXLALIGASPREAD": "Sports-Soccer", "KXLALIGATOTAL": "Sports-Soccer",
    "KXLIGAMXGAME": "Sports-Soccer", "KXLIGAMXSPREAD": "Sports-Soccer",
    "KXLIGAMXTOTAL": "Sports-Soccer",
    "KXLIGAPORTUGAL": "Sports-Soccer", "KXLIGAPORTUGALGAME": "Sports-Soccer",
    "KXLIGUE11H": "Sports-Soccer", "KXLIGUE1GAME": "Sports-Soccer",
    "KXLIGUE1SPREAD": "Sports-Soccer", "KXLIGUE1TOTAL": "Sports-Soccer",
    "KXLIIGAGAME": "Sports-Soccer",
    "KXJOINRONALDO": "Sports-Soccer",
    # Sports-Basketball
    "KXKBLGAME": "Sports-Basketball",
    "KXEUROLEAGUEGAME": "Sports-Basketball",
    # Sports-Hockey
    "KXKHLGAME": "Sports-Hockey",
    "KXDELGAME": "Sports-Hockey",
    # Sports-Tennis
    "KXGRANDSLAMJFONSECA": "Sports-Tennis",
    # Sports-NFL
    "KXKELCERETIRE": "Sports-NFL",
    "KXNDJOINCONF": "Sports-NFL",
    # Esports
    "KXCODGAME": "Esports",
    "KXLOLMAP": "Esports",
    "KXLNBELITEGAME": "Esports",
    # Economics
    "KXDEFAULT": "Economics",
    "KXDENHOMEVAL": "Economics",
    "KXEHSALES": "Economics",
    "KXELECTRICM3": "Economics",
    "KXECONPATH": "Economics",
    "KXFERT": "Economics",
    "KXFREDDIE": "Economics",
    "KXHOUHOMEVAL": "Economics",
    "KXHOUSINGSTART": "Economics",
    "KXINXMINY": "Economics",
    "KXIPOAIRTABLE": "Economics", "KXIPOANDURIL": "Economics",
    "KXIPOAPPSFLYER": "Economics", "KXIPOBEASTINDUSTRIES": "Economics",
    "KXIPOBREX": "Economics", "KXIPOCLUELY": "Economics",
    "KXIPODEEL": "Economics", "KXIPODISCORD": "Economics",
    "KXIPOFANNIE": "Economics", "KXIPOGLEAN": "Economics",
    "KXIPOOLIPOP": "Economics", "KXIPORAMP": "Economics",
    "KXIPORIPPLING": "Economics", "KXIPOWHOOP": "Economics",
    "KXIRSCOLLECT": "Economics",
    "KXJAPANFOODTAX": "Economics",
    "KXKRAKENBANKPUBLIC": "Economics",
    "KXLIVENATIONUS": "Economics",
    "KXSOTHLEAVE": "Economics",
    "KXHMONTHRANGE": "Economics",
    "KXIRONMAN": "Economics",
    # Economics-Fed
    "KXFEDCHGCOUNT": "Economics-Fed",
    "KXFEDDC": "Economics-Fed",
    "KXFEDEMPLOYEES": "Economics-Fed",
    "KXFEDLEADJUNE": "Economics-Fed",
    # Technology
    "KXBUSHBY": "Science",  # human endurance journey
    "KXERUPTSUPER": "Science",
    "KXGUINEAWORM": "Science-Health",
    # Politics-US
    "KXDEPORTATIONS": "Politics-US",
    "KXDOED": "Politics-US",
    "KXDRAINTHESWAMP": "Politics-US",
    "KXDST": "Politics-US",
    "KXEVERIFY": "Politics-US",
    "KXFESTIVALEVENTDNCMIDTERMS": "Politics-US",
    "KXFISAEXTEND": "Politics-US",
    "KXHOUSETURNOUT": "Politics-US",
    "KXHOWMANYSPEAKERHOUSE": "Politics-US",
    "KXIMPEACHJUDGE": "Politics-US",
    "KXJONESACTREPEAL": "Politics-US",
    "KXJUULFLAVOR": "Politics-US",
    "KXKOSA": "Politics-US",
    "KXLAIOUT": "Politics-US",
    "KXLEAVECHERFILUS": "Politics-US", "KXLEAVEGROUPRAMI": "Politics-US",
    "KXLEAVEMILLS": "Politics-US", "KXLEAVESOCOMCOMMANDER": "Politics-US",
    "KXLEAVETISCH": "Politics-US",
    # Politics-International
    "KXBANCLAVICULAR": "Politics-International",
    "KXGOVFORMPL": "Politics-International",
    "KXHORMUZTRAFFIC": "Geopolitics",
    # Science-Climate — city weather patterns
    "KXHIGHAUS": "Science-Climate", "KXHIGHCHI": "Science-Climate",
    "KXHIGHDEN": "Science-Climate", "KXHIGHLAX": "Science-Climate",
    "KXHIGHMIA": "Science-Climate", "KXHIGHNY": "Science-Climate",
    "KXHIGHPHIL": "Science-Climate",
    "KXHIGHTATL": "Science-Climate", "KXHIGHTBOS": "Science-Climate",
    "KXHIGHTDAL": "Science-Climate", "KXHIGHTDC": "Science-Climate",
    "KXHIGHTHOU": "Science-Climate", "KXHIGHTLV": "Science-Climate",
    "KXHIGHTMIN": "Science-Climate", "KXHIGHTOKC": "Science-Climate",
    "KXHIGHTPHX": "Science-Climate", "KXHIGHTSATX": "Science-Climate",
    "KXHIGHTSEA": "Science-Climate", "KXHIGHTSFO": "Science-Climate",
    "KXLAXSNOWM": "Science-Climate", "KXHOUSNOWM": "Science-Climate",
    "KXJACWSNOWM": "Science-Climate", "KXDCSNOWM": "Science-Climate",
    "KXDALSNOWM": "Science-Climate", "KXDETSNOWM": "Science-Climate",
    "KXDENSNOWMB": "Science-Climate",
    "KXLOWTAUS": "Science-Climate", "KXLOWTCHI": "Science-Climate",
    "KXLOWTDEN": "Science-Climate", "KXLOWTLAX": "Science-Climate",
    "KXESVI": "Science-Climate",

    # ---- Batch 7: remaining 65 Kalshi markets (2026-03-22) ----
    # Previously missed entries (no KX prefix or not added)
    "EUEXIT": "Politics-International",
    "EUEXPANSION": "Politics-International",
    "EVSHARE": "Economics",
    "JPMCEOCHANGE": "Economics",
    # Additional Kalshi prefixes not yet in dict
    "KXFBUSTER": "Politics-US",          # filibuster
    "KXHYPE15M": "Crypto",               # HYPE token 15-min price
    "KXJPMCEONEW": "Economics",
    "KXJUDGEMENTDAYGAME": "Sports-Basketball",  # BallIsLife basketball 1v1
    "KXMLBALMOTY": "Sports-Baseball",
    "KXMOVIEDELAYODYSSEY": "Entertainment",
    "KXROLEATEVENTROLLING": "Entertainment",
    "KXSPOTIFYSONGCITYSANJUANW": "Entertainment",

}


def classify_kalshi_markets(dry_run: bool = False) -> dict:
    """
    Classify Kalshi markets with NULL primary_topic using series prefix matching.
    Falls back to question-based keyword matching for unmatched markets.
    Returns stats dict.
    """
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT market_id, COALESCE(event_ticker, market_id) AS ticker,
                      LOWER(COALESCE(question, '')) AS q
               FROM tracked_markets
               WHERE provider = 'kalshi' AND primary_topic IS NULL"""
        ).fetchall()

    logger.info(f"classify_kalshi: {len(rows):,} unclassified Kalshi markets to process")

    updates: list[tuple[str, str]] = []
    category_counts: dict[str, int] = {}

    for market_id, ticker, question in rows:
        # Extract series prefix (part before first '-')
        dash_pos = ticker.find('-')
        prefix = ticker[:dash_pos] if dash_pos > 0 else ticker
        category = _KALSHI_SERIES_RULES.get(prefix)
        # Fallback: use question-based keyword classifier
        if not category and question:
            category = _classify_question(question)
        if category:
            updates.append((category, market_id))
            category_counts[category] = category_counts.get(category, 0) + 1

    logger.info(
        f"classify_kalshi: matched {len(updates):,}/{len(rows):,} — "
        + ", ".join(f"{cat}={cnt}" for cat, cnt in sorted(category_counts.items(), key=lambda x: -x[1])[:10])
    )

    if not dry_run and updates:
        with get_conn() as conn:
            conn.executemany(
                "UPDATE tracked_markets SET primary_topic=? WHERE provider='kalshi' AND market_id=?",
                updates,
            )
            conn.commit()
        logger.info(f"classify_kalshi: committed {len(updates):,} updates")

    return {
        "total": len(rows),
        "classified": len(updates),
        "skipped": len(rows) - len(updates),
        "by_category": category_counts,
        "dry_run": dry_run,
    }


def run_full_classification(dry_run: bool = False) -> dict:
    """Run classification in multiple batches until all markets are classified."""
    total_classified = 0
    total_skipped = 0
    batch_num = 0
    while True:
        result = classify_polymarket_markets(batch_size=50_000, dry_run=dry_run)
        total_classified += result["classified"]
        total_skipped += result["skipped"]
        batch_num += 1
        # If nothing new was classified, we're done (remaining are truly unclassifiable)
        if result["classified"] == 0 or dry_run:
            break

    # Also classify Kalshi markets
    kalshi_result = classify_kalshi_markets(dry_run=dry_run)

    return {
        "batches": batch_num,
        "total_classified": total_classified,
        "total_skipped": total_skipped,
        "kalshi_classified": kalshi_result["classified"],
        "kalshi_skipped": kalshi_result["skipped"],
        "dry_run": dry_run,
    }


if __name__ == "__main__":
    import logging
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s — %(message)s")
    result = run_full_classification(dry_run=False)
    print(result)
