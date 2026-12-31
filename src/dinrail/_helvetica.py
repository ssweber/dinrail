"""How wide the letters of Helvetica and Symbol are, in thousandths of the size.

Every PDF reader has these fonts, so a file only names them. The widths are Adobe's, from the Core14 font
metrics as ferrule has them, for the characters 32 to 255 of Windows-1252. 0 is for a code with no
character. The metrics carry this notice:

  Copyright (c) 1985, 1987, 1989, 1990, 1997 Adobe Systems Incorporated.  All Rights Reserved.
"""

from __future__ import annotations

from unicodedata import normalize

REGULAR = """
278 278 355 556 556 889 667 191 333 333 389 584 278 333 278 278 556 556 556 556 556 556 556 556
556 556 278 278 584 584 584 556 1015 667 667 722 722 667 611 778 722 278 500 667 556 833 722 778
667 778 722 667 611 722 667 944 667 667 611 278 278 278 469 556 333 556 556 500 556 556 278 556
556 222 222 500 222 833 556 556 556 556 333 500 278 556 500 722 500 500 500 334 260 334 584 0
556 0 222 556 333 1000 556 556 333 1000 667 333 1000 0 611 0 0 222 222 333 333 350 556 1000 333
1000 500 333 944 0 500 667 278 333 556 556 556 556 260 556 333 737 370 556 584 333 737 333 400
584 333 333 333 556 537 278 333 333 365 556 834 834 834 611 667 667 667 667 667 667 1000 722 667
667 667 667 278 278 278 278 722 722 778 778 778 778 778 584 778 722 722 722 722 667 667 611 556
556 556 556 556 556 889 500 556 556 556 556 278 278 278 278 556 556 556 556 556 556 556 584 611
556 556 556 556 500 556 500
"""

BOLD = """
278 333 474 556 556 889 722 238 333 333 389 584 278 333 278 278 556 556 556 556 556 556 556 556
556 556 333 333 584 584 584 611 975 722 722 722 722 667 611 778 722 278 556 722 611 833 722 778
667 778 722 667 611 722 667 944 667 667 611 333 278 333 584 556 333 556 611 556 611 556 333 611
611 278 278 556 278 889 611 611 611 611 389 556 333 611 556 778 556 556 500 389 280 389 584 0
556 0 278 556 500 1000 556 556 333 1000 667 333 1000 0 611 0 0 278 278 500 500 350 556 1000 333
1000 556 333 944 0 500 667 278 333 556 556 556 556 280 556 333 737 370 556 584 333 737 333 400
584 333 333 333 611 556 278 333 333 365 556 834 834 834 611 722 722 722 722 722 722 1000 722 667
667 667 667 278 278 278 278 722 722 778 778 778 778 778 584 778 722 722 722 722 667 667 611 556
556 556 556 556 556 889 556 556 556 556 556 278 278 278 278 611 611 611 611 611 611 611 584 611
611 611 611 611 556 611 556
"""

# The characters that Windows-1252 lacks and the font Symbol has, which every PDF reader has too. Each
# one with its code in that font and its width. Symbol has no bold.
SYMBOL = """
∀34:713 ∃36:549 ∋39:439 ∗42:500 −45:549 ≅64:549 Α65:722 Β66:667 Χ67:722 ∆68:612 Δ68:612 Ε69:611
Φ70:763 Γ71:603 Η72:722 Ι73:333 ϑ74:631 Κ75:722 Λ76:686 Μ77:889 Ν78:722 Ο79:722 Π80:768 Θ81:741
Ρ82:556 Σ83:592 Τ84:611 Υ85:690 ς86:439 Ω87:768 Ξ88:645 Ψ89:795 Ζ90:611 ∴92:863 ⊥94:658 α97:631
β98:549 χ99:549 δ100:494 ε101:439 φ102:521 γ103:411 η104:603 ι105:329 ϕ106:603 κ107:549 λ108:549
μ109:576 ν110:521 ο111:549 π112:549 θ113:521 ρ114:549 σ115:603 τ116:439 υ117:576 ϖ118:713 ω119:686
ξ120:493 ψ121:686 ζ122:494 ∼126:549 ϒ161:620 ′162:247 ≤163:549 ⁄164:167 ∞165:713 ♣167:753 ♦168:753
♥169:753 ♠170:753 ↔171:1042 ←172:987 ↑173:603 →174:987 ↓175:603 ″178:411 ≥179:549 ∝181:713
∂182:494 ≠185:549 ≡186:549 ≈187:549 ↵191:658 ℵ192:823 ℑ193:686 ℜ194:795 ℘195:987 ⊗196:768 ⊕197:768
∅198:823 ∩199:768 ∪200:768 ⊃201:713 ⊇202:713 ⊄203:713 ⊂204:713 ⊆205:713 ∈206:713 ∉207:713 ∠208:768
∇209:713 ∏213:823 √214:549 ⋅215:250 ∧217:603 ∨218:603 ⇔219:1042 ⇐220:987 ⇑221:603 ⇒222:987
⇓223:603 ◊224:494 〈225:329 ∑229:713 〉241:329 ∫242:274 ⌠243:686 ⌡245:686
"""

WIDTHS = {False: [int(w) for w in REGULAR.split()], True: [int(w) for w in BOLD.split()]}
SYMBOLS: dict[str, tuple[int, ...]] = {
    one[0]: tuple(int(n) for n in one[1:].split(":")) for one in SYMBOL.split()
}


def runs(text: str) -> list[tuple[bool, bytes]]:
    """The text in pieces, each one from Symbol or from Helvetica, as the codes of its font."""
    out: list[tuple[bool, bytes]] = []
    for letter in normalize("NFC", text):
        symbol = letter in SYMBOLS
        code = bytes([SYMBOLS[letter][0]]) if symbol else letter.encode("cp1252", "replace")
        if out and out[-1][0] == symbol:
            out[-1] = (symbol, out[-1][1] + code)
        else:
            out.append((symbol, code))
    return out


def missing(text: str) -> set[str]:
    """The characters that neither font has."""
    return {
        letter
        for letter in normalize("NFC", text)
        if letter not in SYMBOLS and letter.encode("cp1252", "replace") == b"?" and letter != "?"
    }


def width(text: str, bold: bool) -> float:
    """The width of a line, as a share of its size."""
    total = 0
    for letter in normalize("NFC", text):
        if letter in SYMBOLS:
            total += SYMBOLS[letter][1]
        elif (code := letter.encode("cp1252", "replace")[0]) >= 32:
            total += WIDTHS[bold][code - 32]
    return total / 1000
