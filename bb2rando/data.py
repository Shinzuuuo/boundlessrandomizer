"""Static knowledge about Pokémon Boundless Black 2 v1.0.4."""

SUPPORTED_GAME_CODE = 'IMWE'
SUPPORTED_MD5 = 'fec7284494e3671fc0a04f5a52f40367'   # Boundless Black 2 v1.0.4 (.nds)

# NARC paths (same as vanilla Black 2, but with an expanded species table)
TEXT = 'a/0/0/2'
PERSONAL = 'a/0/1/6'
LEARNSETS = 'a/0/1/8'
EVOLUTIONS = 'a/0/1/9'
MOVES = 'a/0/2/1'
SCRIPTS = 'a/0/5/6'
TRAINER_DATA = 'a/0/9/1'
TRAINER_POKE = 'a/0/9/2'
ENCOUNTERS = 'a/1/2/7'

TEXT_SPECIES = 90
TEXT_MOVES = 403

# Internal species indices holding real Pokémon. 650-709 are eggs, PokéStar
# props and vanilla forms; 1086+ are the hack's alternate forms.
VALID_RANGES = [(1, 649), (710, 1085)]

STARTERS = (495, 498, 501)                 # Snivy, Tepig, Oshawott
STARTER_SCRIPTS = (854, 794, 808, 878)     # scripts that give/compare the starter
STARTER_OVERLAY = 316                      # starter-selection screen (sprite table)

ENCOUNTER_BLOCK = 232                      # bytes per season table
ENCOUNTER_SLOTS = 56

# Names exactly as stored in the ROM (10-character limit).
LEGENDARY = frozenset("""
Articuno Zapdos Moltres Mewtwo Mew Raikou Entei Suicune Lugia Ho-Oh Celebi
Regirock Regice Registeel Latias Latios Kyogre Groudon Rayquaza Jirachi Deoxys Uxie Mesprit
Azelf Dialga Palkia Heatran Regigigas Giratina Cresselia Phione Manaphy Darkrai Shaymin Arceus
Victini Cobalion Terrakion Virizion Tornadus Thundurus Reshiram Zekrom Landorus Kyurem Keldeo
Meloetta Genesect Xerneas Yveltal Zygarde Diancie Hoopa Volcanion Silvally Cosmog Cosmoem
Solgaleo Lunala Nihilego Buzzwole Pheromosa Xurkitree Celesteela Kartana Guzzlord Necrozma
Magearna Marshadow Poipole Naganadel Stakataka Blacphalon Zeraora Meltan Melmetal Zacian
Zamazenta Eternatus Kubfu Urshifu Zarude Regieleki Regidrago Glastrier Spectrier Calyrex
Enamorus Chien-Pao Wo-Chien Ting-Lu Chi-Yu Koraidon Miraidon Okidogi Munkidori Fezandipti
Ogerpon Terapagos Pecharunt RagingBolt IronBouldr WalkngWake GougngFire IronLeaves
""".split()) | {"Type: Null", "Tapu Koko", "Tapu Lele", "Tapu Bulu", "Tapu Fini", "Iron Crown"}

# Moves trainers should not get when movesets are generated.
BAD_MOVES = frozenset({"Explosion", "Self-Destruct", "Selfdestruct", "Memento", "Final Gambit",
                       "Healing Wish", "Lunar Dance", "Curse", "Destiny Bond", "Perish Song",
                       "Struggle"})

# Rare Candy shop option
ITEM_DATA = 'a/0/2/4'
SHOPS = 'a/2/8/2'              # shop item lists (u16 item IDs)
SHOP_COUNTS = 'a/2/8/3'        # one byte per shop: number of items the game shows
NORMAL_MART_LISTS = range(0, 6)   # Poké Mart lists for the badge tiers
RARE_CANDY = 50
RARE_CANDY_PRICE = 1           # stored as price / 10  ->  10 Poké Dollar

# "Legendäre: selten" - chance per encounter area to place one legendary on a rare slot
RARE_LEGENDARY_CHANCE = 0.12

# TM/HM move table in arm9 (TM01-92, HM01-06, TM93-95). Compatibility bits in
# personal data at 0x28 use the same order. The hack's extra TM96-119 / HM07 use
# a different mechanism and are not used.
TM_TABLE_RAM = 0x02090C84
TM_COUNT = 101
TM_BITS_OFFSET = 0x28

# TM moves trainers should not get (recharge/charge turns, situational or variable power)
BAD_TM_MOVES = frozenset({"Hyper Beam", "Giga Impact", "SolarBeam", "Focus Punch", "Dream Eater",
                          "Fling", "Frustration", "Return", "Natural Gift", "Secret Power",
                          "Trick Room", "Telekinesis", "Ally Switch", "Captivate", "Snatch",
                          "Embargo", "Round", "Echoed Voice", "Retaliate", "Smack Down",
                          "Hidden Power", "Fly", "Dig", "Dive", "Cut"})
# Status TMs worth giving when the Pokémon learns no status move by level-up (in this order)
GOOD_TM_STATUS = ("Will-O-Wisp", "Thunder Wave", "Toxic", "Calm Mind", "Bulk Up", "Swords Dance",
                  "Dragon Dance", "Stealth Rock", "Roost", "Light Screen", "Reflect", "Taunt",
                  "Protect", "Substitute")
