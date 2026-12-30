"""The back panel of AutomationDirect's motion demo, by its printed positions.

After page 11 of their drawing 22102103, "Main Subpanel Layout". The bus bar CBB1 is left out, since
dinrail can't place one on the breakers yet, and so is the ground block at the end of X20. For illustration only, not a design to build from.
"""

from dinrail import *

DRIVE = "SV2A-2075+SV2-CM-MODTCP"  # a servo drive with its Ethernet module
LEVELS = "DN-TL14-A"  # a terminal block with three levels

with BackPanel(
    width=33,
    height=39,
    margin=0,
    spacing="tight",
    brackets="DN-EB35",
    title="AMC demo, example only",
) as panel:
    with row(grow=1):
        duct("1.5x4")
        with column(grow=1):
            duct("2.25x4")
            with row():
                with dinrail(at=7, length=24):
                    device("CB100", part="787-1668-106-000")
                    bracket()
                    device("DCPS1", part="PSB24-120S", label="24 VDC supply")
                    bracket()
                    device("X20", part="DN-Q12B-2-2-A", count=9, label="0 VDC bus")
                    bracket()
                    device("SW1", part="011419-00", label="Thermostat")
                    spacer()
                    device("GX2", part="DN-G10", count=5, label="Ground")
                    bracket()
                    for i in range(1, 5):
                        device(f"CB{i}", part="FAZ-C20/3-NA", label=f"Servo drive {i}")
                    device("CB5", part="FAZ-C5/2-NA")
                    bracket()
                    device("GX1", part="DN-G10")
                spacer()
                device("DSC1", part="BW125JAGU-3P040SB", label="Main disconnect")
            duct("2.25x4", at=12.25)
            with dinrail(at=18.25):
                device("NET1", part="SE2-SW5U", label="Network")
                bracket()
                device("SC1", part="MOSAIC-M1", label="Safety")
                device("SC1-N1", part="MOSAIC-MOR4S8")
                device("SC1-N2", part="MOSAIC-MOR4S8")
                device("MC1", part="PS-AMC4", label="Motion controller")
                device("PLC1", part="P1-RX", label="Remote I/O")
                device("PLC1-N1", part="P1-15CDD2")
                device("PLC1-N2", part="P1-4ADL2DAL-1")
            duct("1.5x4", at=24)
            with row(grow=1):
                with column():
                    with dinrail(at=27, length=11):
                        device("FX1", part="DN-F10MN", count=4)
                    duct("1.5x4", at=30)
                    with row(grow=1):
                        with dinrail(at=34, length=9.375):
                            device("X99", part=LEVELS, count=6, label="E-stop")
                            bracket()
                            device("X1-DI", part=LEVELS, count=8, label="Digital in")
                            device("X1-DO", part=LEVELS, count=7, label="Digital out")
                            device("X1-AI", part=LEVELS, count=4, label="Analog in")
                            device("X1-AO", part=LEVELS, count=2, label="Analog out")
                            device("X1-M", part=LEVELS, count=12, label="Motion I/O")
                        spacer(0.125)  # so that the rail drops in
                        duct("1.5x4")
                    duct("1.5x4")
                for i in range(1, 5):
                    device(f"DRV{i}", part=DRIVE, label=f"Servo drive {i}")
                spacer()
        duct("1.5x4")

if __name__ == "__main__":
    panel.save("amc.svg")
    panel.save_lists("amc")
