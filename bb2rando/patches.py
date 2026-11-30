"""Optional gameplay patches (independent of the random seed)."""
import struct

from . import data
from .rom import RomError, build_narc, narc_parts


def apply_rare_candy_shop(rom):
    """Sell Rare Candies for 10 Poké Dollar in every normal Poké Mart tier."""
    items = rom.narc(data.ITEM_DATA)
    entry = bytearray(items.get(data.RARE_CANDY))
    struct.pack_into('<H', entry, 0, data.RARE_CANDY_PRICE)
    items.put(data.RARE_CANDY, bytes(entry))

    s, e = rom.file_range(rom.file_id(data.SHOPS))
    members, btnf = narc_parts(bytes(rom.data[s:e]))
    counts = rom.narc(data.SHOP_COUNTS)
    count_bytes = bytearray(counts.get(0))
    added = 0
    for i in data.NORMAL_MART_LISTS:
        lst = list(struct.unpack_from(f'<{len(members[i]) // 2}H', members[i]))
        if not lst or data.RARE_CANDY in lst:
            continue
        if count_bytes[i] != len(lst):
            continue                      # unexpected layout: leave this shop alone
        members[i] = members[i] + struct.pack('<H', data.RARE_CANDY)
        count_bytes[i] += 1
        added += 1
    try:
        rom.replace_file(data.SHOPS, build_narc(members, btnf))
        counts.put(0, bytes(count_bytes))
    except RomError as err:
        return f"Sonderbonbon kostet 10 ₽, aber die Ladenliste konnte nicht erweitert werden: {err}"
    return f"Sonderbonbons für 10 ₽ in {added} Pokémarkt-Stufen aufgenommen."

