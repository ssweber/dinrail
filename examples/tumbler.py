"""The back panel of a dryer: the devices of ferrule's tumbler example, at the makers' spacing.

For illustration only, not a design to build from.
"""

from dinrail import *

STARTER = "SC-E04P-24VAC+SZ-A11T+TK26E"  # a contactor with its auxiliary block and overload

with BackPanel(width=28, height=27, title="Tumbler, example only") as panel:
    with row(grow=1):
        duct("1.5x3")
        with column(grow=1):
            duct("1.5x3")
            with row():
                with dinrail():
                    device("TB1", part="KN-T12GRY", count=6)  # feeds the breaker
                    bracket()
                    device("CB1", part="GMCB-3D-1")
                    device("PWS1", part="PSR-24-120-3")
                    device("PLC1", part="C0-10DD2E-D")
                    device("AI2", part="C0-04THM")
                device("T1", part="PH50MLI")  # screwed to the panel
            duct("1.5x3")
            with dinrail(grow=1):
                device("ZL1", part="ZL-RTB20")
                device("R4", part="KPR-SCE-24VACDC-1")
                device("R5-8", part="RS4N-DE")
                spacer()
                device("C1", part=STARTER)
                device("C2", part=STARTER)
            duct("1.5x3")
        duct("1.5x3")
        with dinrail(vertical=True):  # field terminals
            device("TB2", part="KN-T12GRY", count=10)
            spacer(1)
            device("TB3", part="KN-T12GRY", count=6)
        duct("1.5x3")

if __name__ == "__main__":
    panel.save("tumbler.svg")
    panel.save_lists("tumbler")
