"""Static knowledge about Pokémon Boundless Black 2 v1.0.4."""

SUPPORTED_GAME_CODE = 'IMWE'
SUPPORTED_MD5 = {
    'fec7284494e3671fc0a04f5a52f40367': '1.0.4',
    'a8d6e92d742298a744979d8e07e72dca': '1.0.6',
}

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

# Regional forms: (species name, form number, region, expected types). A form is only
# used if the hack's data for it has exactly these types and real stats.
_T = {n: i for i, n in enumerate('Normal Fighting Flying Poison Ground Rock Bug Ghost Steel Fire '
                                 'Water Grass Electric Psychic Ice Dragon Dark Fairy'.split())}
REGIONAL_FORMS = [(n, f, r, tuple(_T[t] for t in ts.split('/'))) for n, f, r, ts in [
    ('Rattata', 1, 'Alola', 'Dark/Normal'), ('Raticate', 1, 'Alola', 'Dark/Normal'),
    ('Raichu', 1, 'Alola', 'Electric/Psychic'), ('Sandshrew', 1, 'Alola', 'Ice/Steel'),
    ('Sandslash', 1, 'Alola', 'Ice/Steel'), ('Vulpix', 1, 'Alola', 'Ice/Ice'),
    ('Ninetales', 1, 'Alola', 'Ice/Fairy'), ('Diglett', 1, 'Alola', 'Ground/Steel'),
    ('Dugtrio', 1, 'Alola', 'Ground/Steel'), ('Meowth', 1, 'Alola', 'Dark/Dark'),
    ('Persian', 1, 'Alola', 'Dark/Dark'), ('Geodude', 1, 'Alola', 'Rock/Electric'),
    ('Graveler', 1, 'Alola', 'Rock/Electric'), ('Golem', 1, 'Alola', 'Rock/Electric'),
    ('Grimer', 1, 'Alola', 'Poison/Dark'), ('Muk', 1, 'Alola', 'Poison/Dark'),
    ('Exeggutor', 1, 'Alola', 'Grass/Dragon'), ('Marowak', 1, 'Alola', 'Fire/Ghost'),
    ('Meowth', 2, 'Galar', 'Steel/Steel'), ('Ponyta', 1, 'Galar', 'Psychic/Psychic'),
    ('Rapidash', 1, 'Galar', 'Psychic/Fairy'), ('Slowpoke', 1, 'Galar', 'Psychic/Psychic'),
    ('Slowbro', 1, 'Galar', 'Poison/Psychic'), ('Slowking', 1, 'Galar', 'Poison/Psychic'),
    ("Farfetch'd", 1, 'Galar', 'Fighting/Fighting'), ('Weezing', 1, 'Galar', 'Poison/Fairy'),
    ('Mr. Mime', 1, 'Galar', 'Ice/Psychic'), ('Articuno', 1, 'Galar', 'Psychic/Flying'),
    ('Zapdos', 1, 'Galar', 'Fighting/Flying'), ('Moltres', 1, 'Galar', 'Dark/Flying'),
    ('Corsola', 1, 'Galar', 'Ghost/Ghost'), ('Zigzagoon', 1, 'Galar', 'Dark/Normal'),
    ('Linoone', 1, 'Galar', 'Dark/Normal'), ('Darumaka', 1, 'Galar', 'Ice/Ice'),
    ('Darmanitan', 2, 'Galar', 'Ice/Ice'), ('Yamask', 1, 'Galar', 'Ground/Ghost'),
    ('Stunfisk', 1, 'Galar', 'Ground/Steel'),
    ('Growlithe', 1, 'Hisui', 'Fire/Rock'), ('Arcanine', 1, 'Hisui', 'Fire/Rock'),
    ('Voltorb', 1, 'Hisui', 'Electric/Grass'), ('Electrode', 1, 'Hisui', 'Electric/Grass'),
    ('Typhlosion', 1, 'Hisui', 'Fire/Ghost'), ('Qwilfish', 1, 'Hisui', 'Dark/Poison'),
    ('Sneasel', 1, 'Hisui', 'Fighting/Poison'), ('Samurott', 1, 'Hisui', 'Water/Dark'),
    ('Lilligant', 1, 'Hisui', 'Grass/Fighting'), ('Zorua', 1, 'Hisui', 'Normal/Ghost'),
    ('Zoroark', 1, 'Hisui', 'Normal/Ghost'), ('Braviary', 1, 'Hisui', 'Psychic/Flying'),
    ('Sliggoo', 1, 'Hisui', 'Steel/Dragon'), ('Goodra', 1, 'Hisui', 'Steel/Dragon'),
    ('Avalugg', 1, 'Hisui', 'Ice/Rock'), ('Decidueye', 1, 'Hisui', 'Grass/Fighting'),
    ('Wooper', 1, 'Paldea', 'Poison/Ground'), ('Tauros', 1, 'Paldea', 'Fighting/Fighting'),
    ('Tauros', 2, 'Paldea', 'Fighting/Fire'), ('Tauros', 3, 'Paldea', 'Fighting/Water'),
]]
FORM_SHIFT = 11                # encounter/trainer value = species | form << 11
