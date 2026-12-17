"""Add the Forecast Channel weather patch to a City Folk main.dol (for the patcher).

The bundled patch data contains both boot modes. build_all.py regenerates it
from the reference discs; available() checks whether the data is installed.
"""

import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "gcpad"))
import patch_dol


def path(root=HERE):
    return os.path.join(root, "weather_patches.json")


def available(root=HERE):
    return os.path.exists(path(root))


MODES = ("disable_with_b", "enable_with_b")


def apply(data, rev, root=HERE, mode="disable_with_b"):
    if mode not in MODES:
        raise ValueError("unknown weather boot mode: %s" % mode)
    with open(path(root)) as source:
        p = json.load(source)[rev]
    if mode == "enable_with_b":
        if "enable_with_b" not in p:
            raise RuntimeError("weather data does not include the hold-B-to-enable mode; regenerate it")
        p = p["enable_with_b"]
    dol = patch_dol.Dol(data)
    for w in p["patches"]:
        fo = dol.v2f(w["address"])
        old = bytes.fromhex(w["old"])
        if fo is None or bytes(dol.d[fo : fo + len(old)]) != old:
            raise RuntimeError(
                "weather hook site 0x%08X is not stock; already patched, or another build" % w["address"]
            )
    for w in p["patches"]:
        new = bytes.fromhex(w["bytes"])
        fo = dol.v2f(w["address"])
        dol.d[fo : fo + len(new)] = new
    blob = bytes.fromhex(p["blob"])
    fo = dol.v2f(p["base"])
    # a Deluxe disc whose weather was switched off still has the code section; turning it back on reuses it
    if fo is not None and p["base"] in dol.addr and dol.size[dol.addr.index(p["base"])] == len(blob):
        dol.d[fo : fo + len(blob)] = blob
    else:
        dol.add_text(p["base"], blob)
    return bytes(dol.d)


def _variants(data, rev, root):
    """Each boot mode's hook sites as (mode, dol, [(entry, file offset, stock bytes, patched bytes, current bytes)])."""
    with open(path(root)) as source:
        p = json.load(source)[rev]
    dol = patch_dol.Dol(data)
    for mode, q in (("disable_with_b", p), ("enable_with_b", p.get("enable_with_b"))):
        if not q:
            continue
        out = []
        for w in q["patches"]:
            fo = dol.v2f(w["address"])
            old, new = bytes.fromhex(w["old"]), bytes.fromhex(w["bytes"])
            out.append((w, fo, old, new, bytes(dol.d[fo : fo + len(old)]) if fo is not None else None))
        yield mode, dol, out


def present(data, rev, root=HERE):
    """The boot mode of the weather patch already in this DOL (City Folk Deluxe builds ship with it), or None."""
    for mode, _, sites in _variants(data, rev, root):
        if all(cur == new for _, _, _, new, cur in sites):
            return mode
    return None


def remove(data, rev, root=HERE):
    """Put the stock instructions back at every weather hook, so the game uses its normal weather.
    The unused weather code section stays in the DOL; nothing branches into it any more."""
    for mode, dol, sites in _variants(data, rev, root):
        if all(cur == new for _, _, _, new, cur in sites):
            for w, fo, old, new, cur in sites:
                dol.d[fo : fo + len(old)] = old
            return bytes(dol.d)
    raise RuntimeError("the weather hooks in this disc are not the built-in weather patch; not touching them")
